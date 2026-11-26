import copy, io, json, tempfile, unittest
from datetime import date
from pathlib import Path
from arbot import engine, model, policy, ledger, report, diagram, routing
from arbot.github import GitHub

TODAY = date(2026, 11, 26)
BOARD, PACK = engine.load_board(), policy.load_pack()


def ev(name, reviews=None, author=None, today=TODAY):
    return engine.evaluate(model.load(f"arb/requests/{name}"), BOARD, PACK, reviews or [], today, author)


def mutate(name, fn):
    a = model.load(f"arb/requests/{name}")
    raw = copy.deepcopy(a.raw)
    fn(raw)
    return model.ACR(raw=raw)


class PolicyTests(unittest.TestCase):
    def test_payments_blocked_with_expected_rules(self):
        r = ev("ACR-0001-payments-modernization.yaml")
        self.assertEqual(r.decision, "BLOCKED")
        rules = {f.rule for f in r.findings if f.severity == "block"}
        self.assertEqual(rules, {"SEC-001", "PCI-001", "DORA-001"})

    def test_fixing_findings_unblocks(self):
        def fix(raw):
            raw["data_flows"][3]["encrypted"] = True
            raw["vendors"][0]["exit_plan"] = True
            raw["components"][2]["zone"] = "pci"
        a = mutate("ACR-0001-payments-modernization.yaml", fix)
        r = engine.evaluate(a, BOARD, PACK, [], TODAY)
        self.assertNotEqual(r.decision, "BLOCKED")

    def test_federal_commercial_cloud_blocked(self):
        a = mutate("ACR-0002-benefits-portal-fedramp.yaml", lambda r: r["components"][1].update(hosting="aws-commercial"))
        r = engine.evaluate(a, BOARD, PACK, [], TODAY)
        self.assertTrue(any(f.rule == "FED-001" for f in r.findings))
        self.assertEqual(r.decision, "BLOCKED")

    def test_residency_violation(self):
        a = mutate("ACR-0002-benefits-portal-fedramp.yaml", lambda r: r["components"][2].update(region="eu-west-1"))
        self.assertIn("RES-002", {f.rule for f in engine.evaluate(a, BOARD, PACK, [], TODAY).findings})

    def test_waiver_downgrades_then_expires(self):
        r = ev("ACR-0004-grid-scada-analytics.yaml")
        fed = [f for f in r.findings if f.rule == "FED-001"][0]
        self.assertTrue(fed.waived)
        self.assertIn("EXC-002", {f.rule for f in r.findings})
        late = ev("ACR-0004-grid-scada-analytics.yaml", today=date(2026, 12, 11))
        self.assertEqual(late.decision, "BLOCKED")
        self.assertIn("EXC-001", {f.rule for f in late.findings})

    def test_waiver_needs_authority(self):
        a = mutate("ACR-0004-grid-scada-analytics.yaml", lambda r: r["waivers"][0].update(approver="intern"))
        self.assertIn("EXC-003", {f.rule for f in engine.evaluate(a, BOARD, PACK, [], TODAY).findings})

    def test_ai_on_sensitive_data_requires_model_review(self):
        r = ev("ACR-0003-genai-copilot.yaml")
        self.assertIn("AI-001", {f.rule for f in r.findings if f.severity == "block"})

    def test_structural_errors_block(self):
        a = mutate("ACR-0005-internal-wiki-search.yaml", lambda r: r["data_flows"][0].update(to="Ghost"))
        r = engine.evaluate(a, BOARD, PACK, [], TODAY)
        self.assertEqual(r.decision, "BLOCKED")
        self.assertTrue(r.structural)


class RoutingTests(unittest.TestCase):
    def test_low_risk_single_approval_passes(self):
        r = ev("ACR-0005-internal-wiki-search.yaml", [{"user": "ea-lead", "state": "APPROVED", "submitted_at": "x"}])
        self.assertEqual((r.tier, r.decision), ("low", "APPROVED"))

    def test_separation_of_duties(self):
        r = ev("ACR-0005-internal-wiki-search.yaml", [{"user": "ea-lead", "state": "APPROVED", "submitted_at": "x"}], author="ea-lead")
        self.assertEqual(r.decision, "PENDING_REVIEW")
        self.assertIn("enterprise-architect", r.ignored)

    def test_latest_review_wins_and_changes_requested_blocks(self):
        revs = [{"user": "ea-lead", "state": "APPROVED", "submitted_at": "1"}, {"user": "ea-lead", "state": "CHANGES_REQUESTED", "submitted_at": "2"}]
        self.assertEqual(ev("ACR-0005-internal-wiki-search.yaml", revs).decision, "CHANGES_REQUESTED")

    def test_triggers_add_roles(self):
        r = ev("ACR-0001-payments-modernization.yaml")
        for role in ("pci-liaison", "internal-audit", "third-party-risk", "privacy-officer", "cfo"):
            self.assertIn(role, r.required)

    def test_business_days_skip_weekends(self):
        self.assertEqual(routing.add_business_days(date(2026, 11, 27), 1), date(2026, 11, 30))  # Fri -> Mon


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.p = Path(tempfile.mkdtemp()) / "l.jsonl"

    def test_chain_verifies_and_detects_tampering(self):
        for i in range(3):
            ledger.append(self.p, {"request_id": f"ACR-{i}", "decision": "APPROVED"}, key="k", now="2026-11-26T00:00:00+00:00")
        self.assertTrue(ledger.verify(self.p, key="k")[0])
        lines = self.p.read_text().splitlines()
        tampered = lines[1].replace("ACR-1", "ACR-9")
        self.p.write_text("\n".join([lines[0], tampered, lines[2]]) + "\n")
        ok, msg = ledger.verify(self.p, key="k")
        self.assertFalse(ok); self.assertIn("entry 2", msg)

    def test_deletion_detected(self):
        for i in range(3):
            ledger.append(self.p, {"request_id": f"ACR-{i}"}, key=None)
        lines = self.p.read_text().splitlines()
        self.p.write_text("\n".join([lines[0], lines[2]]) + "\n")
        self.assertFalse(ledger.verify(self.p, key=None)[0])

    def test_signature_required_when_key_set(self):
        ledger.append(self.p, {"request_id": "A"}, key=None)
        self.assertFalse(ledger.verify(self.p, key="secret")[0])


class RenderTests(unittest.TestCase):
    def test_diagram_marks_violations_red(self):
        r = ev("ACR-0001-payments-modernization.yaml")
        m = diagram.mermaid(r.acr, r.findings)
        self.assertIn("flowchart LR", m); self.assertIn("linkStyle", m); self.assertIn("#d62828", m)

    def test_pr_comment_contains_sticky_marker_and_quorum(self):
        c = report.pr_comment(ev("ACR-0002-benefits-portal-fedramp.yaml"))
        self.assertIn(report.MARKER, c); self.assertIn("Board quorum", c); self.assertIn("```mermaid", c)

    def test_dashboard_lists_all(self):
        res = [engine.evaluate(model.load(str(p)), BOARD, PACK, [], TODAY) for p in sorted(Path("arb/requests").glob("*.yaml"))]
        d = report.dashboard(res, TODAY)
        for i in range(1, 6):
            self.assertIn(f"ACR-000{i}", d)


class GitHubTests(unittest.TestCase):
    def test_upsert_updates_existing_sticky_comment(self):
        calls = []

        class Resp:
            def __init__(s, d): s.d = d
            def __enter__(s): return s
            def __exit__(s, *a): pass
            def read(s): return json.dumps(s.d).encode()

        def opener(req):
            calls.append((req.get_method(), req.full_url))
            return Resp([{"id": 7, "body": report.MARKER + " old"}] if req.get_method() == "GET" else {})

        GitHub("o/r", "t", opener).upsert_comment(5, "new", report.MARKER)
        self.assertEqual(calls[-1][0], "PATCH"); self.assertTrue(calls[-1][1].endswith("/issues/comments/7"))


if __name__ == "__main__":
    unittest.main()

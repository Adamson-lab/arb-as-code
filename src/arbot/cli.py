from __future__ import annotations
import argparse, json, os, sys
from datetime import date
from pathlib import Path
from . import engine, model, policy, ledger, report, diagram
from .github import GitHub

REQ_DIR = "arb/requests"
LEDGER = "arb/ledger/decisions.jsonl"


def _ctx():
    return engine.load_board(), policy.load_pack()


def _today(a):
    return date.fromisoformat(a.today) if getattr(a, "today", None) else date.today()


def _reviews(path):
    if not path:
        return [], None
    d = json.loads(Path(path).read_text())
    return (d, None) if isinstance(d, list) else (d.get("reviews", []), d.get("author"))


def cmd_validate(a):
    bad = 0
    for p in a.files or sorted(Path(REQ_DIR).glob("*.yaml")):
        errs = model.structural_errors(model.load(p))
        print(("FAIL " if errs else "ok   ") + str(p))
        for e in errs:
            print("   -", e)
        bad += bool(errs)
    return 1 if bad else 0


def cmd_evaluate(a):
    board, pack = _ctx()
    revs, author = _reviews(a.reviews)
    r = engine.evaluate(model.load(a.file), board, pack, revs, _today(a), a.author or author)
    print(report.pr_comment(r) if a.markdown else _text(r))
    return 0 if r.decision == "APPROVED" else 2 if r.decision != "BLOCKED" else 3


def _text(r):
    L = [f"{r.acr.id}  {r.decision}  risk={r.score}/100 ({r.tier})  SLA due {r.due} ({r.sla_days_left}bd)"]
    for f in r.findings:
        L.append(f"  [{f.severity.upper():5}]{' (waived)' if f.waived else ''} {f.rule} {f.message}")
    L.append(f"  approved={r.approved} awaiting={r.missing} changes={r.changes}")
    return "\n".join(L)


def cmd_diagram(a):
    board, pack = _ctx()
    acr = model.load(a.file)
    print(diagram.mermaid(acr, policy.apply_waivers(acr, policy.evaluate_rules(acr, pack), board, pack, _today(a))))
    return 0


def cmd_dashboard(a):
    board, pack = _ctx()
    res = [engine.evaluate(model.load(p), board, pack, [], _today(a)) for p in sorted(Path(REQ_DIR).glob("*.yaml"))]
    md = report.dashboard(res, _today(a))
    if a.out:
        Path(a.out).write_text(md)
        print(f"wrote {a.out}")
    else:
        print(md)
    return 0


def cmd_decide(a):
    """Run on merge to main: freeze the decision into the tamper-evident ledger."""
    board, pack = _ctx()
    revs, author = _reviews(a.reviews)
    if getattr(a, "pr", None):
        gh = GitHub(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"])
        revs, author = gh.reviews(int(a.pr)), gh.pr(int(a.pr))["user"]["login"]
    r = engine.evaluate(model.load(a.file), board, pack, revs, _today(a), a.author or author)
    if r.decision != "APPROVED":
        print(f"refusing to record: decision is {r.decision}", file=sys.stderr)
        return 1
    e = ledger.append(a.ledger, {
        "request_id": r.acr.id, "title": r.acr.title, "decision": r.decision, "risk": r.score, "tier": r.tier,
        "approved_roles": sorted(r.approved), "conditions": [f"{c.rule}: {c.message}" for c in r.conditions],
        "waivers": [{"rule": f.rule, **(f.waiver or {})} for f in r.findings if f.waived],
        "request_sha256": r.acr.digest(), "policy_sha256": ledger.file_digest("arb/policies/policy-pack.yaml"),
        "board_sha256": ledger.file_digest("arb/config/board.yaml")}, now=a.now)
    print(f"recorded seq={e['seq']} hash={e['hash'][:16]}…")
    return 0


def cmd_ledger_verify(a):
    ok, msg = ledger.verify(a.ledger)
    print(msg)
    return 0 if ok else 1


def cmd_ci(a):
    """GitHub Action entrypoint: gate every ACR touched by the PR, post sticky comment, set labels."""
    board, pack = _ctx()
    gh = GitHub(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"])
    n = int(a.pr)
    author = gh.pr(n)["user"]["login"]
    files = [f for f in gh.changed_files(n) if f.startswith(REQ_DIR + "/") and f.endswith(".yaml") and Path(f).exists()]
    if not files:
        print("No ACR changes in this PR; gate passes.")
        return 0
    revs, worst = gh.reviews(n), 0
    bodies, labels = [], set()
    for f in files:
        r = engine.evaluate(model.load(f), board, pack, revs, _today(a), author)
        bodies.append(report.pr_comment(r))
        labels |= {f"arb:{r.decision.lower().replace('_','-')}", f"risk:{r.tier}"}
        worst = max(worst, {"APPROVED": 0, "PENDING_REVIEW": 1, "CHANGES_REQUESTED": 1, "BLOCKED": 2}[r.decision])
    gh.upsert_comment(n, "\n\n---\n\n".join(bodies), report.MARKER)
    gh.set_labels(n, sorted(labels))
    return worst


def main(argv=None):
    p = argparse.ArgumentParser(prog="arbot", description="Architecture Review Board as Code")
    s = p.add_subparsers(dest="cmd", required=True)
    v = s.add_parser("validate"); v.add_argument("files", nargs="*"); v.set_defaults(fn=cmd_validate)
    for name, fn in (("evaluate", cmd_evaluate), ("decide", cmd_decide)):
        e = s.add_parser(name); e.add_argument("file"); e.add_argument("--reviews"); e.add_argument("--author")
        e.add_argument("--today"); e.set_defaults(fn=fn)
        if name == "evaluate": e.add_argument("--markdown", action="store_true")
        else: e.add_argument("--ledger", default=LEDGER); e.add_argument("--now"); e.add_argument("--pr")
    d = s.add_parser("diagram"); d.add_argument("file"); d.add_argument("--today"); d.set_defaults(fn=cmd_diagram)
    db = s.add_parser("dashboard"); db.add_argument("--today"); db.add_argument("--out"); db.set_defaults(fn=cmd_dashboard)
    l = s.add_parser("ledger"); ls = l.add_subparsers(dest="sub", required=True)
    lv = ls.add_parser("verify"); lv.add_argument("--ledger", default=LEDGER); lv.set_defaults(fn=cmd_ledger_verify)
    c = s.add_parser("ci"); c.add_argument("--pr", required=True); c.add_argument("--today"); c.set_defaults(fn=cmd_ci)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())

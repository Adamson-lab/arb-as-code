"""Renders the sticky PR comment (for reviewers) and the portfolio dashboard (for executives)."""
from __future__ import annotations
from datetime import date
from . import diagram, policy
from .engine import Result

MARKER = "<!-- arbot:sticky -->"
ICON = {"APPROVED": "✅", "PENDING_REVIEW": "⏳", "CHANGES_REQUESTED": "✋", "BLOCKED": "⛔"}
SEV = {"block": "⛔ BLOCK", "warn": "⚠️ WARN", "info": "ℹ️ INFO"}


def pr_comment(r: Result) -> str:
    a = r.acr
    out = [MARKER, f"## {ICON[r.decision]} ARB Gate: **{r.decision.replace('_', ' ')}** · {a.id}: {a.title}",
           f"**Risk {r.score}/100 ({r.tier.upper()})** · Owner: `{a.owner}` · Sponsor: `{a.sponsor}` · "
           f"SLA due **{r.due}** ({'overdue by ' + str(-r.sla_days_left) + ' business days' if r.sla_days_left < 0 else str(r.sla_days_left) + ' business days left'})", ""]
    out += ["### Architecture (auto-generated from the request)", "```mermaid", diagram.mermaid(a, r.findings), "```", ""]
    out += ["<details><summary>Why this risk score</summary>\n", "| Factor | Points |", "|---|---:|"]
    out += [f"| {n} | {p} |" for n, p in r.breakdown] + ["", "</details>", ""]
    if r.findings:
        out += ["### Policy findings", "| Rule | Severity | Finding | Controls | Fix |", "|---|---|---|---|---|"]
        for f in sorted(r.findings, key=lambda f: ("block", "warn", "info").index(f.severity)):
            sev = SEV[f.severity] + (" (waived)" if f.waived else "")
            out.append(f"| `{f.rule}` | {sev} | {f.message} (`{f.where}`) | {', '.join(f.controls)} | {f.remediation} |")
        out.append("")
    out += ["### Board quorum", "| Role | Why required | Status |", "|---|---|---|"]
    for role, why in r.required.items():
        st = "✅ approved" if role in r.approved else "✋ changes requested" if role in r.changes else "⏳ awaiting"
        out.append(f"| `{role}` | {why} | {st} |")
    if r.ignored:
        out.append(f"\n> Separation of duties: author/owner reviews were disregarded for: {', '.join(r.ignored)}.")
    if r.decision == "APPROVED" and r.conditions:
        out += ["", "**Conditions of approval** (recorded in the decision ledger):"] + [f"- `{c.rule}` {c.message}" for c in r.conditions]
    return "\n".join(out)


def dashboard(results: list[Result], today: date) -> str:
    n = len(results)
    by = lambda k: sum(1 for r in results if r.decision == k)
    tiers = {t: sum(1 for r in results if r.tier == t) for t in ("low", "medium", "high", "critical")}
    o = [f"# Executive Architecture Governance Dashboard", f"_As of {today} · {n} requests in flight_", "",
         "## Portfolio decisions", "```mermaid", "pie showData title Requests by gate status"]
    o += [f'  "{k.replace("_", " ").title()}" : {by(k)}' for k in ("APPROVED", "PENDING_REVIEW", "CHANGES_REQUESTED", "BLOCKED") if by(k)]
    o += ["```", "", "## Risk concentration", "```mermaid", "pie showData title Requests by risk tier"]
    o += [f'  "{t.title()}" : {c}' for t, c in tiers.items() if c] + ["```", ""]
    o += ["## Request register", "| ID | Title | Sponsor | Risk | Tier | Gate | SLA | Waiting on |", "|---|---|---|---:|---|---|---|---|"]
    for r in sorted(results, key=lambda r: -r.score):
        sla = f"🔴 {-r.sla_days_left}d over" if r.sla_days_left < 0 else f"{r.sla_days_left}d left"
        wait = ", ".join(r.missing + r.changes) or "—"
        o.append(f"| {r.acr.id} | {r.acr.title} | {r.acr.sponsor} | {r.score} | {r.tier} | {ICON[r.decision]} {r.decision.replace('_',' ')} | {sla} | {wait} |")
    o += ["", "## Exposure by regulatory regime", "| Regime | Requests | Unwaived blockers |", "|---|---:|---:|"]
    regimes = sorted({f for r in results for f in r.acr.frameworks})
    for g in regimes:
        rs = [r for r in results if g in r.acr.frameworks]
        blk = sum(1 for r in rs for f in r.findings if f.severity == "block" and not f.waived)
        o.append(f"| {g.upper()} | {len(rs)} | {blk} |")
    exp = [(r.acr.id, w) for r in results for w in r.acr.waivers]
    if exp:
        o += ["", "## Active risk acceptances (waivers)", "| Request | Rule | Approver | Expires | Reason |", "|---|---|---|---|---|"]
        o += [f"| {i} | {w['rule']} | {w['approver']} | {w['expires']} | {w.get('reason','')} |" for i, w in sorted(exp, key=lambda x: str(x[1]['expires']))]
    return "\n".join(o) + "\n"

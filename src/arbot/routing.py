"""Reviewer routing, quorum from GitHub reviews, separation of duties, SLA clock."""
from __future__ import annotations
from datetime import date, timedelta
from .model import ACR, rank
from .risk import REGULATED


def required_roles(acr: ACR, tier: str, board: dict) -> dict[str, str]:
    """role -> reason it is required."""
    req = {r: f"base requirement for {tier} risk" for r in board["tier_requirements"][tier]}
    t = board["triggers"]
    fw = set(acr.frameworks)
    classes = [f["data_class"] for f in acr.flows]
    if "restricted" in classes:
        req.setdefault(t["restricted_data"], "restricted data in scope")
    if fw & {"fedramp", "cui", "fisma", "nist-800-53"}:
        req.setdefault(t["fedramp_or_cui"], "federal framework in scope")
    if "pci-dss" in fw:
        req.setdefault(t["pci_dss"], "PCI DSS in scope")
    if "sox" in fw:
        req.setdefault(t["sox"], "SOX in scope")
    if any(c.get("type") == "ai-model" for c in acr.components):
        req.setdefault(t["ai_model"], "AI/ML component")
    if any(v.get("criticality") == "critical" for v in acr.vendors):
        req.setdefault(t["critical_vendor"], "critical third party")
    if acr.get("cost_annual_usd", 0) >= t["cost_over_usd"]["threshold"]:
        req.setdefault(t["cost_over_usd"]["role"], f"annual cost >= ${t['cost_over_usd']['threshold']:,}")
    return req


def role_status(required: dict[str, str], reviews: list[dict], board: dict, author: str | None, owner_handle: str | None):
    """Latest review per user wins. Author/owner can never satisfy a role (separation of duties)."""
    latest: dict[str, str] = {}
    for r in sorted(reviews, key=lambda r: r.get("submitted_at", "")):
        latest[r["user"]] = r["state"].upper()
    excluded = {u for u in (author, owner_handle) if u}
    approved, changes, missing = [], [], []
    ignored = []
    for role in required:
        members = set(board["roles"].get(role, []))
        eligible = members - excluded
        if members & excluded:
            ignored.append(role)
        if any(latest.get(m) == "CHANGES_REQUESTED" for m in eligible):
            changes.append(role)
        elif any(latest.get(m) == "APPROVED" for m in eligible):
            approved.append(role)
        else:
            missing.append(role)
    return approved, changes, missing, ignored


def add_business_days(start: date, n: int) -> date:
    d = start
    while n > 0:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d


def business_days_between(a: date, b: date) -> int:
    n, d = 0, a
    step = 1 if b >= a else -1
    while d != b:
        d += timedelta(days=step)
        if d.weekday() < 5:
            n += step
    return n

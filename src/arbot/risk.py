"""Explainable 0-100 risk score. Every point is attributable, so an executive can ask 'why?'."""
from __future__ import annotations
from .model import ACR, rank, DATA_CLASSES
from .policy import Finding, BLOCK, WARN

REGULATED = {"fedramp", "cui", "fisma", "nist-800-53", "pci-dss", "sox", "dora", "gdpr", "hipaa", "glba", "sr-11-7"}


def score(acr: ACR, findings: list[Finding], pack: dict):
    w = pack["risk"]["weights"]
    parts: list[tuple[str, int]] = []
    classes = [f["data_class"] for f in acr.flows] or ["public"]
    top = max(classes, key=rank)
    parts.append((f"Highest data class: {top}", w["data_class"][top]))
    reg = len(set(acr.frameworks) & REGULATED)
    parts.append((f"{reg} regulated framework(s) in scope", min(reg * w["per_regulated_framework"], w["framework_cap"])))
    parts.append((f"Availability tier {acr.get('availability_tier', 3)}", w["availability_tier"][acr.get("availability_tier", 3)]))
    if any(c["zone"] == "internet" for c in acr.components):
        parts.append(("Internet-exposed component", w["internet_exposed"]))
    zone = {c["name"]: c["zone"] for c in acr.components}
    cross = sum(1 for f in acr.flows if zone.get(f["from"]) != zone.get(f["to"]))
    parts.append((f"{cross} trust-boundary crossing(s)", min(cross * w["boundary_flow_each"], w["boundary_flow_cap"])))
    crit = sum(1 for v in acr.vendors if v.get("criticality") == "critical")
    parts.append((f"{crit} critical vendor(s)", min(crit * w["critical_vendor_each"], w["critical_vendor_cap"])))
    if any(c.get("type") == "ai-model" for c in acr.components) and rank(top) >= rank("confidential"):
        parts.append(("AI on sensitive data", w["ai_on_sensitive_data"]))
    cost = acr.get("cost_annual_usd", 0)
    if cost >= 10_000_000:
        parts.append(("Annual cost >= $10M", w["cost_10m"]))
    elif cost >= 1_000_000:
        parts.append(("Annual cost >= $1M", w["cost_1m"]))
    blocks = sum(1 for f in findings if f.severity == BLOCK and not f.waived)
    warns = sum(1 for f in findings if f.severity == WARN)
    parts.append((f"{blocks} unwaived blocking finding(s)", min(blocks * w["unwaived_block_each"], w["block_cap"])))
    parts.append((f"{warns} warning(s)", min(warns * w["warn_each"], w["warn_cap"])))
    total = min(sum(p for _, p in parts), 100)
    t = pack["risk"]["tiers"]
    tier = "low" if total < t["low"] else "medium" if total < t["medium"] else "high" if total < t["high"] else "critical"
    return total, tier, [(n, p) for n, p in parts if p]

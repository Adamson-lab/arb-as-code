"""Policy engine: deterministic, explainable rules mapped to regulatory controls."""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from datetime import date
from pathlib import Path
import yaml
from .model import ACR, rank

BLOCK, WARN, INFO = "block", "warn", "info"
SENSITIVE_ZONES_OUT = {"internet", "dmz", "saas", "partner"}


@dataclass
class Finding:
    rule: str
    severity: str
    message: str
    controls: list[str] = field(default_factory=list)
    where: str = ""
    remediation: str = ""
    waived: bool = False
    waiver: dict | None = None

    def to_dict(self):
        return asdict(self)


def load_pack(path="arb/policies/policy-pack.yaml") -> dict:
    return yaml.safe_load(Path(path).read_text())


def _flow_name(f):
    return f"{f['from']} -> {f['to']}"


def evaluate_rules(acr: ACR, pack: dict) -> list[Finding]:
    F: list[Finding] = []
    fw = set(acr.frameworks)
    ctl = acr.get("controls", {}) or {}
    flows, comps = acr.flows, acr.components

    # --- Transport security ---------------------------------------------------------
    for f in flows:
        if rank(f["data_class"]) >= rank("confidential") and not f.get("encrypted", False):
            F.append(Finding("SEC-001", BLOCK, f"Unencrypted {f['data_class']} data in flight",
                             ["NIST SC-8", "PCI DSS 4.2.1", "ISO 27001 A.8.24"], _flow_name(f),
                             "Enforce TLS 1.2+ (mTLS for service-to-service) on this flow."))
        zf, zt = acr.component(f["from"]), acr.component(f["to"])
        if zf and zt and zf["zone"] == "internet" and zt["zone"] in ("data", "pci", "enclave"):
            F.append(Finding("SEC-003", BLOCK, "Internet-facing component reaches data tier directly (no app-tier mediation)",
                             ["NIST SC-7", "NIST AC-4"], _flow_name(f),
                             "Insert an authenticated application/API tier; deny direct internet-to-data paths."))
        if f["data_class"] == "restricted" and zt and zt["zone"] == "internet":
            F.append(Finding("SEC-002", BLOCK, "Restricted data terminates in an internet-zone component",
                             ["NIST SC-7", "NIST AC-4"], _flow_name(f), "Terminate restricted data in a protected zone."))

    # --- PCI DSS --------------------------------------------------------------------
    chd_flows = [f for f in flows if "cardholder" in (f.get("data_types") or []) or "pan" in (f.get("data_types") or [])]
    if chd_flows or "pci-dss" in fw:
        for f in chd_flows:
            for end in ("from", "to"):
                c = acr.component(f[end])
                if c and c["zone"] not in ("pci", "internet", "dmz"):
                    F.append(Finding("PCI-001", BLOCK, f"Cardholder data touches '{c['name']}' outside the PCI zone",
                                     ["PCI DSS 1.2", "PCI DSS 1.4"], _flow_name(f),
                                     "Move into segmented CDE or tokenize at the edge so downstream is out of scope."))

    # --- Federal / FedRAMP / CUI ----------------------------------------------------
    if fw & set(pack["federal_frameworks"]):
        for c in comps:
            hosting = c.get("hosting", "unspecified")
            if hosting == "saas":
                if not c.get("fedramp_authorized"):
                    F.append(Finding("FED-001", BLOCK, f"SaaS '{c['name']}' lacks FedRAMP authorization for a federal workload",
                                     ["FedRAMP", "NIST SA-9", "NIST CA-3"], c["name"], "Select a FedRAMP Authorized offering at the required impact level."))
            elif hosting not in pack["approved_gov_hosting"]:
                F.append(Finding("FED-001", BLOCK, f"'{c['name']}' hosted on '{hosting}', not an approved government enclave",
                                 ["FedRAMP", "NIST SA-9"], c["name"], f"Host on one of: {', '.join(pack['approved_gov_hosting'])}."))
    residency = acr.get("residency") or pack["residency_default_regions"]
    for c in comps:
        if c.get("region") and c["region"] not in residency and c.get("stores_data", True):
            F.append(Finding("RES-002", BLOCK, f"'{c['name']}' in region '{c['region']}' violates declared data residency",
                             ["GDPR Art. 44", "NIST SA-9(5)"], c["name"], f"Deploy only in: {', '.join(residency)}."))

    # --- SOX -------------------------------------------------------------------------
    if "sox" in fw or any("financial-reporting" in (f.get("data_types") or []) for f in flows):
        if not (ctl.get("segregation_of_duties") and ctl.get("change_audit_trail")):
            F.append(Finding("SOX-001", BLOCK, "Financial-reporting scope without attested segregation of duties and change audit trail",
                             ["SOX 404", "COSO CC5.2"], "controls", "Attest controls.segregation_of_duties and controls.change_audit_trail with evidence links."))

    # --- DORA / third-party concentration -------------------------------------------
    for v in acr.vendors:
        crit = v.get("criticality", "low")
        if crit == "critical" and "dora" in fw and not v.get("exit_plan"):
            F.append(Finding("DORA-001", BLOCK, f"Critical ICT third party '{v['name']}' has no tested exit plan",
                             ["DORA Art. 28", "EBA Outsourcing Guidelines"], v["name"], "Document and test an exit/substitution plan."))
        if crit in ("high", "critical") and not v.get("certifications"):
            sev = BLOCK if crit == "critical" else WARN
            F.append(Finding("VEN-001", sev, f"{crit.title()} vendor '{v['name']}' has no assurance evidence (SOC 2 / ISO 27001 / FedRAMP)",
                             ["NIST SR-6", "ISO 27036"], v["name"], "Attach current attestation reports."))

    # --- AI / model risk ------------------------------------------------------------
    ai = [c for c in comps if c.get("type") == "ai-model"]
    if ai:
        sens = any(rank(f["data_class"]) >= rank("confidential") and (f["from"] in {a["name"] for a in ai} or f["to"] in {a["name"] for a in ai}) for f in flows)
        if sens and not ctl.get("model_risk_review"):
            F.append(Finding("AI-001", BLOCK, "AI/ML component processes sensitive data without model risk review",
                             ["SR 11-7", "NIST AI RMF GOVERN-1", "EU AI Act Art. 9"], ", ".join(a["name"] for a in ai),
                             "Complete model validation and record controls.model_risk_review."))
        if not ctl.get("human_in_loop"):
            F.append(Finding("AI-002", WARN, "AI component has no declared human-in-the-loop for consequential decisions",
                             ["NIST AI RMF MANAGE-2"], "controls"))

    # --- Resilience -----------------------------------------------------------------
    tier = acr.get("availability_tier", 3)
    r = acr.get("resilience", {}) or {}
    if tier == 0:
        lim = pack["resilience"]["tier0"]
        if r.get("rto_minutes", 10**6) > lim["max_rto_minutes"] or r.get("rpo_minutes", 10**6) > lim["max_rpo_minutes"] or not r.get("multi_region"):
            F.append(Finding("RES-001", BLOCK, "Tier-0 service does not meet RTO<=15m / RPO<=5m / multi-region",
                             ["NIST CP-2", "FFIEC BCM", "DORA Art. 11"], "resilience", "Design active/active multi-region and evidence a DR test."))
    elif tier == 1:
        lim = pack["resilience"]["tier1"]
        if r.get("rto_minutes", 10**6) > lim["max_rto_minutes"]:
            F.append(Finding("RES-001", WARN, "Tier-1 RTO exceeds 60 minutes", ["NIST CP-2"], "resilience"))

    # --- Documentation ---------------------------------------------------------------
    if acr.change_type in ("new-system", "migration") and not acr.get("rollback_plan"):
        F.append(Finding("DOC-001", WARN, "No rollback plan for a new-system/migration change", ["ITIL Change Enablement"], "rollback_plan"))
    if len(str(acr.business_case).strip()) < 40:
        F.append(Finding("DOC-002", WARN, "Business case is too thin for an executive decision", [], "business_case"))
    return F


def apply_waivers(acr: ACR, findings: list[Finding], board: dict, pack: dict, today: date) -> list[Finding]:
    """Time-boxed risk acceptance. Expired/invalid waivers are themselves blocking findings."""
    out = list(findings)
    max_days = board.get("max_waiver_days", 180)
    warn_days = pack.get("waiver_expiry_warning_days", 30)
    by_rule = {}
    for w in acr.waivers:
        exp = w["expires"] if isinstance(w["expires"], date) else date.fromisoformat(str(w["expires"]))
        granted = w.get("granted")
        granted = granted if isinstance(granted, date) else (date.fromisoformat(str(granted)) if granted else None)
        if w.get("approver") not in board["waiver_authorities"]:
            out.append(Finding("EXC-003", BLOCK, f"Waiver for {w['rule']} signed by '{w.get('approver')}', not a waiver authority", ["Risk acceptance policy"], w["rule"]))
            continue
        if granted and (exp - granted).days > max_days:
            out.append(Finding("EXC-004", BLOCK, f"Waiver for {w['rule']} exceeds the {max_days}-day maximum", ["Risk acceptance policy"], w["rule"]))
            continue
        if exp < today:
            out.append(Finding("EXC-001", BLOCK, f"Waiver for {w['rule']} expired on {exp}", ["Risk acceptance policy"], w["rule"], "Remediate or re-approve."))
            continue
        if (exp - today).days <= warn_days:
            out.append(Finding("EXC-002", WARN, f"Waiver for {w['rule']} expires in {(exp-today).days} days", ["Risk acceptance policy"], w["rule"]))
        by_rule[w["rule"]] = w
    for f in out:
        if f.severity == BLOCK and f.rule in by_rule and not f.rule.startswith("EXC"):
            f.waived, f.waiver = True, by_rule[f.rule]
    return out

"""Generate a Mermaid trust-zone diagram straight from the ACR. Violating flows render red/dashed,
so reviewers SEE the problem in the PR instead of hunting through YAML."""
from __future__ import annotations
from .model import ACR, rank
from .policy import Finding

ZONE_LABEL = {"internet": "Internet", "dmz": "DMZ", "app": "Application Tier", "data": "Data Tier",
              "pci": "PCI CDE", "enclave": "Gov Enclave", "saas": "SaaS / Third Party", "partner": "Partner Network"}


def _id(name: str) -> str:
    return "n_" + "".join(ch if ch.isalnum() else "_" for ch in name)


def mermaid(acr: ACR, findings: list[Finding]) -> str:
    bad = {f.where for f in findings if f.severity == "block" and not f.waived}
    lines = ["flowchart LR"]
    zones: dict[str, list[dict]] = {}
    for c in acr.components:
        zones.setdefault(c["zone"], []).append(c)
    for z, comps in zones.items():
        lines.append(f'  subgraph {z}["{ZONE_LABEL.get(z, z)}"]')
        for c in comps:
            shape = {"database": ("[(", ")]"), "ai-model": ("{{", "}}"), "queue": ("[/", "/]")}.get(c.get("type"), ("[", "]"))
            host = c.get("hosting", "")
            label = f'{c["name"]}<br/><i>{host}</i>' if host else c["name"]
            lines.append(f'    {_id(c["name"])}{shape[0]}"{label}"{shape[1]}')
        lines.append("  end")
    edge_styles = []
    for i, f in enumerate(acr.flows):
        enc = "🔒" if f.get("encrypted") else "⚠ plaintext"
        arrow = "-->" if f.get("encrypted") else "-.->"
        lines.append(f'  {_id(f["from"])} {arrow}|"{f["data_class"]} · {enc}"| {_id(f["to"])}')
        if f"{f['from']} -> {f['to']}" in bad:
            edge_styles.append(i)
    for i in edge_styles:
        lines.append(f"  linkStyle {i} stroke:#d62828,stroke-width:3px")
    for c in acr.components:
        if c["name"] in bad:
            lines.append(f"  style {_id(c['name'])} stroke:#d62828,stroke-width:3px")
    return "\n".join(lines)

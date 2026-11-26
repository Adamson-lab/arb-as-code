# Executive Architecture Governance Dashboard
_As of 2026-11-26 · 5 requests in flight_

## Portfolio decisions
```mermaid
pie showData title Requests by gate status
  "Pending Review" : 3
  "Blocked" : 2
```

## Risk concentration
```mermaid
pie showData title Requests by risk tier
  "Low" : 1
  "High" : 1
  "Critical" : 3
```

## Request register
| ID | Title | Sponsor | Risk | Tier | Gate | SLA | Waiting on |
|---|---|---|---:|---|---|---|---|
| ACR-0001 | Tier-0 card payments platform modernization (mainframe offload) | Chief Operating Officer | 100 | critical | ⛔ BLOCKED | 🔴 3d over | enterprise-architect, security-architect, ciso-delegate, chief-risk-officer, cto, privacy-officer, pci-liaison, internal-audit, third-party-risk, cfo |
| ACR-0003 | GenAI relationship-manager copilot over client portfolio data | Chief Digital Officer | 100 | critical | ⛔ BLOCKED | 🔴 23d over | enterprise-architect, security-architect, ciso-delegate, chief-risk-officer, cto, privacy-officer, model-risk, third-party-risk |
| ACR-0004 | National grid SCADA anomaly analytics (state utility) | Managing Director, Transmission | 80 | critical | ⏳ PENDING REVIEW | 7d left | enterprise-architect, security-architect, ciso-delegate, chief-risk-officer, cto, privacy-officer, fed-compliance, model-risk, cfo |
| ACR-0002 | Citizen benefits eligibility portal (FedRAMP High, CUI) | Deputy Secretary, Benefits Administration | 74 | high | ⏳ PENDING REVIEW | 🔴 3d over | enterprise-architect, security-architect, ciso-delegate, chief-risk-officer, privacy-officer, fed-compliance |
| ACR-0005 | Enterprise wiki search upgrade | VP Employee Experience | 7 | low | ⏳ PENDING REVIEW | 0d left | enterprise-architect |

## Exposure by regulatory regime
| Regime | Requests | Unwaived blockers |
|---|---:|---:|
| CUI | 1 | 0 |
| DORA | 1 | 3 |
| FEDRAMP | 1 | 0 |
| FISMA | 2 | 0 |
| GDPR | 2 | 6 |
| GLBA | 1 | 3 |
| NIST-800-53 | 2 | 0 |
| PCI-DSS | 1 | 3 |
| SOX | 1 | 3 |
| SR-11-7 | 1 | 3 |

## Active risk acceptances (waivers)
| Request | Rule | Approver | Expires | Reason |
|---|---|---|---|---|
| ACR-0003 | VEN-001 | ciso | 2026-10-31 | Model vendor SOC 2 report in progress |
| ACR-0004 | FED-001 | ciso | 2026-12-10 | Legacy historian runs on-prem until Q1 decommission |

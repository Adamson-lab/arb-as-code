<!-- arbot:sticky -->
## ⛔ ARB Gate: **BLOCKED** · ACR-0001: Tier-0 card payments platform modernization (mainframe offload)
**Risk 100/100 (CRITICAL)** · Owner: `payments-platform-team` · Sponsor: `Chief Operating Officer` · SLA due **2026-11-23** (overdue by 3 business days)

### Architecture (auto-generated from the request)
```mermaid
flowchart LR
  subgraph dmz["DMZ"]
    n_Card_Gateway["Card Gateway<br/><i>aws-commercial</i>"]
  end
  subgraph pci["PCI CDE"]
    n_Auth_Orchestrator["Auth Orchestrator<br/><i>aws-commercial</i>"]
    n_Token_Vault[("Token Vault<br/><i>aws-commercial</i>")]
  end
  subgraph app["Application Tier"]
    n_Fraud_Scoring["Fraud Scoring<br/><i>aws-commercial</i>"]
  end
  subgraph data["Data Tier"]
    n_General_Ledger[("General Ledger<br/><i>aws-commercial</i>")]
  end
  n_Card_Gateway -->|"restricted · 🔒"| n_Auth_Orchestrator
  n_Auth_Orchestrator -->|"restricted · 🔒"| n_Fraud_Scoring
  n_Auth_Orchestrator -->|"restricted · 🔒"| n_Token_Vault
  n_Auth_Orchestrator -.->|"confidential · ⚠ plaintext"| n_General_Ledger
  linkStyle 1 stroke:#d62828,stroke-width:3px
  linkStyle 3 stroke:#d62828,stroke-width:3px
```

<details><summary>Why this risk score</summary>

| Factor | Points |
|---|---:|
| Highest data class: restricted | 35 |
| 4 regulated framework(s) in scope | 20 |
| Availability tier 0 | 15 |
| 3 trust-boundary crossing(s) | 6 |
| 1 critical vendor(s) | 5 |
| Annual cost >= $10M | 10 |
| 3 unwaived blocking finding(s) | 30 |

</details>

### Policy findings
| Rule | Severity | Finding | Controls | Fix |
|---|---|---|---|---|
| `SEC-001` | ⛔ BLOCK | Unencrypted confidential data in flight (`Auth Orchestrator -> General Ledger`) | NIST SC-8, PCI DSS 4.2.1, ISO 27001 A.8.24 | Enforce TLS 1.2+ (mTLS for service-to-service) on this flow. |
| `PCI-001` | ⛔ BLOCK | Cardholder data touches 'Fraud Scoring' outside the PCI zone (`Auth Orchestrator -> Fraud Scoring`) | PCI DSS 1.2, PCI DSS 1.4 | Move into segmented CDE or tokenize at the edge so downstream is out of scope. |
| `DORA-001` | ⛔ BLOCK | Critical ICT third party 'HyperCloud Inc' has no tested exit plan (`HyperCloud Inc`) | DORA Art. 28, EBA Outsourcing Guidelines | Document and test an exit/substitution plan. |

### Board quorum
| Role | Why required | Status |
|---|---|---|
| `enterprise-architect` | base requirement for critical risk | ⏳ awaiting |
| `security-architect` | base requirement for critical risk | ⏳ awaiting |
| `ciso-delegate` | base requirement for critical risk | ⏳ awaiting |
| `chief-risk-officer` | base requirement for critical risk | ⏳ awaiting |
| `cto` | base requirement for critical risk | ⏳ awaiting |
| `privacy-officer` | restricted data in scope | ⏳ awaiting |
| `pci-liaison` | PCI DSS in scope | ⏳ awaiting |
| `internal-audit` | SOX in scope | ⏳ awaiting |
| `third-party-risk` | critical third party | ⏳ awaiting |
| `cfo` | annual cost >= $5,000,000 | ⏳ awaiting |

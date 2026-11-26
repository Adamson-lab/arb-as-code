# arb-as-code: the Architecture Review Board as a GitHub pull request

> **One sentence for the C-suite:** every material architecture decision is proposed as a pull request, gated automatically against your regulatory obligations, routed to exactly the right executives, and sealed into a tamper-evident ledger that an auditor or regulator can verify on their own laptop.

Built for organizations where an unreviewed architecture change is a reportable event: banks (PCI DSS, SOX, DORA, SR 11-7), federal agencies (FedRAMP, FISMA, CUI, NIST 800-53), energy and transport parastatals (critical national infrastructure), and Fortune 100/500 enterprises with thousands of engineers and a board that wants to know where the risk is *today*.

## The problems this solves (and why executives care)

| Executive pain | What the repo does | Evidence |
|---|---|---|
| **CISO:** "We learn about risky designs after they ship." | Policy-as-code gate runs on every PR: unencrypted sensitive flows, internet→data-tier paths, non-FedRAMP SaaS, residency violations, PCI scope leaks. Violations block merge. | `src/arbot/policy.py` |
| **CRO / Board Risk Committee:** "What is our risk concentration right now?" | Explainable 0-100 score per request and a live portfolio dashboard by regime, tier, SLA and waiver. | `docs/DASHBOARD.md` |
| **CFO:** "Why was $18M approved without me?" | Spend over a threshold auto-adds the CFO as a required approver. | `arb/config/board.yaml` |
| **CTO:** "ARB is a monthly meeting where decisions die." | SLA clock per risk tier, overdue reviews surfaced to executives, async approval in the PR. | `routing.py` |
| **Regulator / Auditor:** "Prove who approved this, under which policy, and that records weren't edited." | Hash-chained, HMAC-signable ledger commits to request digest, policy digest, board digest, approving roles. `arbot ledger verify` detects any edit, deletion or reorder. | `ledger.py`, tests |
| **Internal Audit:** "Exceptions never expire." | Waivers are time-boxed, need a named authority, capped at 180 days; expired waivers block merge automatically. | `EXC-001..004` |
| **Counsel:** "The author approved their own change." | Separation of duties: author/owner reviews never count toward quorum. | `role_status` |

## Architecture

```mermaid
flowchart LR
  subgraph DEV["Delivery team"]
    A[Architect writes ACR YAML<br/>components + data flows + controls] --> PR[Open Pull Request]
  end
  subgraph GATE["GitHub Actions: ARB Gate"]
    V[Schema validation] --> P[Policy engine<br/>NIST / PCI / SOX / DORA / FedRAMP / AI]
    P --> W[Waiver check<br/>authority + expiry]
    W --> R[Risk scoring 0-100<br/>explainable]
    R --> Q[Routing: required roles<br/>tier + triggers + cost]
    Q --> D[Diagram generator<br/>violations in red]
  end
  PR --> V
  D --> C[Sticky PR comment<br/>+ labels + required check]
  C --> BOARD[Board reviews in PR<br/>CODEOWNERS / role map]
  BOARD -->|quorum met, no unwaived blocks| M[Merge]
  M --> L[(Hash-chained decision ledger)]
  M --> DASH[Executive dashboard]
  L -.->|head hash| SIEM[SIEM / WORM store / regulator]
```

### What happens on a pull request

```mermaid
sequenceDiagram
  participant Arch as Architect
  participant GH as GitHub PR
  participant Bot as arbot (Actions)
  participant Roles as Board roles
  participant Led as Ledger
  Arch->>GH: Open PR with arb/requests/ACR-XXXX.yaml
  GH->>Bot: pull_request event
  Bot->>GH: Sticky comment: diagram, findings, risk score, quorum table
  Bot->>GH: Labels risk:high, arb:pending-review. Status check FAILS until resolved
  Roles->>GH: Review (approve / request changes)
  GH->>Bot: pull_request_review event
  Bot->>Bot: Recompute quorum (latest review wins, author excluded)
  Bot->>GH: Status check passes when APPROVED
  GH->>Led: On merge, append signed entry (request+policy+board digests)
  Led->>GH: Commit ledger + refresh docs/DASHBOARD.md
```

### Why the ledger holds up in an audit

```mermaid
flowchart LR
  G[genesis 000...] --> E1[#1 ACR-0005 APPROVED<br/>prev=000... hash=h1]
  E1 --> E2[#2 ... prev=h1 hash=h2]
  E2 --> E3[#3 ... prev=h2 hash=h3]
  E3 --> H[(head hash h3<br/>exported to WORM / SIEM)]
```
Edit entry 2 and its hash no longer matches; delete it and entry 3's `prev` breaks; reorder and `seq` breaks. With `ARB_LEDGER_KEY` set (store in KMS/HSM-backed secrets), each entry carries an HMAC so only your pipeline can mint entries.

## Quick start (60 seconds, no cloud needed)

```bash
pip install -e .            # only dependency: PyYAML
make test                   # 20 tests
arbot validate
arbot evaluate arb/requests/ACR-0001-payments-modernization.yaml --today 2026-11-26 --markdown
arbot dashboard --today 2026-11-26 --out docs/DASHBOARD.md
arbot ledger verify
```

Sample portfolio in `arb/requests/` (each is a realistic scenario):

| ACR | Scenario | Result today |
|---|---|---|
| 0001 | Bank: Tier-0 card payments offload (PCI, SOX, DORA) | ⛔ Blocked: plaintext ledger flow, CHD in non-PCI zone, critical vendor with no exit plan |
| 0002 | Federal: citizen benefits portal (FedRAMP High, CUI) | ⏳ Pending: compliant design, awaiting 6 roles |
| 0003 | Fortune 100: GenAI copilot over client data | ⛔ Blocked: no model risk review, critical vendor w/o assurance, waiver exceeds max term |
| 0004 | Parastatal: national grid SCADA analytics | ⏳ Pending: on-prem historian covered by waiver expiring in 14 days |
| 0005 | Low-risk internal search upgrade | ✅ Approved with one review, recorded in ledger |

## Go live on GitHub (about 15 minutes)

```bash
git init && git add -A && git commit -m "ARB as code"
gh repo create YOUR_ORG/arb-as-code --private --source=. --push

# 1. Map real people: edit arb/config/board.yaml roles -> GitHub handles/teams
# 2. Secrets: gh secret set ARB_LEDGER_KEY  (HMAC key from your KMS/HSM)
# 3. Branch protection on main (Settings -> Rules):
#      - Require PR + CODEOWNERS review, dismiss stale approvals
#      - Require status check "gate" (ARB Gate / gate)
#      - Require signed commits, linear history, no force-push, no admin bypass
# 4. Create labels: arb:approved, arb:pending-review, arb:changes-requested, arb:blocked, risk:low|medium|high|critical
# 5. Open a PR that adds or edits an ACR and watch the bot comment
```

For GitHub Enterprise Server / GHE.com set `GITHUB_API_URL`. For air-gapped or FedRAMP-bound environments, everything except `arbot ci` / `--pr` runs fully offline; feed reviews with `--reviews reviews.json`.

## Writing an ACR

An Architecture Change Request is a YAML file: owner, sponsor, business case, frameworks in scope, components (with trust zone and hosting), data flows (classification, encryption), vendors, resilience targets, controls attestations and waivers. See `arb/requests/` for complete examples. Structural errors (unknown component in a flow, bad zone, missing fields) fail validation before any policy runs.

## Policy catalog

| Rule | Severity | Control mapping |
|---|---|---|
| SEC-001 Unencrypted confidential+ data in flight | block | NIST SC-8, PCI 4.2.1, ISO A.8.24 |
| SEC-002/003 Restricted data in internet zone; internet→data tier bypass | block | NIST SC-7, AC-4 |
| PCI-001 Cardholder data outside PCI zone | block | PCI DSS 1.2, 1.4 |
| FED-001 Non-gov hosting / non-FedRAMP SaaS for federal workloads | block | FedRAMP, NIST SA-9 |
| RES-002 Data residency violation | block | GDPR Art. 44, NIST SA-9(5) |
| SOX-001 Missing segregation of duties / change audit trail | block | SOX 404 |
| DORA-001 Critical ICT third party without exit plan | block | DORA Art. 28 |
| VEN-001 High/critical vendor without assurance evidence | warn/block | NIST SR-6 |
| AI-001/002 AI on sensitive data without model risk review; no human-in-loop | block/warn | SR 11-7, NIST AI RMF, EU AI Act |
| RES-001 Tier-0 resilience (RTO ≤ 15m, RPO ≤ 5m, multi-region) | block/warn | NIST CP-2, DORA Art. 11 |
| EXC-001..004 Expired / unauthorized / over-long waivers | block/warn | Risk acceptance policy |

Thresholds live in `arb/policies/policy-pack.yaml`; roles, quorum, SLAs and waiver authorities in `arb/config/board.yaml`. Both are CODEOWNERS-protected, and their digests are sealed into every ledger entry so you can prove *which rules* governed *which decision*.

## Honest limits

- The gate is only as good as the ACR's accuracy. Pair it with IaC scanning and architecture-drift detection (the ACR data-flow schema is designed to be generated from Terraform/Structurizr later).
- The policy pack encodes common interpretations of these frameworks. Have your compliance counsel and control owners ratify the mappings before relying on them for attestation.
- `arbot ci`, the review fetch and comment upsert are tested against a mocked GitHub API but need a one-time dry run in your org with a real token.
- Control mappings are references, not certification.

## Roadmap

1. Generate ACR data flows from Terraform plans and Structurizr/C4 DSL.
2. OPA/Rego export of the policy pack for runtime admission control.
3. Slack/Teams nudges at 50% and 100% of SLA; auto-escalation to the sponsor.
4. SARIF output into GitHub code scanning; signed attestations (Sigstore) per ledger head.

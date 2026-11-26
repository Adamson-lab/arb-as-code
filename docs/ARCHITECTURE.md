# Design notes

## Principles
1. **Decision as code.** The decision, its inputs and its approvers are files and Git history, reviewable and diffable.
2. **Deterministic and explainable.** No ML in the gate. Every block cites a rule ID and control reference; every risk point has a named cause.
3. **Governance of the governance.** `arb/config` and `arb/policies` are CODEOWNERS-protected; their SHA-256 is sealed into each ledger entry.
4. **Separation of duties by construction.** The author and the ACR owner cannot satisfy any role.
5. **Offline first.** Everything except GitHub API calls runs air-gapped.

## Decision state machine
```mermaid
stateDiagram-v2
  [*] --> BLOCKED: unwaived policy violation
  [*] --> PENDING_REVIEW: no blocks, quorum incomplete
  BLOCKED --> PENDING_REVIEW: fixed or validly waived
  PENDING_REVIEW --> CHANGES_REQUESTED: a required role requests changes
  CHANGES_REQUESTED --> PENDING_REVIEW: author revises, review re-submitted
  PENDING_REVIEW --> APPROVED: all required roles approved
  APPROVED --> BLOCKED: waiver expires or new push introduces violation
  APPROVED --> [*]: merge, ledger entry sealed
```

## Threat model (abridged)
| Threat | Mitigation |
|---|---|
| Author self-approves | Author/owner excluded from quorum |
| Reviewer approval goes stale after changes | Branch protection: dismiss stale reviews on push |
| Weaken policy to pass a risky change | Policy/board files CODEOWNERS-protected; digests in ledger |
| Edit history after the fact | Hash chain + HMAC; export head hash to WORM storage |
| Forever-exceptions | Waivers capped at 180 days, authority-checked, expiry blocks |
| Supply chain | Single dependency (PyYAML); GitHub client uses stdlib only |

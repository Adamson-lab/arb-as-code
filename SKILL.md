---
name: arb-as-code
description: Helps architects and engineering teams operate the arb-as-code Architecture Review Board workflow: prepare and inspect Architecture Change Requests, run documented validation and evaluation commands, interpret policy findings and risk-routing outputs, and verify the decision ledger. Use when working in a repository containing the arbot CLI and arb/ configuration.
---

# arb-as-code — Architecture Review Board workflow

## Purpose

Use this skill to help a user work with the `arb-as-code` repository, a Python-based Architecture Review Board (ARB) workflow driven by GitHub pull requests. The repository describes ACR YAML validation, policy-as-code checks, risk scoring, approval routing, waiver controls, dashboard generation, and a hash-chained decision ledger.

This skill is an operating guide for the repository. **The `arbot` program and its configured policies are the source of execution results. Do not simulate a successful validation, approval, compliance attestation, or ledger verification.**

## When to use

Activate when the user asks to:
- create, review, or troubleshoot an Architecture Change Request (ACR);
- validate ACR YAML or evaluate architecture policy findings;
- understand risk scores, approval roles, quorum, waivers, or separation of duties;
- generate or interpret the ARB dashboard;
- verify or explain the decision ledger;
- prepare a pull-request-based architecture review using this repository.

## Initial checks

1. Confirm the working directory is the intended `arb-as-code` checkout.
2. Inspect `README.md`, `pyproject.toml`, relevant files under `arb/`, `src/arbot/`, `docs/`, and `tests/` before making repository-specific claims.
3. Check the installed CLI with `arbot --help` and relevant subcommand help before using any command whose syntax is not explicitly documented below.
4. Check the repository's Python environment. The project metadata specifies Python `>=3.10` and the runtime dependency `PyYAML>=6.0`.
5. Do not assume GitHub credentials, repository secrets, branch protection, real board identities, or external integrations are configured.

## Documented quick-start commands

Run commands from the repository root. If dependencies are not installed, the README documents:

```bash
pip install -e .
make test
arbot validate
arbot evaluate arb/requests/ACR-0001-payments-modernization.yaml --today YYYY-MM-DD --markdown
arbot dashboard --today YYYY-MM-DD --out docs/DASHBOARD.md
arbot ledger verify
```

Replace `YYYY-MM-DD` with the user's intended evaluation date. Do not silently substitute a date where the date affects policy or waiver expiry. The README's sample date is illustrative, not a current-date default.

Before running a command, explain whether it is read-only or writes generated output. In particular, dashboard generation writes the requested output file. Ask before overwriting existing user work.

## ACR authoring and review

The repository describes an ACR as YAML containing fields such as:
- owner and sponsor;
- business case;
- frameworks in scope;
- components, trust zones, and hosting;
- data flows, classification, and encryption;
- vendors;
- resilience targets;
- control attestations and waivers.

Use the existing request files and schema/configuration in the checkout as the authoritative examples. Do not invent required YAML keys, accepted enum values, component names, trust zones, policy thresholds, or waiver authorities. If a field or rule is unclear, inspect the repository implementation and examples, or ask the user.

Recommended review sequence:
1. Understand the proposed architecture change and business context.
2. Map components, hosting, trust zones, data classifications, and data flows using the repository's schema.
3. Identify applicable regulatory/control frameworks based on the user's stated scope; do not decide legal applicability on the user's behalf.
4. Check vendors, resilience targets, control attestations, and waiver details.
5. Run the documented validator and evaluator.
6. Report each actual finding with its severity, policy identifier, evidence, and remediation path where available.
7. Explain which approval roles/quorum are required based on the checked-in board configuration.
8. Never represent a pending or blocked request as approved.

## Policy and risk interpretation

The README describes policy areas including unencrypted confidential data in transit, restricted data in internet zones, internet-to-data-tier bypass, cardholder data outside a PCI zone, non-government hosting for federal workloads, data residency, segregation of duties, critical third-party exit plans, vendor assurance, AI model-risk review, human oversight, resilience, and waiver expiry/authority.

Treat the checked-in policy pack and code as authoritative for actual behavior. Framework references are mappings, not certification. The repository explicitly advises that compliance counsel and control owners ratify mappings before relying on them for attestation.

Risk scores are described as explainable 0–100 scores. Report the score produced by the tool; do not estimate or fabricate one.

## Approvals, waivers, and ledger

- Use the configured board roles, quorum, SLAs, and waiver authorities; do not assume generic executive roles.
- Respect separation of duties. The repository states that author/owner reviews do not count toward quorum.
- Waivers are described as time-boxed, authority-approved, and capped at 180 days. Verify the exact configured rules in the checkout.
- The ledger is described as hash-chained and supports verification through `arbot ledger verify`.
- If `ARB_LEDGER_KEY` / HMAC signing is relevant, never ask the user to paste secrets into chat. Refer them to their approved secrets manager/KMS/HSM workflow.
- Do not claim that a ledger is externally immutable or regulator-certified merely because it is hash-chained. Explain the repository's documented integrity model and any operational dependencies.

## GitHub workflow and safety

The README describes a pull-request workflow with validation, policy evaluation, waiver checks, risk scoring, role routing, generated diagrams/findings, review quorum, and ledger append on merge.

Before any GitHub write action, PR creation/update, merge, label change, branch-protection change, or secret operation:
1. inspect the exact proposed change;
2. explain the effect;
3. obtain explicit user approval;
4. use the repository's documented process and available credentials only.

The README notes that `arbot ci`, review fetching, and comment upsert are tested against a mocked GitHub API and require a one-time dry run in the user's organization with a real token. Do not claim live GitHub integration has been verified unless it has actually been tested in that organization.

For GitHub Enterprise Server / GHE.com, the README mentions `GITHUB_API_URL`. For air-gapped/FedRAMP-bound environments, it says workflows other than `arbot ci` / `--pr` can run offline; inspect actual command help and code before relying on a specific mode.

## Honest limitations

Always preserve these caveats:
- The gate depends on the accuracy and completeness of the ACR.
- The repository recommends pairing it with IaC scanning and architecture-drift detection.
- Framework/control mappings are common interpretations and require ratification by compliance counsel and control owners.
- A successful tool run is not a certification, legal opinion, audit opinion, or guarantee of regulatory compliance.
- GitHub integration behavior needs a real-organization dry run where indicated by the README.

## Response format

For a review, structure the response as:
1. **Change summary**
2. **Scope and assumptions**
3. **Validation results** — only actual command output
4. **Policy findings** — identifier, severity, evidence, recommended action
5. **Risk and approval routing** — actual configured output
6. **Waivers / exceptions**
7. **Ledger status**
8. **Limitations and next actions**

Clearly label anything not yet executed as "not run" or "not verified".

"""Orchestrates policy -> risk -> routing -> decision."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
import yaml
from . import model, policy, risk, routing

DECISIONS = ("BLOCKED", "CHANGES_REQUESTED", "PENDING_REVIEW", "APPROVED")


@dataclass
class Result:
    acr: model.ACR
    decision: str
    score: int
    tier: str
    breakdown: list
    findings: list
    required: dict
    approved: list
    changes: list
    missing: list
    ignored: list
    due: date
    sla_days_left: int
    structural: list

    @property
    def conditions(self):
        return [f for f in self.findings if f.severity == policy.WARN]


def load_board(path="arb/config/board.yaml"):
    return yaml.safe_load(Path(path).read_text())


def evaluate(acr: model.ACR, board: dict, pack: dict, reviews: list[dict] | None = None,
             today: date | None = None, author: str | None = None, owner_handle: str | None = None) -> Result:
    today = today or date.today()
    errs = model.structural_errors(acr)
    if errs:
        return Result(acr, "BLOCKED", 100, "critical", [("Structurally invalid request", 100)],
                      [policy.Finding("ACR-000", policy.BLOCK, e, [], "schema") for e in errs],
                      {}, [], [], [], [], today, 0, errs)
    findings = policy.apply_waivers(acr, policy.evaluate_rules(acr, pack), board, pack, today)
    sc, tier, breakdown = risk.score(acr, findings, pack)
    req = routing.required_roles(acr, tier, board)
    approved, changes, missing, ignored = routing.role_status(req, reviews or [], board, author, owner_handle or acr.get("owner_handle"))
    due = routing.add_business_days(acr.submitted_date, board["sla_business_days"][tier])
    left = routing.business_days_between(today, due)
    unwaived = [f for f in findings if f.severity == policy.BLOCK and not f.waived]
    if unwaived:
        decision = "BLOCKED"
    elif changes:
        decision = "CHANGES_REQUESTED"
    elif missing:
        decision = "PENDING_REVIEW"
    else:
        decision = "APPROVED"
    return Result(acr, decision, sc, tier, breakdown, findings, req, approved, changes, missing, ignored, due, left, [])

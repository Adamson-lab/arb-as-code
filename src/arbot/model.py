"""Architecture Change Request (ACR) model + loader. An ACR is a YAML file in arb/requests/."""
from __future__ import annotations
import hashlib, json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any
import yaml

DATA_CLASSES = ["public", "internal", "confidential", "restricted"]  # ascending sensitivity
ZONES = ["internet", "dmz", "app", "data", "pci", "enclave", "saas", "partner"]
REQUIRED = ["id", "title", "owner", "sponsor", "submitted", "change_type", "business_case", "components"]


def rank(data_class: str) -> int:
    return DATA_CLASSES.index(data_class) if data_class in DATA_CLASSES else 0


@dataclass
class ACR:
    raw: dict[str, Any]
    path: str = ""

    def __getattr__(self, k):  # convenient access to raw fields
        try:
            return self.__dict__["raw"][k]
        except KeyError:
            raise AttributeError(k)

    def get(self, k, default=None):
        return self.raw.get(k, default)

    @property
    def components(self) -> list[dict]:
        return self.raw.get("components", []) or []

    @property
    def flows(self) -> list[dict]:
        return self.raw.get("data_flows", []) or []

    @property
    def vendors(self) -> list[dict]:
        return self.raw.get("vendors", []) or []

    @property
    def frameworks(self) -> list[str]:
        return [f.lower() for f in (self.raw.get("frameworks") or [])]

    @property
    def waivers(self) -> list[dict]:
        return self.raw.get("waivers", []) or []

    @property
    def submitted_date(self) -> date:
        v = self.raw["submitted"]
        return v if isinstance(v, date) else date.fromisoformat(str(v))

    def component(self, name: str) -> dict | None:
        return next((c for c in self.components if c["name"] == name), None)

    def digest(self) -> str:
        blob = json.dumps(self.raw, sort_keys=True, default=str).encode()
        return hashlib.sha256(blob).hexdigest()


def load(path: str | Path) -> ACR:
    p = Path(path)
    raw = yaml.safe_load(p.read_text())
    if not isinstance(raw, dict):
        raise ValueError(f"{p}: not a YAML mapping")
    return ACR(raw=raw, path=str(p))


def structural_errors(acr: ACR) -> list[str]:
    errs = [f"missing required field '{k}'" for k in REQUIRED if k not in acr.raw]
    names = [c.get("name") for c in acr.components]
    if len(names) != len(set(names)):
        errs.append("duplicate component names")
    for c in acr.components:
        if c.get("zone") not in ZONES:
            errs.append(f"component '{c.get('name')}': zone must be one of {ZONES}")
    for f in acr.flows:
        for end in ("from", "to"):
            if f.get(end) not in names:
                errs.append(f"flow {f.get('from')}->{f.get('to')}: unknown component '{f.get(end)}'")
        if f.get("data_class") not in DATA_CLASSES:
            errs.append(f"flow {f.get('from')}->{f.get('to')}: data_class must be one of {DATA_CLASSES}")
    return errs

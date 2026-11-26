"""Thin GitHub REST client (stdlib only, no SDK in the supply chain)."""
from __future__ import annotations
import json, os, urllib.request

API = os.environ.get("GITHUB_API_URL", "https://api.github.com")


class GitHub:
    def __init__(self, repo: str, token: str, opener=urllib.request.urlopen):
        self.repo, self.token, self._open = repo, token, opener

    def _req(self, method: str, path: str, body: dict | None = None):
        req = urllib.request.Request(f"{API}/repos/{self.repo}{path}", method=method,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json",
                                              "X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json"})
        with self._open(req) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else None

    def pr(self, n: int):
        return self._req("GET", f"/pulls/{n}")

    def changed_files(self, n: int) -> list[str]:
        return [f["filename"] for f in self._req("GET", f"/pulls/{n}/files?per_page=100")]

    def reviews(self, n: int) -> list[dict]:
        return [{"user": r["user"]["login"], "state": r["state"], "submitted_at": r.get("submitted_at", "")}
                for r in self._req("GET", f"/pulls/{n}/reviews?per_page=100")]

    def upsert_comment(self, n: int, body: str, marker: str):
        for c in self._req("GET", f"/issues/{n}/comments?per_page=100"):
            if marker in c["body"]:
                return self._req("PATCH", f"/issues/comments/{c['id']}", {"body": body})
        return self._req("POST", f"/issues/{n}/comments", {"body": body})

    def set_labels(self, n: int, labels: list[str]):
        return self._req("PUT", f"/issues/{n}/labels", {"labels": labels})

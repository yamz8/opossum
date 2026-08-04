"""Minimal GitHub REST client used to enrich entries."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

API_ROOT = "https://api.github.com"
REPO_URL_RE = re.compile(
    r"^https?://(?:www\.)?github\.com/(?P<owner>[^/]+)/(?P<repo>[^/#?]+?)(?:\.git)?/?$"
)


@dataclass
class Repo:
    owner: str
    name: str
    description: str = ""
    stars: int = 0
    archived: bool = False
    homepage: str = ""

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.name}"


def parse_repo_url(url: str) -> tuple[str, str] | None:
    """Extract ``(owner, repo)`` from a GitHub repository URL."""
    match = REPO_URL_RE.match(url.strip())
    if not match:
        return None
    return match.group("owner"), match.group("repo")


def token() -> str:
    return os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""


def fetch_repo(owner: str, name: str, timeout: float = 10.0) -> Repo | None:
    """Fetch repository metadata, or ``None`` when it cannot be read."""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "opossum",
    }
    auth = token()
    if auth:
        headers["Authorization"] = f"Bearer {auth}"
    request = urllib.request.Request(f"{API_ROOT}/repos/{owner}/{name}", headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.load(response)
    except (urllib.error.URLError, json.JSONDecodeError, OSError):
        return None
    return Repo(
        owner=payload.get("owner", {}).get("login", owner),
        name=payload.get("name", name),
        description=(payload.get("description") or "").strip(),
        stars=payload.get("stargazers_count", 0),
        archived=bool(payload.get("archived")),
        homepage=(payload.get("homepage") or "").strip(),
    )


def describe(url: str, timeout: float = 10.0) -> str:
    """Best-effort one line description for a GitHub URL."""
    parsed = parse_repo_url(url)
    if parsed is None:
        return ""
    repo = fetch_repo(*parsed, timeout=timeout)
    return repo.description if repo else ""


def as_sentence(text: str) -> str:
    """Shape a repo description like an awesome list description."""
    text = " ".join(text.split())
    if not text:
        return ""
    text = text[0].upper() + text[1:]
    if not text.endswith((".", "!", "?")):
        text += "."
    return text

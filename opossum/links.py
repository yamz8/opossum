"""Link checking with the standard library only."""

from __future__ import annotations

import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Iterable

from .model import Entry

USER_AGENT = "opossum-link-checker (+https://github.com/yamz8/opossum)"
SKIPPED_SCHEMES = ("mailto:", "javascript:", "#")


@dataclass
class LinkResult:
    entry: Entry
    section: str
    status: int | None
    error: str = ""

    @property
    def ok(self) -> bool:
        return self.error == "" and self.status is not None and self.status < 400

    @property
    def label(self) -> str:
        if self.error:
            return self.error
        return str(self.status)


def _request(url: str, method: str, timeout: float) -> int:
    request = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.status


def check_url(url: str, timeout: float = 10.0) -> tuple[int | None, str]:
    """Return ``(status, error)`` for ``url``."""
    for method in ("HEAD", "GET"):
        try:
            return _request(url, method, timeout), ""
        except urllib.error.HTTPError as exc:
            # Plenty of servers reject HEAD but serve GET fine.
            if method == "HEAD" and exc.code in (403, 405, 501):
                continue
            return exc.code, ""
        except urllib.error.URLError as exc:
            return None, str(exc.reason)
        except Exception as exc:  # timeouts, bad redirects, malformed URLs
            return None, str(exc) or exc.__class__.__name__
    return None, "unreachable"


def checkable(entry: Entry) -> bool:
    """Only absolute http(s) links can be checked over the network."""
    url = entry.url.strip().lower()
    if url.startswith(SKIPPED_SCHEMES):
        return False
    return url.startswith(("http://", "https://"))


def check_entries(
    pairs: Iterable[tuple[str, Entry]],
    timeout: float = 10.0,
    concurrency: int = 8,
) -> list[LinkResult]:
    """Check every entry, preserving input order in the results."""
    pairs = [(section, entry) for section, entry in pairs if checkable(entry)]
    if not pairs:
        return []
    with ThreadPoolExecutor(max_workers=max(1, concurrency)) as pool:
        outcomes = pool.map(lambda pair: check_url(pair[1].url, timeout), pairs)
        return [
            LinkResult(entry=entry, section=section, status=status, error=error)
            for (section, entry), (status, error) in zip(pairs, outcomes)
        ]

"""Firecrawl web-to-Markdown ingestion adapter and deterministic evidence-fact extractor."""
from __future__ import annotations

import json
import os
import re
import urllib.request

EVENT_OR_SIGNAL_RE = re.compile(
    r"\b(?:WHX Dubai|AAOS \d{4}|EFORT|DKOU|DMEA|Money20/20|KubeCon|Slush|DICOM|Quest \d|ISO 27001|GDPR|SOC 2)\b",
    re.I,
)


def extract_evidence_facts(markdown: str, *, max_facts: int = 5) -> tuple[str, ...]:
    """Extract verifiable signal tokens and H1/H2 headings from scraped Markdown."""
    seen: list[str] = []
    for match in EVENT_OR_SIGNAL_RE.findall(markdown or ""):
        norm = match.strip()
        if norm and norm.lower() not in {s.lower() for s in seen}:
            seen.append(norm)
            if len(seen) >= max_facts:
                return tuple(seen)

    for line in (markdown or "").splitlines():
        s = line.strip()
        if s.startswith(("# ", "## ")):
            heading = s.lstrip("# ").strip()
            if 3 <= len(heading) <= 60 and heading.lower() not in {x.lower() for x in seen}:
                seen.append(heading)
                if len(seen) >= max_facts:
                    break
    return tuple(seen)


class FirecrawlAdapter:
    """Thin HTTP client for Firecrawl /v1/scrape (optional live mode via FIRECRAWL_API_KEY)."""

    def __init__(self, api_key: str | None = None, base_url: str = "https://api.firecrawl.dev/v1/scrape") -> None:
        self._api_key = api_key or os.environ.get("FIRECRAWL_API_KEY", "")
        self._base_url = base_url

    def scrape_markdown(self, url: str) -> str:
        if not self._api_key:
            raise ValueError("FIRECRAWL_API_KEY is required for live Firecrawl scraping")
        req = urllib.request.Request(
            self._base_url,
            data=json.dumps({"url": url, "formats": ["markdown"]}).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return str((data.get("data") or {}).get("markdown", ""))

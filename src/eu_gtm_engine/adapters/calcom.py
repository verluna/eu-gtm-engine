"""Cal.com booking-link injector with UTM campaign attribution."""
from __future__ import annotations

import urllib.parse


def build_calcom_booking_url(
    base_slug_url: str,
    *,
    campaign_id: str,
    company: str,
    channel: str,
) -> str:
    base = base_slug_url.strip().rstrip("/")
    params = urllib.parse.urlencode(
        {
            "utm_source": "eu-gtm-engine",
            "utm_campaign": campaign_id.strip(),
            "utm_medium": channel.lower(),
            "company": company.strip(),
        }
    )
    return f"{base}?{params}"

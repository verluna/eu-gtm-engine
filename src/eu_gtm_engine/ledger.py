"""Idempotent SQLite lead state ledger preventing duplicate enrollments."""
from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class EnrollmentReceipt:
    idempotency_key: str
    inserted: bool
    channel: str
    status: str


class LeadLedger:
    def __init__(self, db_path: str = ":memory:") -> None:
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS lead_enrollments (
                idempotency_key TEXT PRIMARY KEY,
                campaign_id TEXT NOT NULL,
                email TEXT NOT NULL,
                country TEXT NOT NULL,
                channel TEXT NOT NULL,
                hook TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        self._conn.commit()

    @staticmethod
    def compute_key(campaign_id: str, email: str) -> str:
        norm = f"{campaign_id.strip().lower()}::{email.strip().lower()}"
        return hashlib.sha256(norm.encode("utf-8")).hexdigest()

    def record_enrollment(
        self,
        *,
        campaign_id: str,
        email: str,
        country: str,
        channel: str,
        hook: str,
    ) -> EnrollmentReceipt:
        key = self.compute_key(campaign_id, email)
        cur = self._conn.execute(
            "SELECT channel, status FROM lead_enrollments WHERE idempotency_key = ?",
            (key,),
        )
        existing = cur.fetchone()
        if existing is not None:
            return EnrollmentReceipt(
                idempotency_key=key,
                inserted=False,
                channel=existing[0],
                status=existing[1],
            )

        status = "QUEUED"
        self._conn.execute(
            """
            INSERT INTO lead_enrollments (idempotency_key, campaign_id, email, country, channel, hook, status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (key, campaign_id.strip(), email.strip().lower(), country.strip().upper(), channel, hook, status),
        )
        self._conn.commit()
        return EnrollmentReceipt(idempotency_key=key, inserted=True, channel=channel, status=status)

    def count(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM lead_enrollments").fetchone()
        return int(row[0]) if row else 0

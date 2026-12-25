"""Persistencia liviana para el flujo editorial HITL."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone


REVIEW = "review"
APPROVED = "approved"
READY_TO_PUBLISH = "ready_to_publish"
PUBLISHED = "published"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _digest(value: object) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class HitlStore:
    """Guarda runs, decisiones y hashes sin duplicar el contenido editorial."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._ensure_schema()

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _ensure_schema(self):
        with self._connect() as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS hitl_runs (
                    run_id TEXT PRIMARY KEY,
                    pipeline TEXT NOT NULL,
                    status TEXT NOT NULL,
                    candidate_ids TEXT NOT NULL,
                    candidate_hash TEXT NOT NULL,
                    selected_ids TEXT,
                    approval_hash TEXT,
                    rendered_hash TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    approved_at TEXT,
                    published_at TEXT
                )"""
            )
            conn.execute(
                """CREATE TABLE IF NOT EXISTS hitl_decisions (
                    run_id TEXT NOT NULL,
                    article_id INTEGER NOT NULL,
                    decision TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    comment TEXT NOT NULL DEFAULT '',
                    decided_at TEXT NOT NULL,
                    PRIMARY KEY (run_id, article_id),
                    FOREIGN KEY (run_id) REFERENCES hitl_runs(run_id)
                )"""
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_hitl_runs_status ON hitl_runs(status)"
            )
            columns = {
                row[1] for row in conn.execute("PRAGMA table_info(hitl_runs)")
            }
            if "package_hash" not in columns:
                conn.execute("ALTER TABLE hitl_runs ADD COLUMN package_hash TEXT")
            conn.commit()

    def create_run(self, candidate_ids: list[int], pipeline: str = "pasquin") -> dict:
        ids = sorted({int(article_id) for article_id in candidate_ids})
        if not ids:
            raise ValueError("No se puede crear un HITL run sin candidatos")
        now = _now()
        run = {
            "run_id": uuid.uuid4().hex,
            "pipeline": pipeline,
            "status": REVIEW,
            "candidate_ids": ids,
            "candidate_hash": _digest(ids),
            "created_at": now,
            "updated_at": now,
        }
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO hitl_runs
                   (run_id, pipeline, status, candidate_ids, candidate_hash,
                    created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    run["run_id"], pipeline, REVIEW, json.dumps(ids),
                    run["candidate_hash"], now, now,
                ),
            )
            conn.commit()
        return run

    def get_run(self, run_id: str) -> dict | None:
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM hitl_runs WHERE run_id = ?", (run_id,)
            ).fetchone()
            if not row:
                return None
            result = dict(row)
            for key in ("candidate_ids", "selected_ids"):
                result[key] = json.loads(result[key]) if result[key] else []
            return result

    def record_decision(
        self, run_id: str, article_id: int, decision: str,
        actor: str = "local", comment: str = "",
    ):
        if decision not in {"include", "omit"}:
            raise ValueError(f"Decisión HITL inválida: {decision}")
        now = _now()
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO hitl_decisions
                   (run_id, article_id, decision, actor, comment, decided_at)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT(run_id, article_id) DO UPDATE SET
                     decision=excluded.decision, actor=excluded.actor,
                     comment=excluded.comment, decided_at=excluded.decided_at""",
                (run_id, article_id, decision, actor, comment, now),
            )
            conn.execute(
                "UPDATE hitl_runs SET updated_at = ? WHERE run_id = ?",
                (now, run_id),
            )
            conn.commit()

    def decisions(self, run_id: str) -> dict[int, dict]:
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM hitl_decisions WHERE run_id = ?", (run_id,)
            ).fetchall()
            return {row["article_id"]: dict(row) for row in rows}

    def approve(self, run_id: str, actor: str = "local") -> dict:
        run = self.get_run(run_id)
        if not run:
            raise ValueError(f"HITL run inexistente: {run_id}")
        decisions = self.decisions(run_id)
        missing = set(run["candidate_ids"]) - set(decisions)
        if missing:
            raise ValueError(f"Faltan decisiones para: {sorted(missing)}")
        selected = sorted(
            article_id for article_id, item in decisions.items()
            if item["decision"] == "include"
        )
        approval_hash = _digest({
            "candidate_hash": run["candidate_hash"],
            "selected_ids": selected,
        })
        now = _now()
        with self._connect() as conn:
            conn.execute(
                """UPDATE hitl_runs
                   SET status=?, selected_ids=?, approval_hash=?,
                       approved_at=?, updated_at=?
                   WHERE run_id=? AND status=?""",
                (
                    APPROVED, json.dumps(selected), approval_hash, now, now,
                    run_id, REVIEW,
                ),
            )
            conn.commit()
        updated = self.get_run(run_id)
        updated["approved_by"] = actor
        return updated

    def mark_rendered(
        self, run_id: str, text: str, second_message: str = "",
    ) -> dict:
        run = self.get_run(run_id)
        if not run or run["status"] not in {APPROVED, READY_TO_PUBLISH}:
            raise ValueError("El borrador no tiene una aprobación HITL válida")
        package_hash = _digest({
            "main_message": text,
            "second_message": second_message,
        })
        if run["status"] == READY_TO_PUBLISH:
            if run["package_hash"] == package_hash:
                return run
            raise ValueError("El paquete renderizado cambió después de la aprobación")
        now = _now()
        with self._connect() as conn:
            conn.execute(
                """UPDATE hitl_runs
                   SET status=?, rendered_hash=?, package_hash=?, updated_at=?
                   WHERE run_id=? AND status=?""",
                (READY_TO_PUBLISH, package_hash, package_hash, now, run_id, APPROVED),
            )
            conn.commit()
        return self.get_run(run_id)

    def authorize_publish(self, text: str, second_message: str = "") -> dict | None:
        package_hash = _digest({
            "main_message": text,
            "second_message": second_message,
        })
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                """SELECT * FROM hitl_runs
                   WHERE status=? AND package_hash=?
                   ORDER BY updated_at DESC LIMIT 1""",
                (READY_TO_PUBLISH, package_hash),
            ).fetchone()
            return dict(row) if row else None

    def mark_published(self, run_id: str):
        now = _now()
        with self._connect() as conn:
            conn.execute(
                """UPDATE hitl_runs SET status=?, published_at=?, updated_at=?
                   WHERE run_id=? AND status=?""",
                (PUBLISHED, now, now, run_id, READY_TO_PUBLISH),
            )
            conn.commit()

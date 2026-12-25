import sqlite3
from contextlib import closing

import pytest

from informativo_raw.hitl import APPROVED, PUBLISHED, READY_TO_PUBLISH, REVIEW, HitlStore
from informativo_raw import pasquin_data


def test_run_resumes_and_publish_requires_exact_render(tmp_path):
    store = HitlStore(str(tmp_path / "hitl.db"))
    run = store.create_run([3, 1, 3])

    store.record_decision(run["run_id"], 1, "include")
    store.record_decision(run["run_id"], 3, "omit")
    approved = store.approve(run["run_id"])

    assert approved["status"] == APPROVED
    assert approved["selected_ids"] == [1]

    rendered = store.mark_rendered(run["run_id"], "draft exacto", "segundo exacto")
    assert rendered["status"] == READY_TO_PUBLISH
    assert store.mark_rendered(
        run["run_id"], "draft exacto", "segundo exacto"
    )["status"] == READY_TO_PUBLISH
    with pytest.raises(ValueError, match="cambió"):
        store.mark_rendered(run["run_id"], "draft cambiado", "segundo exacto")
    assert store.authorize_publish(
        "draft exacto", "segundo exacto"
    )["run_id"] == run["run_id"]
    assert store.authorize_publish("draft exacto", "segundo alterado") is None


def test_approval_rejects_missing_decisions(tmp_path):
    store = HitlStore(str(tmp_path / "hitl.db"))
    run = store.create_run([1, 2])
    store.record_decision(run["run_id"], 1, "include")

    with pytest.raises(ValueError, match="Faltan decisiones"):
        store.approve(run["run_id"])


def test_batch_review_records_one_decision_per_candidate(tmp_path, monkeypatch):
    store = HitlStore(str(tmp_path / "hitl.db"))
    run = store.create_run([1, 2])
    articles = [
        {"id": 1, "title": "Primera", "source": "A"},
        {"id": 2, "title": "Segunda", "source": "B"},
    ]
    monkeypatch.setattr(pasquin_data, "clasificar_articulo", lambda _: "NACIONALES")
    monkeypatch.setattr("builtins.input", lambda: "y,n")

    selected = pasquin_data._do_review(articles, store, run["run_id"], batch=True)

    assert selected == [1]
    assert store.decisions(run["run_id"])[2]["decision"] == "omit"


def test_mark_published_prevents_replay(tmp_path):
    store = HitlStore(str(tmp_path / "hitl.db"))
    run = store.create_run([10])
    store.record_decision(run["run_id"], 10, "include")
    store.approve(run["run_id"])
    store.mark_rendered(run["run_id"], "mensaje principal", "segundo mensaje")

    assert store.authorize_publish("mensaje principal", "segundo mensaje")["run_id"] == run["run_id"]

    store.mark_published(run["run_id"])
    published = store.get_run(run["run_id"])
    assert published["status"] == PUBLISHED
    assert published["published_at"] is not None
    assert store.authorize_publish("mensaje principal", "segundo mensaje") is None


def test_mark_published_ignores_run_not_ready(tmp_path):
    store = HitlStore(str(tmp_path / "hitl.db"))
    run = store.create_run([5])
    store.record_decision(run["run_id"], 5, "include")
    store.approve(run["run_id"])

    store.mark_published(run["run_id"])
    current = store.get_run(run["run_id"])
    assert current["status"] == APPROVED
    assert current["published_at"] is None


def test_create_run_empty_raises_value_error(tmp_path):
    store = HitlStore(str(tmp_path / "hitl.db"))

    with pytest.raises(ValueError, match="sin candidatos"):
        store.create_run([])


def test_get_run_missing_returns_none(tmp_path):
    store = HitlStore(str(tmp_path / "hitl.db"))

    assert store.get_run("inexistente") is None


def test_record_decision_rejects_invalid_and_overwrites_existing(tmp_path):
    store = HitlStore(str(tmp_path / "hitl.db"))
    run = store.create_run([7])

    with pytest.raises(ValueError, match="Decisión HITL inválida"):
        store.record_decision(run["run_id"], 7, "tal_vez")

    store.record_decision(run["run_id"], 7, "omit", actor="editor1", comment="descartar")
    store.record_decision(run["run_id"], 7, "include", actor="editor2", comment="rescatar")

    decision = store.decisions(run["run_id"])[7]
    assert decision["decision"] == "include"
    assert decision["actor"] == "editor2"
    assert decision["comment"] == "rescatar"


def test_approve_missing_run_raises_value_error(tmp_path):
    store = HitlStore(str(tmp_path / "hitl.db"))

    with pytest.raises(ValueError, match="inexistente"):
        store.approve("run-fantasma")


def test_reapprove_after_leaving_review_keeps_original_approval(tmp_path):
    store = HitlStore(str(tmp_path / "hitl.db"))
    run = store.create_run([1, 2])
    store.record_decision(run["run_id"], 1, "include")
    store.record_decision(run["run_id"], 2, "omit")
    first = store.approve(run["run_id"])

    # Aunque cambie una decisión después, el UPDATE exige status == REVIEW.
    store.record_decision(run["run_id"], 2, "include")
    second = store.approve(run["run_id"])

    assert first["status"] == APPROVED
    assert second["status"] == APPROVED
    assert second["selected_ids"] == [1]
    assert second["approval_hash"] == first["approval_hash"]
    assert second["approved_at"] == first["approved_at"]


def test_mark_rendered_rejects_unapproved_review_run(tmp_path):
    store = HitlStore(str(tmp_path / "hitl.db"))
    run = store.create_run([1])
    assert store.get_run(run["run_id"])["status"] == REVIEW

    with pytest.raises(ValueError, match="aprobación HITL válida"):
        store.mark_rendered(run["run_id"], "borrador sin aprobar", "")


def test_legacy_schema_migrates_missing_package_hash(tmp_path):
    legacy_db = tmp_path / "legacy_hitl.db"
    with closing(sqlite3.connect(legacy_db)) as conn, conn:
        conn.execute(
            """CREATE TABLE hitl_runs (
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
            """INSERT INTO hitl_runs
               (run_id, pipeline, status, candidate_ids, candidate_hash,
                created_at, updated_at)
               VALUES ('legacy1', 'pasquin', 'review', '[1, 2]', 'hash123',
                       '2026-01-01T00:00:00+00:00', '2026-01-01T00:00:00+00:00')"""
        )
        conn.commit()

    store = HitlStore(str(legacy_db))

    with closing(sqlite3.connect(legacy_db)) as conn, conn:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(hitl_runs)")}
    assert "package_hash" in columns

    legacy_run = store.get_run("legacy1")
    assert legacy_run["run_id"] == "legacy1"
    assert legacy_run["candidate_ids"] == [1, 2]
    assert legacy_run["package_hash"] is None

import pytest

from informativo_raw.hitl import APPROVED, READY_TO_PUBLISH, HitlStore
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

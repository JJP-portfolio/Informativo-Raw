import pytest

from informativo_raw.hitl import APPROVED, READY_TO_PUBLISH, HitlStore


def test_run_resumes_and_publish_requires_exact_render(tmp_path):
    store = HitlStore(str(tmp_path / "hitl.db"))
    run = store.create_run([3, 1, 3])

    store.record_decision(run["run_id"], 1, "include")
    store.record_decision(run["run_id"], 3, "omit")
    approved = store.approve(run["run_id"])

    assert approved["status"] == APPROVED
    assert approved["selected_ids"] == [1]

    rendered = store.mark_rendered(run["run_id"], "draft exacto")
    assert rendered["status"] == READY_TO_PUBLISH
    assert store.mark_rendered(run["run_id"], "draft exacto")["status"] == READY_TO_PUBLISH
    with pytest.raises(ValueError, match="cambió"):
        store.mark_rendered(run["run_id"], "draft cambiado")
    assert store.authorize_publish("draft exacto")["run_id"] == run["run_id"]
    assert store.authorize_publish("draft alterado") is None


def test_approval_rejects_missing_decisions(tmp_path):
    store = HitlStore(str(tmp_path / "hitl.db"))
    run = store.create_run([1, 2])
    store.record_decision(run["run_id"], 1, "include")

    with pytest.raises(ValueError, match="Faltan decisiones"):
        store.approve(run["run_id"])

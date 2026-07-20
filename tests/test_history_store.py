from pdf_translate_workbench.history_store import HistoryStore


def test_new_tasks_are_returned_newest_first(tmp_path):
    store = HistoryStore(tmp_path / "history.sqlite3")

    earlier = store.create_task("old.pdf", "en", "zh", "/tmp/old", "default")
    later = store.create_task("new.pdf", "en", "zh", "/tmp/new", "default")

    assert [task["id"] for task in store.list_tasks()] == [later["id"], earlier["id"]]


def test_complete_task_records_result_paths(tmp_path):
    store = HistoryStore(tmp_path / "history.sqlite3")
    task = store.create_task("paper.pdf", "en", "zh", "/tmp/paper", "default")

    store.mark_running(task["id"])
    store.complete_task(task["id"], "/tmp/mono.pdf", "/tmp/dual.pdf", 4.2)

    completed = store.get_task(task["id"])
    assert completed["status"] == "completed"
    assert completed["mono_path"] == "/tmp/mono.pdf"
    assert completed["dual_path"] == "/tmp/dual.pdf"
    assert completed["duration_seconds"] == 4.2


def test_failed_task_can_return_to_queue_for_retry(tmp_path):
    store = HistoryStore(tmp_path / "history.sqlite3")
    task = store.create_task("paper.pdf", "en", "zh", "/tmp/paper", "default")
    store.fail_task(task["id"], "network unavailable")

    retried = store.requeue_task(task["id"])

    assert retried["status"] == "queued"
    assert retried["error_summary"] is None


def test_task_progress_is_persisted_with_a_human_readable_message(tmp_path):
    store = HistoryStore(tmp_path / "history.sqlite3")
    task = store.create_task("paper.pdf", "en", "zh", "/tmp/paper", "default")

    assert task["progress"] == 0
    store.update_progress(task["id"], 42, "正在翻译第 3/7 页")

    updated = store.get_task(task["id"])
    assert updated["progress"] == 42
    assert updated["progress_message"] == "正在翻译第 3/7 页"

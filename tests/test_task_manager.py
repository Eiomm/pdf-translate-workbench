import asyncio

from pdf_translate_workbench.task_manager import TaskManager
from pdf_translate_workbench.history_store import HistoryStore


def test_failed_task_can_be_retried(tmp_path):
    manager = TaskManager.with_test_dependencies(
        tmp_path,
        outcomes=[RuntimeError("network unavailable"), ("mono.pdf", "dual.pdf")],
    )
    task = manager.submit("paper.pdf", "en", "zh", "", "default", 4)

    asyncio.run(manager.wait_for(task["id"]))
    assert manager.get(task["id"])["status"] == "failed"

    manager.retry(task["id"])
    asyncio.run(manager.wait_for(task["id"]))
    assert manager.get(task["id"])["status"] == "completed"


def test_task_records_runner_progress_and_finishes_at_one_hundred_percent(tmp_path):
    class Settings:
        @staticmethod
        def read_api_key():
            return "test-api-key"

    class ProgressRunner:
        async def run(self, task, api_key, on_progress):
            await on_progress(50, "正在翻译第 1/2 页")
            return "mono.pdf", "dual.pdf"

    manager = TaskManager(HistoryStore(tmp_path / "history.sqlite3"), Settings(), ProgressRunner())
    task = manager.submit("paper.pdf", "en", "zh", "", "default", 4)

    asyncio.run(manager.wait_for(task["id"]))

    completed = manager.get(task["id"])
    assert completed["progress"] == 100
    assert completed["progress_message"] == "翻译完成"


def test_task_uses_the_active_profile_and_records_its_name(tmp_path):
    class Settings:
        @staticmethod
        def read_api_key():
            return None

    class Profiles:
        @staticmethod
        def active():
            return {"id": "personal", "name": "个人 SiliconFlow"}

        @staticmethod
        def read_api_key(profile_id):
            assert profile_id == "personal"
            return "sk-private"

    class Runner:
        async def run(self, task, api_key, on_progress):
            assert api_key == "sk-private"
            return "mono.pdf", "dual.pdf"

    manager = TaskManager(HistoryStore(tmp_path / "history.sqlite3"), Settings(), Runner(), profiles=Profiles())

    task = manager.submit("paper.pdf", "en", "zh", "", "manual/model-id", 4)

    assert task["profile_id"] == "personal"
    assert task["profile_name"] == "个人 SiliconFlow"
    assert task["options"]["model"] == "manual/model-id"

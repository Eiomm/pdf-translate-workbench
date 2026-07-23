"""Background lifecycle management for PDF translation tasks."""

from __future__ import annotations

import asyncio
import time
from pathlib import Path
from typing import Any

from .config import resolve_pdf2zh
from .history_store import HistoryStore
from .pdf2zh_runner import TranslationResult, run_pdf2zh


class Pdf2zhRunner:
    def __init__(self, executable: Path | None = None):
        self.executable = executable or resolve_pdf2zh()

    async def run(self, task: dict, api_key: str, on_progress=None) -> TranslationResult:
        if self.executable is None:
            raise RuntimeError("未找到可执行的 pdf2zh，请检查安装。")
        options = task["options"]
        return await run_pdf2zh(
            self.executable,
            Path(task["source_path"]),
            task["source_lang"],
            task["target_lang"],
            Path(task["output_dir"]),
            options["model"],
            api_key,
            options.get("pages"),
            options.get("prompt"),
            options["threads"],
            on_progress=on_progress,
        )


class TaskManager:
    def __init__(self, history: HistoryStore, settings: Any, runner: Any, clock=time.monotonic, profiles=None):
        self.history = history
        self.settings = settings
        self.runner = runner
        self.clock = clock
        self.profiles = profiles
        self._jobs: dict[str, asyncio.Task[None]] = {}

    @classmethod
    def with_test_dependencies(cls, data_dir: Path, outcomes: list[object]) -> "TaskManager":
        class TestSettings:
            @staticmethod
            def read_api_key() -> str:
                return "test-api-key"

        class TestRunner:
            def __init__(self, results: list[object]):
                self.results = iter(results)

            async def run(self, task: dict, api_key: str, on_progress=None) -> tuple[str, str]:
                outcome = next(self.results)
                if isinstance(outcome, Exception):
                    raise outcome
                return outcome  # type: ignore[return-value]

        return cls(HistoryStore(data_dir / "history.sqlite3"), TestSettings(), TestRunner(outcomes))

    def submit(
        self,
        source_path: str,
        source_lang: str,
        target_lang: str,
        pages: str,
        model: str,
        threads: int,
        output_dir: str | None = None,
        prompt: str | None = None,
    ) -> dict:
        profile = self.profiles.active() if self.profiles else None
        if self.profiles and profile is None:
            raise ValueError("请先创建并激活一个 API 配置。")
        if not self.profiles and not self.settings.read_api_key():
            raise ValueError("请先在设置中保存 SiliconFlow API Key。")
        source = Path(source_path)
        task = self.history.create_task(
            source.name,
            source_lang,
            target_lang,
            str(source),
            output_dir or str(source.parent),
            {"pages": pages, "model": model, "threads": threads, "prompt": prompt or ""},
            profile_id=profile["id"] if profile else None,
            profile_name=profile["name"] if profile else None,
        )
        self._schedule(task["id"])
        return task

    def get(self, task_id: str) -> dict | None:
        return self.history.get_task(task_id)

    def list(self) -> list[dict]:
        return self.history.list_tasks()

    def retry(self, task_id: str) -> dict:
        task = self.history.requeue_task(task_id)
        self._jobs.pop(task_id, None)
        self._schedule(task_id)
        return task

    def delete(self, task_id: str) -> bool:
        job = self._jobs.pop(task_id, None)
        if job and not job.done():
            job.cancel()
        return self.history.delete_task(task_id)

    async def wait_for(self, task_id: str) -> None:
        job = self._jobs.get(task_id)
        if job is None or job.done():
            job = asyncio.create_task(self._run(task_id))
            self._jobs[task_id] = job
        await job

    def _schedule(self, task_id: str) -> None:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        self._jobs[task_id] = loop.create_task(self._run(task_id))

    async def _run(self, task_id: str) -> None:
        started = self.clock()
        self.history.mark_running(task_id)
        try:
            task = self.history.get_task(task_id)
            if task is None:
                return
            api_key = (
                self.profiles.read_api_key(task["profile_id"])
                if self.profiles and task.get("profile_id")
                else self.settings.read_api_key()
            )
            result = await self.runner.run(task, api_key, self._set_progress(task_id))
            mono_path, dual_path = self._paths_from_result(result)
            self.history.complete_task(task_id, mono_path, dual_path, self.clock() - started)
        except asyncio.CancelledError:
            self.history.fail_task(task_id, "任务已取消", self.clock() - started)
            raise
        except Exception as exc:
            self.history.fail_task(task_id, self.safe_error(exc), self.clock() - started)

    @staticmethod
    def safe_error(error: Exception) -> str:
        lines = [line.strip() for line in str(error).splitlines() if line.strip()]
        return lines[-1] if lines else error.__class__.__name__

    def _set_progress(self, task_id: str):
        async def update(progress: int | None, message: str) -> None:
            self.history.update_progress(task_id, progress, message)

        return update

    @staticmethod
    def _paths_from_result(result: TranslationResult | tuple[str | None, str | None]) -> tuple[str | None, str | None]:
        if isinstance(result, TranslationResult):
            return (
                str(result.mono_path) if result.mono_path else None,
                str(result.dual_path) if result.dual_path else None,
            )
        return result

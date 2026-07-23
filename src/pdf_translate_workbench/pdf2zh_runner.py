"""Safe subprocess integration for the locally installed ``pdf2zh`` command."""

from __future__ import annotations

import asyncio
import codecs
import inspect
import os
import re
import signal
from collections import deque
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path


SUPPORTED_LANGUAGES = {"auto", "en", "zh", "zh-TW", "ja", "ko", "fr", "de", "es", "ru", "it", "pt"}
PAGE_RANGE = re.compile(r"^[0-9,\-\s]+$")
PAGE_PROGRESS = re.compile(r"(?:\bpage\b|\bprogress\b|第)\s*[:#]?\s*(\d+)\s*/\s*(\d+)", re.IGNORECASE)
TQDM_PROGRESS = re.compile(r"(\d{1,3})%\|.*?\|\s*(\d+)\s*/\s*(\d+)")


class Pdf2zhError(RuntimeError):
    """A safe-to-display failure returned by the translation command."""


@dataclass(frozen=True)
class TranslationResult:
    mono_path: Path | None
    dual_path: Path | None


def build_command(
    executable: Path,
    pdf: Path,
    source_lang: str,
    target_lang: str,
    output_dir: Path,
    model: str,
    pages: str | None,
    prompt: str | None,
    threads: int,
) -> list[str]:
    _validate_inputs(source_lang, target_lang, pages, threads)
    command = [
        str(executable),
        str(pdf),
        "--service",
        "silicon",
        "--lang-in",
        source_lang,
        "--lang-out",
        target_lang,
        "--output",
        str(output_dir),
        "--thread",
        str(threads),
    ]
    if pages and pages.strip():
        command.extend(["--pages", pages.strip()])
    return command


def build_environment(api_key: str, model: str) -> dict[str, str]:
    if not api_key or not api_key.strip():
        raise ValueError("SiliconFlow API key is required")
    environment = dict(os.environ)
    environment["SILICON_API_KEY"] = api_key.strip()
    if model.strip():
        environment["SILICON_MODEL"] = model.strip()
    return environment


async def run_pdf2zh(
    executable: Path,
    pdf: Path,
    source_lang: str,
    target_lang: str,
    output_dir: Path,
    model: str,
    api_key: str,
    pages: str | None,
    prompt: str | None,
    threads: int,
    on_output: Callable[[str], Awaitable[None] | None] | None = None,
    on_progress: Callable[[int, str], Awaitable[None] | None] | None = None,
) -> TranslationResult:
    output_dir.mkdir(parents=True, exist_ok=True)
    command = build_command(
        executable, pdf, source_lang, target_lang, output_dir, model, pages, None, threads
    )
    process = await asyncio.create_subprocess_exec(
        *command,
        env=build_environment(api_key, model),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        start_new_session=True,
    )
    try:
        output: deque[str] = deque(maxlen=20)
        last_progress: tuple[int, str] | None = None
        assert process.stdout is not None
        if on_progress:
            callback_result = on_progress(1, "正在解析 PDF")
            if inspect.isawaitable(callback_result):
                await callback_result
        async for record in _iter_output_records(process.stdout):
            text = redact_secret(record.rstrip(), api_key)
            if not text:
                continue
            output.append(text)
            if on_output:
                callback_result = on_output(text)
                if inspect.isawaitable(callback_result):
                    await callback_result
            progress_update = parse_progress(text)
            if progress_update and progress_update != last_progress and on_progress:
                last_progress = progress_update
                callback_result = on_progress(*progress_update)
                if inspect.isawaitable(callback_result):
                    await callback_result

        return_code = await process.wait()
        if return_code != 0:
            summary = "\n".join(output[-20:]).strip() or f"pdf2zh exited with status {return_code}"
            raise Pdf2zhError(redact_secret(summary, api_key))
        return _find_outputs(output_dir, pdf)
    finally:
        if process.returncode is None:
            _stop_process_group(process.pid, signal.SIGTERM)
            try:
                await asyncio.wait_for(process.wait(), timeout=5)
            except TimeoutError:
                _stop_process_group(process.pid, signal.SIGKILL)
                await process.wait()


async def _iter_output_records(stream: asyncio.StreamReader) -> AsyncIterator[str]:
    """Yield subprocess output split on both terminal refreshes and new lines."""
    decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    pending = ""
    while chunk := await stream.read(4096):
        pending += decoder.decode(chunk)
        records = re.split(r"[\r\n]+", pending)
        pending = records.pop()
        for record in records:
            yield record
    pending += decoder.decode(b"", final=True)
    if pending:
        yield pending


def redact_secret(message: str, api_key: str) -> str:
    return message.replace(api_key, "[redacted]") if api_key else message


def _stop_process_group(process_id: int, signal_code: signal.Signals) -> None:
    try:
        os.killpg(process_id, signal_code)
    except ProcessLookupError:
        pass


def parse_progress(line: str) -> tuple[int, str] | None:
    match = PAGE_PROGRESS.search(line)
    if match:
        current, total = map(int, match.groups())
        percent = max(1, min(99, round(current / total * 100)))
    else:
        tqdm_match = TQDM_PROGRESS.search(line)
        if not tqdm_match:
            return None
        reported_percent, current, total = map(int, tqdm_match.groups())
        percent = max(1, min(99, reported_percent))
    if total < 1 or current < 1 or current > total:
        return None
    return percent, f"正在翻译第 {current}/{total} 页"


def _validate_inputs(source_lang: str, target_lang: str, pages: str | None, threads: int) -> None:
    if source_lang not in SUPPORTED_LANGUAGES or target_lang not in SUPPORTED_LANGUAGES - {"auto"}:
        raise ValueError("unsupported language")
    if pages and pages.strip() and not PAGE_RANGE.fullmatch(pages):
        raise ValueError("invalid page range")
    if not 1 <= threads <= 16:
        raise ValueError("threads must be between 1 and 16")


def _find_outputs(output_dir: Path, pdf: Path) -> TranslationResult:
    files = [
        path
        for path in output_dir.rglob("*.pdf")
        if path != pdf and path.stem.startswith(pdf.stem)
    ]
    mono_path = next((path for path in files if "mono" in path.stem.lower()), None)
    dual_path = next((path for path in files if "dual" in path.stem.lower()), None)
    return TranslationResult(mono_path=mono_path, dual_path=dual_path)

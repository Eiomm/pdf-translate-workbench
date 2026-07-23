"""FastAPI composition root and local-only HTTP interface."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable

import keyring
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from .config import AppPaths
from .history_store import HistoryStore
from .model_catalog import ModelCatalog
from .profile_store import ProfileStore
from .settings_store import SettingsStore
from .task_manager import Pdf2zhRunner, TaskManager

PACKAGE_DIR = Path(__file__).parent


class SettingsInput(BaseModel):
    api_key: str


class ProfileInput(BaseModel):
    name: str
    api_key: str


class ProfileUpdateInput(BaseModel):
    name: str | None = None
    api_key: str | None = None


def create_app(
    data_dir: Path | None = None,
    keyring_backend: Any | None = None,
    runner: Any | None = None,
    open_folder: Callable[[Path], None] | None = None,
    model_catalog: Any | None = None,
) -> FastAPI:
    paths = AppPaths.from_environment()
    app_data_dir = data_dir or paths.data_dir
    output_dir = app_data_dir / "outputs" if data_dir else paths.output_dir
    uploads_dir = app_data_dir / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    settings = SettingsStore(keyring_backend or keyring)
    profiles = ProfileStore(app_data_dir / "profiles.sqlite3", settings)
    if profiles.active() is None and settings.read_api_key():
        profiles.create("默认 SiliconFlow", settings.read_api_key())
        settings.delete_api_key()
    manager = TaskManager(
        HistoryStore(app_data_dir / "history.sqlite3"), settings, runner or Pdf2zhRunner(), profiles=profiles
    )
    folder_opener = open_folder or (lambda path: subprocess.Popen(["open", str(path)]))
    models = model_catalog or ModelCatalog()

    app = FastAPI(title="PDF Translate Workbench")
    app.state.manager = manager
    app.state.settings = settings
    app.state.profiles = profiles
    app.mount("/static", StaticFiles(directory=PACKAGE_DIR / "static"), name="static")
    templates = Jinja2Templates(directory=PACKAGE_DIR / "templates")

    @app.get("/", response_class=HTMLResponse)
    async def home(request: Request):
        return templates.TemplateResponse(request, "index.html")

    @app.get("/api/health")
    async def health():
        return {"service": "pdf-translate-workbench", "status": "ok"}

    @app.get("/api/settings")
    async def read_settings():
        active = profiles.active()
        return {"has_api_key": bool(active), "model": "Qwen/Qwen2.5-7B-Instruct"}

    @app.put("/api/settings", status_code=204)
    async def save_settings(payload: SettingsInput):
        if not payload.api_key.strip():
            raise HTTPException(422, "API Key 不能为空")
        active = profiles.active()
        if active:
            profiles.update(active["id"], api_key=payload.api_key)
        else:
            profiles.create("默认 SiliconFlow", payload.api_key)
        return Response(status_code=204)

    @app.delete("/api/settings", status_code=204)
    async def delete_settings():
        active = profiles.active()
        if active:
            profiles.delete(active["id"])
        else:
            settings.delete_api_key()
        return Response(status_code=204)

    @app.get("/api/tasks")
    async def list_tasks():
        return manager.list()

    @app.get("/api/models")
    async def list_models():
        profile = profiles.active()
        if not profile:
            raise HTTPException(409, "请先在设置中保存 SiliconFlow API Key。")
        return {"models": _profile_models(models, profiles, profile)}

    @app.get("/api/profiles")
    async def list_profiles():
        active = profiles.active()
        return {"profiles": profiles.list(), "active_profile_id": active["id"] if active else None}

    @app.post("/api/profiles", status_code=201)
    async def create_profile(payload: ProfileInput):
        try:
            return profiles.create(payload.name, payload.api_key)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error

    @app.put("/api/profiles/{profile_id}")
    async def update_profile(profile_id: str, payload: ProfileUpdateInput):
        try:
            return profiles.update(profile_id, payload.name, payload.api_key)
        except KeyError as error:
            raise HTTPException(404, "找不到该配置") from error
        except ValueError as error:
            raise HTTPException(422, str(error)) from error

    @app.post("/api/profiles/{profile_id}/activate")
    async def activate_profile(profile_id: str):
        try:
            return profiles.activate(profile_id)
        except KeyError as error:
            raise HTTPException(404, "找不到该配置") from error

    @app.post("/api/profiles/{profile_id}/test")
    async def test_profile(profile_id: str):
        profile = profiles.get(profile_id)
        if profile is None:
            raise HTTPException(404, "找不到该配置")
        try:
            model_ids = _test_profile_models(models, profiles, profile)
        except RuntimeError as error:
            profiles.record_connection(profile_id, "failed")
            raise HTTPException(502, str(error)) from error
        updated = profiles.record_connection(profile_id, "connected", len(model_ids))
        return {"status": "connected", "profile": updated, "models": model_ids}

    @app.get("/api/profiles/{profile_id}/models")
    async def list_profile_models(profile_id: str):
        profile = profiles.get(profile_id)
        if profile is None:
            raise HTTPException(404, "找不到该配置")
        return {"models": _profile_models(models, profiles, profile)}

    @app.post("/api/profiles/{profile_id}/models/refresh")
    async def refresh_profile_models(profile_id: str):
        profile = profiles.get(profile_id)
        if profile is None:
            raise HTTPException(404, "找不到该配置")
        return {"models": _profile_models(models, profiles, profile, force=True)}

    @app.delete("/api/profiles/{profile_id}", status_code=204)
    async def delete_profile(profile_id: str):
        try:
            profiles.delete(profile_id)
        except KeyError as error:
            raise HTTPException(404, "找不到该配置") from error
        return Response(status_code=204)

    @app.post("/api/tasks", status_code=201)
    async def submit_upload(request: Request):
        form = await request.form()
        upload = form.get("file")
        if upload is None or not getattr(upload, "filename", None):
            raise HTTPException(422, "请选择 PDF 文件")
        filename = Path(upload.filename).name
        if Path(filename).suffix.lower() != ".pdf":
            raise HTTPException(422, "仅支持 PDF 文件")

        destination = uploads_dir / filename
        with destination.open("wb") as output:
            shutil.copyfileobj(upload.file, output)
        try:
            return manager.submit(
                str(destination),
                str(form.get("source_lang", "auto")),
                str(form.get("target_lang", "zh")),
                str(form.get("pages", "")),
                str(form.get("model", "Qwen/Qwen2.5-7B-Instruct")),
                int(form.get("threads", 4)),
                str(output_dir),
                str(form.get("prompt", "")),
            )
        except (TypeError, ValueError) as error:
            destination.unlink(missing_ok=True)
            raise HTTPException(422, str(error)) from error

    @app.post("/api/tasks/{task_id}/retry")
    async def retry_task(task_id: str):
        try:
            return manager.retry(task_id)
        except KeyError as error:
            raise HTTPException(404, "找不到该任务") from error
        except ValueError as error:
            raise HTTPException(409, str(error)) from error

    @app.post("/api/tasks/{task_id}/open", status_code=204)
    async def open_result_folder(task_id: str):
        task = manager.get(task_id)
        if task is None:
            raise HTTPException(404, "找不到该任务")
        folder_opener(Path(task["output_dir"]))
        return Response(status_code=204)

    @app.delete("/api/tasks/{task_id}", status_code=204)
    async def delete_task(task_id: str):
        if not manager.delete(task_id):
            raise HTTPException(404, "找不到该任务")
        return Response(status_code=204)

    return app


app = create_app()


def _profile_models(models, profiles, profile: dict, force: bool = False) -> list[str]:
    api_key = profiles.read_api_key(profile["id"])
    if not api_key:
        raise HTTPException(409, "该配置没有可用的 API Key。")
    if force and hasattr(models, "refresh"):
        return models.refresh(profile["id"], api_key)
    try:
        return models.list_models(profile["id"], api_key, force=force)
    except TypeError:
        return models.list_models(api_key)


def _test_profile_models(models, profiles, profile: dict) -> list[str]:
    api_key = profiles.read_api_key(profile["id"])
    if not api_key:
        raise RuntimeError("该配置没有可用的 API Key。")
    if hasattr(models, "check_connection"):
        return models.check_connection(profile["id"], api_key)
    return _profile_models(models, profiles, profile, force=True)

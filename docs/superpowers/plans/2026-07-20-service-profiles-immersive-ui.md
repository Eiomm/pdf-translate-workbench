# Service Profiles and Immersive UI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add secure named SiliconFlow API profiles, manual-or-catalog model selection, connection management, and an immersive-translation-inspired local UI.

**Architecture:** A `ProfileStore` keeps non-sensitive profile metadata in SQLite while `SettingsStore` keeps each profile secret in Keychain. `ModelCatalog` caches models per profile and powers connection testing. FastAPI exposes profile-scoped JSON endpoints; the browser uses them to render a dedicated configuration workspace and an editable model combobox.

**Tech Stack:** Python 3.13, FastAPI, SQLite, Keyring, httpx, Jinja2, vanilla JavaScript/CSS, pytest.

---

### Task 1: Add profile metadata and profile-scoped Keychain secrets

**Files:**
- Create: `src/pdf_translate_workbench/profile_store.py`
- Modify: `src/pdf_translate_workbench/settings_store.py`
- Create: `tests/test_profile_store.py`
- Modify: `tests/test_settings_store.py`

- [ ] **Step 1: Write failing profile lifecycle tests.**

```python
def test_first_profile_becomes_active_and_public_data_has_no_key(tmp_path):
    store = ProfileStore(tmp_path / "profiles.sqlite3")
    profile = store.create("个人 SiliconFlow", "sk-abcdef12")
    assert profile["is_active"] is True
    assert profile["key_hint"] == "sk-••••ef12"
    assert "api_key" not in profile
```

- [ ] **Step 2: Run focused tests and observe missing imports.**

Run: `uv run pytest tests/test_profile_store.py tests/test_settings_store.py -q`
Expected: FAIL because `ProfileStore` and profile-scoped Keychain methods do not exist.

- [ ] **Step 3: Implement `ProfileStore` and Keychain account derivation.**

```python
def key_account(profile_id: str) -> str:
    return f"siliconflow-api-key:{profile_id}"

def create(self, name: str, api_key: str) -> dict:
    profile_id = str(uuid.uuid4())
    self.settings.save_profile_api_key(profile_id, api_key)
    # write only id/name/key_hint/status/timestamps to SQLite
```

The schema stores `id`, `name`, `provider`, `api_base`, `is_active`, `key_hint`, `connection_status`, `last_checked_at`, `model_count`, `created_at`, and `updated_at`. Validate non-empty unique names; activate the first profile; delete Keychain data when deleting a profile.

- [ ] **Step 4: Re-run focused tests.**

Run: `uv run pytest tests/test_profile_store.py tests/test_settings_store.py -q`
Expected: PASS.

### Task 2: Make model catalog and connection checks profile-aware

**Files:**
- Modify: `src/pdf_translate_workbench/model_catalog.py`
- Modify: `tests/test_model_catalog.py`

- [ ] **Step 1: Write failing cache and refresh tests.**

```python
catalog.list_models("profile-a", "sk-a")
catalog.list_models("profile-b", "sk-b")
catalog.refresh("profile-a", "sk-a")
assert client.calls == 3
```

- [ ] **Step 2: Run the focused tests.**

Run: `uv run pytest tests/test_model_catalog.py -q`
Expected: FAIL because the catalog accepts only one global cache key.

- [ ] **Step 3: Implement per-profile cache and `check_connection`.**

```python
def check_connection(self, profile_id: str, api_key: str, force: bool = False) -> CatalogResult:
    models = self.fetch(profile_id, api_key, force=force)
    return CatalogResult(models=models, checked_at=utc_now(), from_cache=not force)
```

Only catch HTTP/serialization failures and return a safe error string; never include headers, API Key, or raw exception details in a result.

- [ ] **Step 4: Re-run focused tests.**

Run: `uv run pytest tests/test_model_catalog.py -q`
Expected: PASS.

### Task 3: Add profile and model APIs with legacy-key migration

**Files:**
- Modify: `src/pdf_translate_workbench/app.py`
- Modify: `tests/test_app.py`

- [ ] **Step 1: Write failing API tests for creation, activation, test, manual-safe serialization and refresh.**

```python
created = client.post("/api/profiles", json={"name": "个人", "api_key": "sk-private"}).json()
assert created["key_hint"] == "sk-••••vate"
assert client.post(f"/api/profiles/{created['id']}/test").json()["status"] == "connected"
assert client.post(f"/api/profiles/{created['id']}/models/refresh").json()["models"]
```

- [ ] **Step 2: Run focused API tests.**

Run: `uv run pytest tests/test_app.py -q`
Expected: FAIL because `/api/profiles` endpoints do not exist.

- [ ] **Step 3: Add Pydantic request models and profile endpoints.**

```python
@app.post("/api/profiles", status_code=201)
async def create_profile(payload: ProfileInput):
    return profiles.create(payload.name, payload.api_key)

@app.post("/api/profiles/{profile_id}/test")
async def test_profile(profile_id: str):
    return test_and_record(profile_id, force=True)
```

At app composition time, migrate an existing fixed-account Keychain value into `默认 SiliconFlow` only if no profile exists. Preserve `/api/settings` as a backwards-compatible read-only adapter during this release.

- [ ] **Step 4: Re-run focused API tests.**

Run: `uv run pytest tests/test_app.py -q`
Expected: PASS.

### Task 4: Associate submitted tasks with the active profile

**Files:**
- Modify: `src/pdf_translate_workbench/history_store.py`
- Modify: `src/pdf_translate_workbench/task_manager.py`
- Modify: `src/pdf_translate_workbench/pdf2zh_runner.py`
- Modify: `tests/test_history_store.py`
- Modify: `tests/test_task_manager.py`

- [ ] **Step 1: Write failing tests for profile and model task metadata.**

```python
task = manager.submit("paper.pdf", "en", "zh", "", "manual/model-id", 4)
assert task["profile_name"] == "个人 SiliconFlow"
assert task["options"]["model"] == "manual/model-id"
```

- [ ] **Step 2: Run focused tests.**

Run: `uv run pytest tests/test_history_store.py tests/test_task_manager.py -q`
Expected: FAIL because task records have no profile fields.

- [ ] **Step 3: Add migration-safe task columns and resolve active Keychain Key at run time.**

```python
profile = self.profiles.active()
api_key = self.profiles.read_api_key(profile["id"])
result = await self.runner.run(task, api_key, on_progress)
```

Reject submission when no active profile exists. Store profile ID/name and model ID as task metadata only; retain the existing environment-variable isolation in the runner.

- [ ] **Step 4: Re-run focused tests.**

Run: `uv run pytest tests/test_history_store.py tests/test_task_manager.py -q`
Expected: PASS.

### Task 5: Rebuild the UI as an immersive-style workspace

**Files:**
- Modify: `src/pdf_translate_workbench/templates/index.html`
- Modify: `src/pdf_translate_workbench/static/app.js`
- Modify: `src/pdf_translate_workbench/static/app.css`
- Modify: `tests/test_app.py`

- [ ] **Step 1: Extend the home-page contract test.**

```python
html = TestClient(app).get("/").text
assert "API 配置" in html
assert 'id="model-input"' in html
assert 'id="profile-workspace"' in html
```

- [ ] **Step 2: Run the focused UI contract test.**

Run: `uv run pytest tests/test_app.py -q`
Expected: FAIL because the old sidebar and select-only model input are still present.

- [ ] **Step 3: Implement semantic page structure and responsive visual language.**

```html
<input id="model-input" name="model" list="model-suggestions" autocomplete="off">
<datalist id="model-suggestions"></datalist>
<button type="button" id="refresh-models">刷新模型</button>
```

Use a dark service navigation rail, serif system title stack, restrained blue-violet accents, card hierarchy, background texture and accessible focus states. Implement translate, history, model/terms placeholder, and API configuration views without external font or image dependencies.

- [ ] **Step 4: Implement profile interaction and model combobox behavior.**

```javascript
modelInput.value = savedValue || activeProfile.last_model || "Qwen/Qwen2.5-7B-Instruct";
suggestions.replaceChildren(...models.map((id) => new Option(id)));
```

Saving, testing, activating, deleting and refreshing profiles must show an explicit busy/success/failure state. Never write an API Key back into the DOM after submission.

- [ ] **Step 5: Re-run focused tests.**

Run: `uv run pytest tests/test_app.py -q`
Expected: PASS.

### Task 6: Validate migration, the full suite, and local UI behavior

**Files:**
- Modify: `README.md`
- Test: all `tests/`

- [ ] **Step 1: Document named profiles and manual model input.**

```markdown
在“API 配置”中创建并测试 SiliconFlow 配置，再将其设为当前配置。模型字段既可直接输入，也可通过“刷新模型”加载候选项。
```

- [ ] **Step 2: Run formatting, full tests and bytecode compilation.**

Run: `git diff --check && uv run pytest -q && uv run python -m compileall -q src`
Expected: no whitespace errors, all tests passing, no compiler output.

- [ ] **Step 3: Smoke-test a loopback-only server.**

Run: `uv run python -m uvicorn pdf_translate_workbench.app:app --host 127.0.0.1 --port 8766`
Expected: page exposes the API configuration workspace, model input and refresh button; opening `/api/profiles` does not reveal Key material.

- [ ] **Step 4: Commit and push the completed feature.**

```bash
git add README.md src tests docs/superpowers/plans/2026-07-20-service-profiles-immersive-ui.md
git commit -m "feat: add service profiles and immersive workspace"
git push
```

## Plan self-review

- Spec coverage: profile security, CRUD, migration, connection test, per-profile model caching, manual input, visual workspace, task association, documentation and migration checks are each mapped to a task.
- Placeholder scan: no implementation step relies on unspecified data fields or routes.
- Type consistency: profile IDs are strings across stores, catalog, endpoints and task records; models are model ID strings in both the combobox and task options.

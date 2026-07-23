# Translation Styles and Settings Tabs Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Provide reusable translation-style presets with optional user instructions, and make the top-level Basic/Advanced tabs control the corresponding translation settings.

**Architecture:** Keep style presets in the browser because they are static UI defaults. Before a task is submitted, the browser combines the selected preset instruction with the user's additional instruction into the existing `prompt` form field, preserving the server and `pdf2zh` integration. Replace the non-interactive label pair and duplicate `<details>` disclosure with one accessible tab controller and two explicit panels.

**Tech Stack:** FastAPI templates, vanilla JavaScript, CSS, existing multipart task API.

---

### Task 1: Add translation-style composition to the submission flow

**Files:**
- Modify: `src/pdf_translate_workbench/templates/index.html`
- Modify: `src/pdf_translate_workbench/static/app.js`
- Test: temporary `/tmp/pdf_translate_style_and_tabs_check.py` (remove after verification per project test-cleanup preference)

- [x] **Step 1: Write a failing acceptance check**

```python
from pathlib import Path

root = Path("/Users/junao/Paper/pdf-translate-workbench")
html = (root / "src/pdf_translate_workbench/templates/index.html").read_text()
js = (root / "src/pdf_translate_workbench/static/app.js").read_text()

assert 'name="translation_style"' in html
assert 'name="prompt"' in html and "附加要求" in html
assert "const TRANSLATION_STYLES" in js
assert "function composeTranslationPrompt" in js
```

- [ ] **Step 2: Run it and confirm it fails because the preset UI and composition function do not exist**

Run: `.venv/bin/python /tmp/pdf_translate_style_and_tabs_check.py`

Expected: `AssertionError` for the absent `translation_style` field.

- [x] **Step 3: Add the preset selector, an explanatory preview, and an additional-requirements field**

```html
<label>翻译风格
  <select name="translation_style" id="translation-style"></select>
  <small id="style-description" class="status-line"></small>
</label>
<label>附加要求
  <textarea name="prompt" rows="3" placeholder="可选：例如保留英文缩写、使用台湾繁体术语"></textarea>
</label>
```

- [x] **Step 4: Compose the selected preset with user requirements immediately before creating the `FormData` request**

```javascript
function composeTranslationPrompt(styleId, customRequirements) {
  const preset = TRANSLATION_STYLES.find((item) => item.id === styleId);
  return [preset?.instruction, customRequirements.trim()].filter(Boolean).join("\n\n附加要求：\n");
}
```

- [ ] **Step 5: Run the acceptance check and confirm it passes**

Run: `.venv/bin/python /tmp/pdf_translate_style_and_tabs_check.py`

Expected: exit code `0`.

### Task 2: Replace the duplicate advanced-setting controls with functional tabs

**Files:**
- Modify: `src/pdf_translate_workbench/templates/index.html`
- Modify: `src/pdf_translate_workbench/static/app.js`
- Modify: `src/pdf_translate_workbench/static/app.css`
- Test: temporary `/tmp/pdf_translate_style_and_tabs_check.py`

- [x] **Step 1: Extend the acceptance check for accessible tab controls and panel identities**

```python
assert 'data-settings-tab="basic"' in html
assert 'data-settings-tab="advanced"' in html
assert 'id="basic-settings-panel"' in html
assert 'id="advanced-settings-panel"' in html
assert "activateSettingsTab" in js
```

- [ ] **Step 2: Run it and confirm it fails because the current tab labels are non-interactive**

Run: `python /tmp/pdf_translate_style_and_tabs_check.py`

Expected: `AssertionError` for the absent `data-settings-tab` attribute.

- [x] **Step 3: Replace static labels and `<details>` with buttons and panels**

```html
<div class="tabs" role="tablist" aria-label="翻译设置">
  <button class="settings-tab active" type="button" role="tab" data-settings-tab="basic" aria-selected="true">基础设置</button>
  <button class="settings-tab" type="button" role="tab" data-settings-tab="advanced" aria-selected="false">高级设置</button>
</div>
<div id="basic-settings-panel" class="settings-panel" role="tabpanel">…</div>
<div id="advanced-settings-panel" class="settings-panel hidden" role="tabpanel">…</div>
```

- [x] **Step 4: Add a small controller that toggles the active tab, ARIA state, and the two panels**

```javascript
function activateSettingsTab(name) {
  document.querySelectorAll("[data-settings-tab]").forEach((tab) => {
    const active = tab.dataset.settingsTab === name;
    tab.classList.toggle("active", active);
    tab.setAttribute("aria-selected", String(active));
  });
  $("#basic-settings-panel").classList.toggle("hidden", name !== "basic");
  $("#advanced-settings-panel").classList.toggle("hidden", name !== "advanced");
}
```

- [x] **Step 5: Style the tab buttons while removing any `<details>`-specific presentation**

```css
.settings-tab { border: 0; border-bottom: 2px solid transparent; padding: 0 0 8px; background: transparent; }
.settings-tab.active { color: #2e70e8; border-bottom-color: #2e70e8; }
```

- [ ] **Step 6: Run the acceptance check and a syntax compilation check**

Run: `.venv/bin/python /tmp/pdf_translate_style_and_tabs_check.py && .venv/bin/python -m compileall -q src`

Expected: exit code `0`.

### Task 3: Show the numeric translation progress

**Files:**
- Modify: `src/pdf_translate_workbench/static/app.js`
- Modify: `src/pdf_translate_workbench/static/app.css`
- Test: temporary `/tmp/pdf_translate_style_and_tabs_check.py`

- [x] **Step 1: Extend the acceptance check to require a visible percentage label in active-task markup**

```python
assert "progress-label" in js
assert "${progress}%" in js
```

- [x] **Step 2: Render the existing `task.progress` value as a clamped whole-number percentage alongside the progress bar**

```javascript
const progress = Math.max(0, Math.min(100, Math.round(Number(task.progress) || 0)));
const message = task.progress_message || "正在准备翻译";
```

- [x] **Step 3: Add compact styling that keeps the percentage aligned with the progress bar and its message**

- [ ] **Step 4: Run the temporary acceptance check and the Python compilation check**

Run: `.venv/bin/python /tmp/pdf_translate_style_and_tabs_check.py && .venv/bin/python -m compileall -q src`

Expected: exit code `0`.

### Task 4: Document and hand off

**Files:**
- Modify: `README.md`
- Modify: `CHANGELOG.md`
- Delete: `/tmp/pdf_translate_style_and_tabs_check.py`

- [x] **Step 1: Document the style presets and that custom requirements are appended to the selected preset**

- [x] **Step 2: Record the two user-visible changes in the development log**

- [ ] **Step 3: Run the local API/UI static checks, remove the temporary test file, and verify no project test files remain**

Run: `python -m compileall -q src && test ! -e /tmp/pdf_translate_style_and_tabs_check.py && ! rg --files | rg '(^|/)test[^/]*\\.(py|js|ts)$'`

Expected: exit code `0`.

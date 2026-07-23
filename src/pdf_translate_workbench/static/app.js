const $ = (selector) => document.querySelector(selector);

const TRANSLATION_STYLES = Object.freeze([
  {
    id: "academic-faithful",
    name: "学术忠实型（推荐）",
    description: "准确、严谨，适合论文、技术报告与正式引用。",
    instruction: "使用准确、严谨、自然的简体中文学术文风。忠实传达原文，不添加、删减或推断内容。专业术语应前后一致；首次出现的关键术语保留英文或缩写。保留公式、变量、单位、图表编号、引用标记和参考文献格式。可调整语序以符合中文表达习惯，但不得改变逻辑关系、限定条件或结论强度。",
  },
  {
    id: "academic-polished",
    name: "学术润色型",
    description: "保持原意，同时调整为自然、正式的中文学术表达。",
    instruction: "使用自然、正式的简体中文学术文风。在不改变事实、数据、限定条件、逻辑关系和结论强度的前提下，优化语序和衔接。专业术语前后一致，保留公式、变量、单位、图表编号、引用标记和参考文献格式。不得添加原文未提供的解释、结论或评价。",
  },
  {
    id: "technical-documentation",
    name: "技术文档型",
    description: "简洁直接，适合 API 文档、说明书和开发手册。",
    instruction: "使用清晰、简洁、可执行的简体中文技术文档风格。优先使用短句和明确动词，保留命令、代码、参数名、文件名、接口名、版本号及单位。术语保持一致，不增加解释或省略限制条件。",
  },
  {
    id: "natural-reading",
    name: "自然流畅型",
    description: "阅读体验优先，但不改变信息、语气或结论。",
    instruction: "使用自然、流畅的简体中文表达。允许为中文可读性调整句式和段落衔接，但必须完整保留事实、数据、条件、态度和结论。专有名词、公式、变量、单位、图表编号和引用标记不得遗漏或改写。",
  },
  {
    id: "strict-literal",
    name: "严格直译型",
    description: "尽量贴近原句结构，便于逐句核对。",
    instruction: "尽可能贴近原文的句子结构、信息顺序和措辞强度进行翻译。不得增译、意译扩写或省略。保留术语、公式、变量、单位、图表编号、引用标记和参考文献格式；仅在中文语法无法成立时做最小调整。",
  },
  {
    id: "custom-only",
    name: "仅使用自定义要求",
    description: "不附加内置风格指令，仅使用下方填写的要求。",
    instruction: "",
  },
]);

let activeProfile = null;
let selectedProfile = null;
let hasActiveTasks = false;

const feedback = (selector, text, kind = "") => {
  const node = $(selector);
  node.textContent = text;
  node.className = `feedback ${kind}`;
};
const escapeHtml = (value) => String(value ?? "").replace(/[&<>'"]/g, (character) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;",
})[character]);

function showView(name) {
  document.querySelectorAll(".view").forEach((view) => view.classList.toggle("hidden", view.id !== `${name}-view`));
  document.querySelectorAll(".nav").forEach((item) => item.classList.toggle("active", item.dataset.view === name));
  if (name === "history") loadTasks();
  if (name === "models") loadModels();
  if (name === "profiles") loadProfiles();
}

function activateSettingsTab(name) {
  document.querySelectorAll("[data-settings-tab]").forEach((tab) => {
    const active = tab.dataset.settingsTab === name;
    tab.classList.toggle("active", active);
    tab.setAttribute("aria-selected", String(active));
  });
  $("#basic-settings-panel").classList.toggle("hidden", name !== "basic");
  $("#advanced-settings-panel").classList.toggle("hidden", name !== "advanced");
}

function selectedTranslationStyle(styleId) {
  return TRANSLATION_STYLES.find((style) => style.id === styleId) || TRANSLATION_STYLES[0];
}

function composeTranslationPrompt(styleId, customRequirements) {
  const preset = selectedTranslationStyle(styleId);
  const custom = String(customRequirements || "").trim();
  return [preset.instruction, custom && `附加要求：\n${custom}`].filter(Boolean).join("\n\n");
}

function renderTranslationStyles() {
  const select = $("#translation-style");
  select.replaceChildren(...TRANSLATION_STYLES.map((style) => new Option(style.name, style.id)));
  updateStyleDescription();
}

function updateStyleDescription() {
  const style = selectedTranslationStyle($("#translation-style").value);
  $("#style-description").textContent = style.description;
}

document.querySelectorAll("[data-view]").forEach((button) => button.addEventListener("click", () => showView(button.dataset.view)));
document.querySelectorAll("[data-settings-tab]").forEach((tab) => tab.addEventListener("click", () => activateSettingsTab(tab.dataset.settingsTab)));
$("#translation-style").addEventListener("change", updateStyleDescription);

async function loadProfiles() {
  const data = await fetch("/api/profiles").then((response) => response.json());
  activeProfile = data.profiles.find((item) => item.id === data.active_profile_id) || null;
  $("#profile-count").textContent = `${data.profiles.length} 个`;
  $("#profile-list").innerHTML = data.profiles.length
    ? data.profiles.map((profile) => `<button class="profile-item ${profile.id === selectedProfile?.id ? "active" : ""}" data-profile="${profile.id}"><strong>${escapeHtml(profile.name)} ${profile.is_active ? '<span class="tag">当前</span>' : ""}</strong><small>${escapeHtml(profile.key_hint)} · ${escapeHtml(profile.connection_status)}</small></button>`).join("")
    : "<p class=\"empty-state\">还没有 API 配置。</p>";
  renderActiveProfile();
  if (!selectedProfile && activeProfile) selectProfile(activeProfile);
  return data;
}

function renderActiveProfile() {
  const summary = $("#active-profile");
  const service = $("#service-summary");
  const submit = $("#translate-form button[type=submit]");
  if (!activeProfile) {
    summary.innerHTML = "<strong>尚未配置服务</strong><small>前往 API 配置开始使用</small>";
    service.innerHTML = "请在“API 配置”中创建并激活一个 SiliconFlow 配置。";
    submit.disabled = true;
    return;
  }
  summary.innerHTML = `<strong>${escapeHtml(activeProfile.name)}</strong><small>${escapeHtml(activeProfile.key_hint)} · ${escapeHtml(activeProfile.connection_status)}</small>`;
  service.innerHTML = `<div class="service-row"><strong>${escapeHtml(activeProfile.name)}</strong><small><span class="tag">${escapeHtml(activeProfile.connection_status)}</span>　${activeProfile.last_checked_at ? "已完成连接测试" : "尚未测试"}</small></div><div class="service-row"><strong>模型目录</strong><small>${activeProfile.model_count ?? "—"} 个模型 · 可输入或刷新</small></div>`;
  submit.disabled = false;
}

function selectProfile(profile) {
  selectedProfile = profile;
  $("#profile-id").value = profile.id;
  $("#profile-name").value = profile.name;
  $("#profile-api-key").value = "";
  $("#profile-key-hint").textContent = `已保存：${profile.key_hint}（输入新 Key 可替换）`;
  $("#profile-connection").textContent = profile.connection_status;
  $("#profile-editor-title").textContent = `编辑：${profile.name}`;
  $("#delete-profile").disabled = false;
  $("#activate-profile").disabled = profile.is_active;
  loadProfiles();
}

function newProfile() {
  selectedProfile = null;
  $("#profile-form").reset();
  $("#profile-id").value = "";
  $("#profile-editor-title").textContent = "新建 API 配置";
  $("#profile-key-hint").textContent = "新建配置时需要填写 API Key。";
  $("#profile-connection").textContent = "未检查";
  $("#delete-profile").disabled = true;
  $("#activate-profile").disabled = true;
  feedback("#profile-feedback", "");
  loadProfiles();
}

$("#profile-list").addEventListener("click", (event) => {
  const id = event.target.closest("[data-profile]")?.dataset.profile;
  if (!id) return;
  loadProfiles().then((data) => selectProfile(data.profiles.find((profile) => profile.id === id)));
});
$("#new-profile").addEventListener("click", newProfile);
$("#profile-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const id = $("#profile-id").value;
  const key = $("#profile-api-key").value;
  const payload = { name: $("#profile-name").value };
  if (!id || key) payload.api_key = key;
  const response = await fetch(id ? `/api/profiles/${id}` : "/api/profiles", {
    method: id ? "PUT" : "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) return feedback("#profile-feedback", data.detail || "保存失败", "error");
  feedback("#profile-feedback", "配置已保存。", "success");
  selectedProfile = data;
  selectProfile(data);
});
$("#activate-profile").addEventListener("click", async () => {
  if (!selectedProfile) return;
  await fetch(`/api/profiles/${selectedProfile.id}/activate`, { method: "POST" });
  await loadProfiles();
  feedback("#profile-feedback", "已设为当前配置。", "success");
});
$("#delete-profile").addEventListener("click", async () => {
  if (!selectedProfile || !confirm(`删除“${selectedProfile.name}”及其钥匙串密钥？`)) return;
  await fetch(`/api/profiles/${selectedProfile.id}`, { method: "DELETE" });
  newProfile();
  feedback("#profile-feedback", "配置已删除。", "success");
});
$("#test-profile").addEventListener("click", async () => {
  if (!selectedProfile) return feedback("#profile-feedback", "请先保存配置。", "error");
  feedback("#profile-feedback", "正在测试连接…");
  const response = await fetch(`/api/profiles/${selectedProfile.id}/test`, { method: "POST" });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) return feedback("#profile-feedback", data.detail || "连接失败", "error");
  feedback("#profile-feedback", `连接成功，发现 ${data.models.length} 个模型。`, "success");
  await loadProfiles();
  loadModels();
});

async function loadModels(force = false) {
  if (!activeProfile) return;
  const url = `/api/profiles/${activeProfile.id}/models${force ? "/refresh" : ""}`;
  const response = await fetch(url, { method: force ? "POST" : "GET" });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    $("#model-state").textContent = data.detail || "无法获取模型目录。";
    return;
  }
  $("#model-suggestions").replaceChildren(...data.models.map((id) => new Option(id)));
  $("#model-chip-list").innerHTML = data.models.map((id) => `<span class="chip">${escapeHtml(id)}</span>`).join("");
  $("#model-state").textContent = `已加载 ${data.models.length} 个候选模型；也可手动输入。`;
  $("#models-page-status").textContent = `当前配置：${activeProfile.name} · ${data.models.length} 个模型`;
}

$("#refresh-models").addEventListener("click", () => loadModels(true));

function taskCard(task) {
  const actions = `${task.status === "failed" ? `<button class="secondary" data-retry="${task.id}">重试</button>` : ""}${task.status === "completed" ? `<button class="secondary" data-open="${task.id}">打开目录</button>` : ""}<button class="danger" data-delete="${task.id}">删除</button>`;
  const progress = Math.max(0, Math.min(100, Math.round(Number(task.progress) || 0)));
  const message = task.progress_message || "正在准备翻译";
  const progressMarkup = task.status === "queued" || task.status === "running"
    ? `<div class="progress-wrap"><div class="progress-head"><small>${escapeHtml(message)}</small><strong class="progress-label">${progress}%</strong></div><progress value="${progress}" max="100" aria-label="翻译进度：${progress}%"></progress></div>`
    : "";
  return `<article class="card task"><div><strong>${escapeHtml(task.filename)}</strong><small>${escapeHtml(task.source_lang)} → ${escapeHtml(task.target_lang)} · ${escapeHtml(task.profile_name || "默认配置")}</small>${task.error_summary ? `<small>${escapeHtml(task.error_summary)}</small>` : ""}</div>${progressMarkup}<div class="task-actions">${actions}</div></article>`;
}

async function loadTasks() {
  const tasks = await fetch("/api/tasks").then((response) => response.json());
  hasActiveTasks = tasks.some((task) => ["queued", "running"].includes(task.status));
  $("#task-list").innerHTML = tasks.length ? tasks.map(taskCard).join("") : "<p class=\"empty-state\">还没有翻译任务。</p>";
  const active = tasks.find((task) => ["queued", "running"].includes(task.status));
  $("#recent-task").innerHTML = active ? taskCard(active) : "暂无进行中的翻译任务。";
}

$("#task-list").addEventListener("click", async (event) => {
  const target = event.target;
  if (target.dataset.retry) await fetch(`/api/tasks/${target.dataset.retry}/retry`, { method: "POST" });
  if (target.dataset.open) await fetch(`/api/tasks/${target.dataset.open}`, { method: "POST" });
  if (target.dataset.delete) await fetch(`/api/tasks/${target.dataset.delete}`, { method: "DELETE" });
  loadTasks();
});
$("#file-input").addEventListener("change", (event) => {
  $("#file-name").textContent = event.target.files[0]?.name || "拖入 PDF，或点击选择文件";
});
$("#translate-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  feedback("#submit-message", "正在创建任务…");
  const formData = new FormData(event.target);
  formData.set("prompt", composeTranslationPrompt(formData.get("translation_style"), formData.get("prompt")));
  formData.delete("translation_style");
  const response = await fetch("/api/tasks", { method: "POST", body: formData });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) return feedback("#submit-message", data.detail || "创建任务失败", "error");
  feedback("#submit-message", "任务已创建。", "success");
  event.target.reset();
  updateStyleDescription();
  $("#file-name").textContent = "拖入 PDF，或点击选择文件";
  loadTasks();
});

renderTranslationStyles();
setInterval(() => { if (hasActiveTasks) loadTasks(); }, 2500);
loadProfiles().then(loadModels);
loadTasks();

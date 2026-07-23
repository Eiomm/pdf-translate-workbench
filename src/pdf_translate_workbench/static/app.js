const $ = (selector) => document.querySelector(selector);

let activeProfile = null;
let selectedProfile = null;
let hasActiveTasks = false;
const LAST_MODEL_KEY = "pdf-translate-workbench:last-model";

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

document.querySelectorAll("[data-view]").forEach((button) => button.addEventListener("click", () => showView(button.dataset.view)));
document.querySelectorAll("[data-settings-tab]").forEach((tab) => tab.addEventListener("click", () => activateSettingsTab(tab.dataset.settingsTab)));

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

const savedModel = localStorage.getItem(LAST_MODEL_KEY);
if (savedModel?.trim()) $("#model-input").value = savedModel;
$("#model-input").addEventListener("input", (event) => {
  const model = event.target.value.trim();
  if (model) localStorage.setItem(LAST_MODEL_KEY, model);
});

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
  const selectedModel = $("#model-input").value.trim();
  if (selectedModel) localStorage.setItem(LAST_MODEL_KEY, selectedModel);
  const formData = new FormData(event.target);
  const response = await fetch("/api/tasks", { method: "POST", body: formData });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) return feedback("#submit-message", data.detail || "创建任务失败", "error");
  feedback("#submit-message", "任务已创建。", "success");
  $("#file-input").value = "";
  $("#file-name").textContent = "拖入 PDF，或点击选择文件";
  loadTasks();
});

setInterval(() => { if (hasActiveTasks) loadTasks(); }, 2500);
loadProfiles().then(loadModels);
loadTasks();

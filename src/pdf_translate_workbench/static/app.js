const $ = (selector) => document.querySelector(selector);
const dialog = $("#settings-dialog");
const message = $("#submit-message");
let hasActiveTasks = false;

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>'"]/g, (character) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;" })[character]);
}

async function loadSettings() {
  const settings = await fetch("/api/settings").then((response) => response.json());
  $("#key-state").textContent = settings.has_api_key ? "已保存 API Key。" : "尚未保存 API Key。";
  if (settings.has_api_key) await loadModels();
  return settings;
}

async function loadModels() {
  const response = await fetch("/api/models");
  if (!response.ok) return;
  const { models } = await response.json();
  const select = $("#model-select");
  const selected = select.value;
  select.replaceChildren(...models.map((model) => new Option(model, model, false, model === selected)));
}

function taskCard(task) {
  const results = [task.mono_path, task.dual_path].filter(Boolean).map((path) => `<small>${escapeHtml(path)}</small>`).join("<br>");
  const action = task.status === "failed" ? `<button data-retry="${task.id}">重试</button>` : "";
  const open = task.status === "completed" ? `<button data-open="${task.id}">打开结果目录</button>` : "";
  const active = ["queued", "running"].includes(task.status);
  const progress = task.progress === null ? "<progress aria-label=\"翻译中\"></progress>" : `<progress value="${Number(task.progress || 0)}" max="100">${Number(task.progress || 0)}%</progress>`;
  const progressBlock = active ? `<div class="progress-wrap">${progress}<small>${escapeHtml(task.progress_message)}</small></div>` : "";
  return `<article class="task"><div><strong>${escapeHtml(task.filename)}</strong><br><small>${escapeHtml(task.source_lang)} → ${escapeHtml(task.target_lang)} · ${escapeHtml(task.status)}</small>${task.error_summary ? `<br><small>${escapeHtml(task.error_summary)}</small>` : ""}<br>${results}</div>${progressBlock}<div>${action}${open}<button data-delete="${task.id}">删除</button></div></article>`;
}

async function loadTasks() {
  const tasks = await fetch("/api/tasks").then((response) => response.json());
  hasActiveTasks = tasks.some((task) => ["queued", "running"].includes(task.status));
  $("#task-list").innerHTML = tasks.length ? tasks.map(taskCard).join("") : "<p>还没有翻译任务。</p>";
  return tasks;
}

$("#file-input").addEventListener("change", (event) => { $("#file-name").textContent = event.target.files[0]?.name || "拖入 PDF，或点击选择文件"; });
document.querySelectorAll(".nav").forEach((button) => button.addEventListener("click", () => { document.querySelectorAll(".nav").forEach((nav) => nav.classList.toggle("active", nav === button)); $("#translate-view").classList.toggle("hidden", button.dataset.view !== "translate"); $("#history-view").classList.toggle("hidden", button.dataset.view !== "history"); loadTasks(); }));
$("#show-settings").addEventListener("click", async () => { await loadSettings(); dialog.showModal(); });
$("#close-settings").addEventListener("click", () => dialog.close());
$("#settings-form").addEventListener("submit", async (event) => { event.preventDefault(); const response = await fetch("/api/settings", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ api_key: $("#api-key").value }) }); if (response.ok) { $("#api-key").value = ""; await loadSettings(); dialog.close(); } });
$("#remove-key").addEventListener("click", async () => { await fetch("/api/settings", { method: "DELETE" }); await loadSettings(); });
$("#translate-form").addEventListener("submit", async (event) => { event.preventDefault(); message.textContent = "正在创建任务…"; const response = await fetch("/api/tasks", { method: "POST", body: new FormData(event.target) }); message.textContent = response.ok ? "任务已创建。" : (await response.json()).detail; if (response.ok) { event.target.reset(); $("#file-name").textContent = "拖入 PDF，或点击选择文件"; loadTasks(); } });
$("#task-list").addEventListener("click", async (event) => { const retry = event.target.dataset.retry; const remove = event.target.dataset.delete; const open = event.target.dataset.open; if (retry) await fetch(`/api/tasks/${retry}/retry`, { method: "POST" }); if (open) await fetch(`/api/tasks/${open}/open`, { method: "POST" }); if (remove) await fetch(`/api/tasks/${remove}`, { method: "DELETE" }); loadTasks(); });
setInterval(() => { if (hasActiveTasks) loadTasks(); }, 2500);
loadSettings();
loadTasks();

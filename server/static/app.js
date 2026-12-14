// 工业软件 Agent 前端 —— 单页交互（vanilla JS，无构建）
"use strict";

const $ = (sel) => document.querySelector(sel);

let currentCategory = null;

function esc(s) {
  return String(s == null ? "" : s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

async function api(path) {
  const r = await fetch(path);
  return r.json();
}

async function apiPost(path, body) {
  const r = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return r.json();
}

// —— 初始化统计 ——
async function loadStats() {
  try {
    const st = await api("/api/stats");
    $("#footer-stats").textContent = `共 ${st.total} 个功能 · ${st.categories} 个分类`;
    $("#sw-name").textContent = "CMG STARS";
  } catch (e) {
    $("#footer-stats").textContent = "知识库未加载";
  }
}

// —— 分类侧栏 ——
async function loadCategories() {
  const list = $("#cat-list");
  list.innerHTML = "";
  try {
    const cats = await api("/api/categories");
    const all = document.createElement("li");
    all.innerHTML = `<span>全部</span><span class="cnt">—</span>`;
    all.onclick = () => { currentCategory = null; doSearch(); setActive(all); };
    if (currentCategory === null) all.classList.add("active");
    list.appendChild(all);
    for (const c of cats) {
      const li = document.createElement("li");
      li.innerHTML = `<span>${esc(c.category)}</span><span class="cnt">${c.count}</span>`;
      li.onclick = () => { currentCategory = c.category; doSearch(); setActive(li); };
      list.appendChild(li);
    }
  } catch (e) {}
}

function setActive(li) {
  document.querySelectorAll("#cat-list li").forEach((x) => x.classList.remove("active"));
  li.classList.add("active");
}

// —— 搜索 ——
async function doSearch() {
  const q = $("#search-input").value.trim();
  const results = $("#results");
  const header = $("#results-header");
  $("#detail").classList.add("hidden");

  if (!q) {
    results.innerHTML = `<div class="empty">输入关键字或自然语言描述开始搜索。</div>`;
    header.textContent = "";
    return;
  }
  let url = `/api/search?q=${encodeURIComponent(q)}&top=30`;
  if (currentCategory) url += `&category=${encodeURIComponent(currentCategory)}`;
  const hits = await api(url);
  header.textContent = `${hits.length} 条结果${currentCategory ? "（" + currentCategory + "）" : ""}`;
  renderResults(hits);
}

function renderResults(hits) {
  const results = $("#results");
  results.innerHTML = "";
  if (!hits.length) {
    results.innerHTML = `<div class="empty">没有匹配的功能。试试换个说法或减少分类过滤。</div>`;
    return;
  }
  for (const h of hits) {
    const card = document.createElement("div");
    card.className = "card";
    const zh = h.name_zh ? `<span class="zh">${esc(h.name_zh)}</span>` : "";
    const pit = h.pitfall_count ? `<div class="pit">⚠ ${h.pitfall_count} 条注意事项</div>` : "";
    const purp = h.purpose ? `<div class="purpose">${esc(h.purpose)}</div>` : "";
    card.innerHTML =
      `<span class="cat">${esc(h.category)}</span>` +
      `<span class="kw">${esc(h.keyword)}</span>` +
      `<span class="title">${esc(h.title)}</span>${zh}` +
      purp + pit;
    card.onclick = () => showDetail(h.action_id);
    results.appendChild(card);
  }
}

// —— 详情 ——
async function showDetail(actionId) {
  const card = await api(`/api/function/${encodeURIComponent(actionId)}`);
  const d = $("#detail");
  d.classList.remove("hidden");
  d.scrollIntoView({ behavior: "smooth", block: "start" });

  const zh = card.name_zh ? `（${esc(card.name_zh)}）` : "";
  let html = `<h2><span class="kw-big">${esc(card.keyword)}</span> ${esc(card.title)}${zh}</h2>`;
  html += `<div class="meta">${esc(card.category)} · ${esc(card.software)} · 来源：${esc(card.source.join(" + "))}</div>`;

  if (card.purpose) html += `<h3>用途</h3><p>${esc(card.purpose)}</p>`;
  if (card.description && card.description !== card.purpose)
    html += `<h3>说明</h3><p>${esc(card.description)}</p>`;

  if (card.parameters && card.parameters.length) {
    html += `<h3>参数</h3><table class="params"><tr><th>名</th><th>类型</th><th>单位</th><th>默认</th><th>范围/选项</th></tr>`;
    for (const p of card.parameters) {
      let range = "";
      if (p.min != null || p.max != null) range = `[${p.min ?? "−∞"}, ${p.max ?? "+∞"}]`;
      if (p.options && p.options.length) range = p.options.map((o) => `<span class="opt">${esc(o)}</span>`).join(" ");
      html += `<tr><td>${esc(p.name)}${p.required ? " *" : ""}</td><td>${esc(p.type)}</td><td>${esc(p.unit || "")}</td><td>${esc(p.default ?? "")}</td><td>${range}</td></tr>`;
    }
    html += `</table>`;
  }

  if (card.pitfalls && card.pitfalls.length) {
    html += `<h3>注意事项 / 坑位</h3>`;
    for (const p of card.pitfalls) {
      const sev = p.severity === "fatal" ? "fatal" : "";
      const evid = p.evidence ? `<div class="evid">证据：${esc(p.evidence)}</div>` : "";
      html += `<div class="pitfall ${sev}"><span class="sev">${esc(p.severity)}</span>${esc(p.text)}${evid}</div>`;
    }
  }

  if (card.binding && card.binding.script)
    html += `<h3>脚本绑定</h3><p><span class="opt">${esc(card.binding.script)}</span></p>`;

  d.innerHTML = html;
}

// —— 聊天 ——
function toggleChat(open) {
  $("#chat-panel").classList.toggle("hidden", !open);
}

function addMsg(role, html) {
  const log = $("#chat-log");
  const div = document.createElement("div");
  div.className = "msg " + role;
  div.innerHTML = html;
  log.appendChild(div);
  log.scrollTop = log.scrollHeight;
}

async function sendChat() {
  const q = $("#chat-input").value.trim();
  if (!q) return;
  $("#chat-input").value = "";
  addMsg("user", esc(q));
  const res = await apiPost("/api/query", { q, top: 5 });
  let html = esc(res.answer);
  if (res.matches && res.matches.length) {
    html += "\n\n相关功能：";
    for (const m of res.matches) {
      const label = m.name_zh || m.title || m.keyword;
      html += `\n· <a data-aid="${esc(m.action_id)}">${esc(m.keyword)} ${esc(label)}</a>`;
    }
  }
  addMsg("bot", html.replace(/\n/g, "<br>"));
  // 绑定点击
  $("#chat-log").querySelectorAll("a[data-aid]").forEach((a) => {
    a.onclick = () => showDetail(a.getAttribute("data-aid"));
  });
}

// —— 事件绑定 ——
$("#search-btn").onclick = doSearch;
$("#search-input").addEventListener("keydown", (e) => { if (e.key === "Enter") doSearch(); });
$("#ask-btn").onclick = () => toggleChat(true);
$("#chat-close").onclick = () => toggleChat(false);
$("#chat-send").onclick = sendChat;
$("#chat-input").addEventListener("keydown", (e) => { if (e.key === "Enter") sendChat(); });

loadStats();
loadCategories();

import { api } from "./api.js";
import {
  ICONS, icon, hydrateIcons, escapeHtml, cleanText, renderMarkdown, toast,
  openModal, closeModal, confirmDialog, fmtTime, fmtFullTime, debounce, TECH_META,
} from "./ui.js";
import { mountSubjects } from "./pets.js";
import { renderResult, renderRecordDetail, techIcon } from "./charts.js";

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

const state = {
  meta: null,
  settings: null,
  profiles: [],
  chats: [],
  route: "home",
  technique: "bazi",
  currentReading: null,
  pendingProfileId: null,
  recordFilter: "all",
  recordQuery: "",
  records: [],
  library: { books: [], book: "全部", query: "", results: null, loading: false },
  chat: { currentId: null, messages: [], technique: "bazi", profileId: null, sending: false },
  liuyao: { coins: [], sums: [], busy: false },
  lastInputs: { bazi: null, meihua: null, liuyao: null, xingming: null, hepan: null, daliuren: null, ziwei: null, qimen: null },
};

const ROUTE_META = {
  home: ["推演台", "观象知几，演数明理"],
  chat: ["对话问命", "与玄枢自然交谈，随时推演"],
  workspace: ["快速推演", "公式化排盘，几息之间得见纲要"],
  advanced: ["高级推演", "六壬观课，紫微安星，奇门排局，高阶术数推演"],
  profiles: ["命例档案", "保存命主信息，随时起盘问命"],
  records: ["推演记录", "回看每一次推演与解读"],
  library: ["典籍阁", "检索典籍原文与命例"],
  settings: ["接口设置", "接入自定义大模型服务"],
};

function navigate(route, params = {}) {
  const search = new URLSearchParams(params).toString();
  location.hash = `#${route}${search ? "?" + search : ""}`;
}

function parseHash() {
  const raw = location.hash.replace(/^#/, "") || "home";
  const [route, qs] = raw.split("?");
  return { route: route || "home", params: new URLSearchParams(qs || "") };
}

function closeSidebar() {
  $("#sidebar")?.classList.remove("open");
  $("#sidebar-mask")?.classList.remove("show");
}

function updateShell() {
  const route = state.route;
  const meta = ROUTE_META[route] || ROUTE_META.home;
  $("#page-title").textContent = meta[0];
  $("#page-subtitle").textContent = meta[1];
  $$("#nav .nav-item").forEach((b) => b.classList.toggle("active", b.dataset.route === route || (route === "workspace" && b.dataset.route === "workspace")));
  const today = state.meta?.today;
  if (today) {
    $("#today-value").textContent = `${today.month_gz}月 ${today.day_gz}日`;
  }
  const configured = !!state.settings?.configured;
  const pill = $("#api-pill");
  pill.classList.toggle("online", configured);
  $("#api-pill-text").textContent = configured ? "AI 已连接" : "本地推演";
}

function techLabel(t) {
  return (TECH_META[t] || {}).name || t;
}

function configured() {
  return !!state.settings?.configured;
}

function localNow() {
  const d = new Date();
  const p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
}

/* ================= Shell & boot ================= */

function bindShell() {
  $$("#nav .nav-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      navigate(btn.dataset.route);
      closeSidebar();
    });
  });
  $(".brand").addEventListener("click", () => navigate("home"));
  $("#quick-chat-btn").addEventListener("click", () => navigate("chat"));
  $("#api-pill").addEventListener("click", () => navigate("settings"));
  $("#mobile-menu").addEventListener("click", () => {
    $("#sidebar").classList.add("open");
    $("#sidebar-mask").classList.add("show");
  });
  $("#sidebar-mask").addEventListener("click", closeSidebar);
}

async function loadProfiles() {
  try {
    const res = await api.profiles.list();
    state.profiles = res.items || [];
  } catch (e) {
    state.profiles = [];
  }
}

async function loadSettings() {
  try {
    const res = await api.settings.get();
    state.settings = res.item;
  } catch (e) {
    state.settings = { configured: false };
  }
}

async function loadChats() {
  try {
    const res = await api.chats.list();
    state.chats = res.items || [];
  } catch (e) {
    state.chats = [];
  }
}

async function boot() {
  hydrateIcons();
  bindShell();
  try {
    state.meta = await api.meta();
  } catch (e) {
    toast(e.message, "err");
  }
  await Promise.all([loadProfiles(), loadSettings(), loadChats()]);
  updateShell();
  window.addEventListener("hashchange", onRoute);
  onRoute();
}

function onRoute() {
  const { route, params } = parseHash();
  state.route = ["home", "chat", "workspace", "advanced", "profiles", "records", "library", "settings"].includes(route) ? route : "home";
  if ((state.route === "workspace" || state.route === "advanced") && params.get("tech")) {
    const t = params.get("tech");
    if (TECH_META[t]) state.technique = t;
  }
  if (state.route === "workspace" && TECH_META[state.technique]?.advanced) {
    state.technique = Object.keys(TECH_META).find((id) => !TECH_META[id].advanced) || "bazi";
  }
  if (state.route === "advanced" && !TECH_META[state.technique]?.advanced) {
    state.technique = Object.keys(TECH_META).find((id) => TECH_META[id].advanced) || "daliuren";
  }
  if ((state.route === "workspace" || state.route === "advanced") && params.get("profile")) {
    state.pendingProfileId = Number(params.get("profile"));
    if (state.currentReading?.result?.pet) state.currentReading = null;
  }
  if (state.route === "chat" && params.get("profile")) {
    state.chat.profileId = Number(params.get("profile"));
    state.chat.currentId = null;
    state.chat.messages = [];
  }
  if (state.route !== "workspace" && state.route !== "advanced") {
    state.pendingProfileId = null;
    state.currentReading = null;
  } else if (state.currentReading && state.currentReading.technique !== state.technique) {
    state.currentReading = null;
  }
  updateShell();
  renderRoute();
  window.scrollTo({ top: 0, behavior: "smooth" });
  closeSidebar();
}

function renderRoute() {
  const view = $("#view");
  view.innerHTML = "";
  view.style.animation = "none";
  void view.offsetWidth;
  view.style.animation = "";
  if (state.route === "home") renderHome(view);
  else if (state.route === "workspace") renderWorkspace(view);
  else if (state.route === "advanced") renderAdvanced(view);
  else if (state.route === "chat") renderChat(view);
  else if (state.route === "profiles") renderProfiles(view);
  else if (state.route === "records") renderRecords(view);
  else if (state.route === "library") renderLibrary(view);
  else if (state.route === "settings") renderSettings(view);
}

/* ================= Home ================= */

function baguaSvg() {
  const trigrams = ["☰", "☱", "☲", "☳", "☴", "☵", "☶", "☷"];
  const items = trigrams.map((t, i) => {
    const angle = (i * 45 - 90) * Math.PI / 180;
    const x = 160 + Math.cos(angle) * 118;
    const y = 160 + Math.sin(angle) * 118;
    return `<text x="${x}" y="${y + 7}" text-anchor="middle" font-size="24" fill="#3a463e" opacity="0.78" transform="rotate(${i * 45} ${x} ${y})">${t}</text>`;
  }).join("");
  return `<svg class="bagua-svg" viewBox="0 0 320 320">
    <circle cx="160" cy="160" r="152" fill="none" stroke="rgba(180,67,47,0.28)" stroke-width="1"/>
    <circle cx="160" cy="160" r="138" fill="none" stroke="rgba(31,42,36,0.14)" stroke-width="1" stroke-dasharray="2 6"/>
    <circle cx="160" cy="160" r="84" fill="none" stroke="rgba(31,42,36,0.14)" stroke-width="1"/>
    ${items}
    ${Array.from({ length: 8 }).map((_, i) => {
      const a = (i * 45 - 90) * Math.PI / 180;
      const x1 = 160 + Math.cos(a) * 88, y1 = 160 + Math.sin(a) * 88;
      const x2 = 160 + Math.cos(a) * 100, y2 = 160 + Math.sin(a) * 100;
      return `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="rgba(180,67,47,0.35)" stroke-width="1"/>`;
    }).join("")}
  </svg>`;
}

function taijiSvg() {
  return `<svg viewBox="0 0 100 100">
    <circle cx="50" cy="50" r="46" fill="#1f2a24"/>
    <path d="M50 4 A46 46 0 0 1 50 96 A23 23 0 0 1 50 50 A23 23 0 0 0 50 4 Z" fill="#f7f1e3"/>
    <circle cx="50" cy="27" r="6.5" fill="#f7f1e3"/>
    <circle cx="50" cy="73" r="6.5" fill="#1f2a24"/>
    <circle cx="50" cy="27" r="2.4" fill="#1f2a24"/>
    <circle cx="50" cy="73" r="2.4" fill="#f7f1e3"/>
  </svg>`;
}

function renderHome(view) {
  const techniques = state.meta?.techniques || [];
  const stats = state.meta?.stats || {};
  const bookCount = (state.meta?.books || []).length || 8;
  view.innerHTML = `
    <section class="hero">
      <div class="hero-vertical">观天之道 执天之行</div>
      <div class="hero-left">
        <span class="hero-eyebrow">周易命理 智能推演</span>
        <h2>一纸命盘<br>观<span class="accent">天地气机</span></h2>
        <p class="hero-desc">融汇穷通宝鉴、滴天髓、三命通会、千里命稿、皇极经世书、六壬大全、紫微斗数全书、奇门遁甲统宗、遁甲演义与烟波钓叟歌，既可公式化快速排盘，也可与玄枢自然对话，于五行星曜九宫之间观照自身。</p>
        <div class="hero-actions">
          <button class="btn btn-primary btn-lg" id="hero-chat">${icon("chat")}开始对话问命</button>
          <button class="btn btn-ghost btn-lg" id="hero-workspace">${icon("bagua")}快速排盘</button>
        </div>
        <div class="hero-stats">
          <div class="hero-stat"><b>${bookCount}</b><span>典籍原文</span></div>
          <div class="hero-stat"><b>${techniques.length || 4}</b><span>推演法门</span></div>
          <div class="hero-stat"><b>${state.profiles.length}</b><span>命例档案</span></div>
          <div class="hero-stat"><b>${stats.readings || 0}</b><span>推演记录</span></div>
        </div>
      </div>
      <div class="hero-right">
        <div class="bagua-wrap">
          ${baguaSvg()}
          <div class="bagua-center">${taijiSvg()}</div>
        </div>
        <div class="hero-seal">玄枢<br>命理</div>
      </div>
    </section>

    <div class="section-head">
      <div>
        <h2>选择推演法门</h2>
        <p>各类传统术数，各有门径，随事而择</p>
      </div>
    </div>
    <div class="tech-grid">
      ${techniques.filter((t) => !TECH_META[t.id]?.advanced).map((t, i) => `
        <article class="tech-card" data-tech="${t.id}" style="animation-delay:${i * 0.06}s">
          <div class="tech-icon">${icon(techIcon(t.id))}</div>
          <h3>${escapeHtml(t.name)}</h3>
          <div class="tech-short">${escapeHtml(t.short)}</div>
          <p>${escapeHtml(t.desc)}</p>
          <div class="tech-go">进入推演 ${icon("arrow")}</div>
        </article>`).join("")}
    </div>
    ${techniques.some((t) => TECH_META[t.id]?.advanced) ? `
    <div class="section-head" style="margin-top:36px">
      <div>
        <h2>高级推演</h2>
        <p>六壬课体、紫微星盘与奇门九宫，观事之成败与命之格局</p>
      </div>
    </div>
    <div class="tech-grid tech-grid-advanced">
      ${techniques.filter((t) => TECH_META[t.id]?.advanced).map((t, i) => `
        <article class="tech-card tech-card-advanced" data-tech="${t.id}" style="animation-delay:${i * 0.06}s">
          <div class="tech-icon">${icon(techIcon(t.id))}</div>
          <h3>${escapeHtml(t.name)}</h3>
          <div class="tech-short">${escapeHtml(t.short)}</div>
          <p>${escapeHtml(t.desc)}</p>
          <div class="tech-go">进入推演 ${icon("arrow")}</div>
        </article>`).join("")}
    </div>` : ""}

    <div class="home-lower" style="margin-top:30px">
      <div>
        <div class="section-head" style="margin-top:0">
          <div>
            <h2>最近推演</h2>
            <p>温故而知新，回看近期命盘与卦象</p>
          </div>
          <button class="section-more" id="home-all-records">查看全部</button>
        </div>
        <div id="home-recent" class="recent-list">
          <div class="skeleton" style="height:66px"></div>
          <div class="skeleton" style="height:66px"></div>
        </div>
      </div>
      <div class="paper-card quick-panel">
        <h3>从命例开始</h3>
        <p>建立命主档案后，可一键排盘，也可带着命盘进入对话，让玄枢结合你的八字细谈。</p>
        <div class="profile-chips" id="home-profiles">
          ${state.profiles.length
            ? state.profiles.slice(0, 6).map((p) => `<button class="profile-chip" data-profile="${p.id}"><span class="mini-avatar">${escapeHtml(p.name.slice(0, 1))}</span>${escapeHtml(p.name)}</button>`).join("")
            : `<button class="btn btn-soft btn-sm" id="home-new-profile">${icon("plus")}建立第一份档案</button>`}
        </div>
        ${state.profiles.length ? `<div style="margin-top:14px"><button class="btn btn-ghost btn-sm" id="home-manage-profiles">管理全部档案</button></div>` : ""}
      </div>
    </div>
  `;
  hydrateIcons(view);
  $("#hero-chat").addEventListener("click", () => navigate("chat"));
  $("#hero-workspace").addEventListener("click", () => navigate("workspace", { tech: state.technique }));
  $("#home-all-records").addEventListener("click", () => navigate("records"));
  $("#home-manage-profiles")?.addEventListener("click", () => navigate("profiles"));
  $("#home-new-profile")?.addEventListener("click", () => { navigate("profiles"); setTimeout(() => openProfileModal(null), 80); });
  $$(".tech-card", view).forEach((card) => card.addEventListener("click", () => navigate(TECH_META[card.dataset.tech]?.advanced ? "advanced" : "workspace", { tech: card.dataset.tech })));
  $$("#home-profiles .profile-chip", view).forEach((chip) => chip.addEventListener("click", () => {
    state.pendingProfileId = Number(chip.dataset.profile);
    navigate("workspace", { tech: "bazi", profile: chip.dataset.profile });
  }));
  loadHomeRecent();
}

async function loadHomeRecent() {
  const box = $("#home-recent");
  if (!box) return;
  try {
    const res = await api.readings.list();
    const items = (res.items || []).slice(0, 5);
    if (!items.length) {
      box.innerHTML = `<div class="paper-card empty"><div class="empty-seal">卷</div><h3>尚无推演记录</h3><p>从上方选择一种法门，或先建立命例档案，开始第一次推演。</p></div>`;
      return;
    }
    box.innerHTML = items.map((it) => `
      <div class="recent-item" data-id="${it.id}">
        <div class="recent-icon">${icon(techIcon(it.technique))}</div>
        <div class="recent-main">
          <h4>${escapeHtml(cleanText(it.title))}</h4>
          <p>${escapeHtml(cleanText(it.summary || ""))}</p>
        </div>
        <span class="recent-time">${escapeHtml(fmtTime(it.created_at))}</span>
      </div>`).join("");
    hydrateIcons(box);
    $$(".recent-item", box).forEach((el) => el.addEventListener("click", () => openReadingModal(Number(el.dataset.id))));
  } catch (e) {
    box.innerHTML = `<div class="paper-card empty"><h3>记录载入失败</h3><p>${escapeHtml(e.message)}</p></div>`;
  }
}

/* ================= Workspace ================= */

function renderWorkspace(view) {
  const tech = state.technique;
  view.innerHTML = `
    <div class="tech-tabs">
      ${Object.entries(TECH_META).filter(([id, m]) => !m.advanced).map(([id, m]) => `
        <button class="tech-tab ${id === tech ? "active" : ""}" data-tech="${id}">${icon(m.icon)}${escapeHtml(m.name)}</button>`).join("")}
    </div>
    <div class="workspace-grid">
      <div class="paper-card form-card" id="form-card"></div>
      <div class="result-panel" id="result-panel"></div>
    </div>
  `;
  hydrateIcons(view);
  $$(".tech-tab", view).forEach((b) => b.addEventListener("click", () => {
    state.technique = b.dataset.tech;
    state.currentReading = null;
    navigate("workspace", { tech: b.dataset.tech });
  }));
  renderForm();
  renderWorkspaceResult();
}

function renderAdvanced(view) {
  const tech = state.technique;
  view.innerHTML = `
    <div class="tech-tabs">
      ${Object.entries(TECH_META).filter(([id, m]) => m.advanced).map(([id, m]) => `
        <button class="tech-tab ${id === tech ? "active" : ""}" data-tech="${id}">${icon(m.icon)}${escapeHtml(m.name)}</button>`).join("")}
    </div>
    <div class="workspace-grid">
      <div class="paper-card form-card" id="form-card"></div>
      <div class="result-panel" id="result-panel"></div>
    </div>
  `;
  hydrateIcons(view);
  $$(".tech-tab", view).forEach((b) => b.addEventListener("click", () => {
    state.technique = b.dataset.tech;
    state.currentReading = null;
    navigate("advanced", { tech: b.dataset.tech });
  }));
  renderForm();
  renderWorkspaceResult();
}

function renderWorkspaceResult() {
  const panel = $("#result-panel");
  if (!panel) return;
  if (state.currentReading) {
    panel.innerHTML = renderResult(state.currentReading.result, {
      readingId: state.currentReading.id,
      aiText: state.currentReading.ai_text,
      configured: configured(),
    });
    hydrateIcons(panel);
    attachAiHandler(panel, state.currentReading.id);
  } else {
    const tech = state.technique;
    const meta = TECH_META[tech];
    const emptySeal = $("#pet-form") ? $("#form-card [data-subject].active").textContent : { bazi: "命", meihua: "易", liuyao: "卦", xingming: "名", hepan: "合", daliuren: "壬", ziwei: "微", qimen: "局" }[tech] || "玄";
    const emptyDesc = $("#pet-form") ? "" : {
      bazi: "填写出生信息或从命例档案导入，排定四柱，观五行旺衰与调候喜用。",
      meihua: "写下所问之事，以数字或时间起卦，分明体用互变。",
      liuyao: "静心默念所问之事，投掷三枚铜钱六次，成卦后以纳甲六亲断之。",
      xingming: "输入姓名，依康熙笔画定五格，合三才五行与八十一数理。",
      hepan: "从命例档案任选两位命主，合参五行互补、日主十神、四柱合冲、日支宫位与运势节奏。",
      daliuren: "写下所问之事与起课时间，以月将加时布天地盘，立四课取三传，布十二天将定课体。",
      ziwei: "填写公历出生时间或从命例档案导入，定命身十二宫，安十四主星与四化，布大限流年。",
      qimen: "写下所问之事与起局时间，依节气三元定阴阳遁局，布九宫三奇六仪、九星八门八神，参格局与用神断事。",
    }[tech] || "";
    panel.innerHTML = `
      <div class="paper-card empty" style="padding:64px 24px">
        <div class="empty-seal">${emptySeal}</div>
        <h3>${escapeHtml(meta.name)}</h3>
        <p>${emptyDesc}</p>
      </div>`;
  }
}

function profileOptions(selectedId) {
  return `<option value="">不指定档案，手动填写</option>` + state.profiles.map((p) => `<option value="${p.id}" ${selectedId === p.id ? "selected" : ""}>${escapeHtml(p.name)}，${escapeHtml(p.gender)}，${escapeHtml(fmtFullTime(p.birth_datetime))}</option>`).join("");
}

function renderForm() {
  const box = $("#form-card");
  if (!box) return;
  const tech = state.technique;
  if (tech === "bazi") renderBaziForm(box);
  else if (tech === "meihua") renderMeihuaForm(box);
  else if (tech === "liuyao") renderLiuyaoForm(box);
  else if (tech === "hepan") renderHepanForm(box);
  else if (tech === "daliuren") renderDaliurenForm(box);
  else if (tech === "ziwei") renderZiweiForm(box);
  else if (tech === "qimen") renderQimenForm(box);
  else renderXingmingForm(box);
  if (tech === "bazi" || tech === "ziwei") {
    mountSubjects(box, tech, !!state.pendingProfileId, submitReading, () => {
      state.currentReading = null;
      state.pendingProfileId = null;
      renderWorkspaceResult();
    });
  }
}

function renderBaziForm(box) {
  const pre = state.pendingProfileId ? state.profiles.find((p) => p.id === state.pendingProfileId) : null;
  const last = state.lastInputs.bazi || {};
  const birth = pre ? pre.birth_datetime : (last.birth_datetime || "1990-01-01 12:00");
  const [datePart, timePart] = birth.split(" ");
  const name = pre ? pre.name : (last.name || "");
  const gender = pre ? pre.gender : (last.gender || "男");
  const city = pre ? (pre.city || "") : (last.city || "");
  box.innerHTML = `
    <h2>八字排盘</h2>
    <p class="form-desc">以公历出生时间排四柱，节气分界精确到分。出生地可留空。</p>
    <div class="field">
      <label>从命例档案导入</label>
      <select class="select" id="bazi-profile">${profileOptions(pre ? pre.id : null)}</select>
    </div>
    <div class="field">
      <label>姓名或称呼</label>
      <input class="input" id="bazi-name" placeholder="例如 王明轩" value="${escapeHtml(name)}" />
    </div>
    <div class="field">
      <label>性别</label>
      <div class="segmented" id="bazi-gender">
        <button type="button" data-val="男" class="${gender === "男" ? "active" : ""}">男</button>
        <button type="button" data-val="女" class="${gender === "女" ? "active" : ""}">女</button>
      </div>
    </div>
    <div class="row">
      <div class="field">
        <label>出生日期</label>
        <input class="input" type="date" id="bazi-date" min="1900-01-01" max="2100-12-31" value="${escapeHtml(datePart)}" />
      </div>
      <div class="field">
        <label>出生时刻</label>
        <input class="input" type="time" id="bazi-time" value="${escapeHtml(timePart)}" />
      </div>
    </div>
    <div class="field">
      <label>出生城市</label>
      <input class="input" id="bazi-city" placeholder="选填" value="${escapeHtml(city)}" />
    </div>
    <div class="form-actions">
      <button class="btn btn-primary" id="bazi-submit">${icon("bagua")}排定命盘</button>
    </div>
  `;
  hydrateIcons(box);
  let selectedProfile = pre ? pre.id : null;
  const genderBox = $("#bazi-gender", box);
  $$("button", genderBox).forEach((b) => b.addEventListener("click", () => {
    $$("button", genderBox).forEach((x) => x.classList.remove("active"));
    b.classList.add("active");
  }));
  $("#bazi-profile", box).addEventListener("change", (e) => {
    const id = Number(e.target.value);
    selectedProfile = id || null;
    const p = state.profiles.find((x) => x.id === id);
    if (p) {
      $("#bazi-name", box).value = p.name;
      $("#bazi-city", box).value = p.city || "";
      const [d, t] = p.birth_datetime.split(" ");
      $("#bazi-date", box).value = d;
      $("#bazi-time", box).value = t;
      $$("button", genderBox).forEach((x) => x.classList.toggle("active", x.dataset.val === p.gender));
    }
  });
  $("#bazi-submit", box).addEventListener("click", async () => {
    const dateVal = $("#bazi-date", box).value;
    const timeVal = $("#bazi-time", box).value || "12:00";
    if (!dateVal) { toast("请选择出生日期", "err"); return; }
    const payload = {
      name: $("#bazi-name", box).value.trim() || "命主",
      gender: $("button.active", genderBox)?.dataset.val || "男",
      birth_datetime: `${dateVal} ${timeVal}`,
      city: $("#bazi-city", box).value.trim(),
    };
    state.lastInputs.bazi = payload;
    await submitReading("bazi", payload, selectedProfile);
  });
}

function renderMeihuaForm(box) {
  const last = state.lastInputs.meihua || { question: "", method: "numbers", numbers: ["", "", ""], datetime: "" };
  box.innerHTML = `
    <h2>梅花易数</h2>
    <p class="form-desc">心中默念所问之事，以数字起卦或时间起卦，观本卦互卦变卦与体用生克。</p>
    <div class="field">
      <label>所问之事</label>
      <textarea class="textarea" id="mh-question" placeholder="例如 近期工作变动是否顺利">${escapeHtml(last.question || "")}</textarea>
    </div>
    <div class="field">
      <label>起卦方式</label>
      <div class="segmented" id="mh-method">
        <button type="button" data-val="numbers" class="${last.method !== "time" ? "active" : ""}">数字起卦</button>
        <button type="button" data-val="time" class="${last.method === "time" ? "active" : ""}">时间起卦</button>
      </div>
    </div>
    <div id="mh-numbers" style="display:${last.method === "time" ? "none" : "block"}">
      <div class="row-3">
        <div class="field"><label>第一数</label><input class="input" type="number" min="1" id="mh-n1" placeholder="上卦" value="${escapeHtml(last.numbers?.[0] || "")}" /></div>
        <div class="field"><label>第二数</label><input class="input" type="number" min="1" id="mh-n2" placeholder="下卦" value="${escapeHtml(last.numbers?.[1] || "")}" /></div>
        <div class="field"><label>第三数</label><input class="input" type="number" min="1" id="mh-n3" placeholder="动爻" value="${escapeHtml(last.numbers?.[2] || "")}" /></div>
      </div>
      <div class="hint" style="font-size:11.5px;color:var(--ink-3);line-height:1.7;margin:-6px 0 14px">第三数可留空，留空时以两数之和取动爻。</div>
    </div>
    <div id="mh-time" style="display:${last.method === "time" ? "block" : "none"}">
      <div class="field">
        <label>起卦时间</label>
        <input class="input" type="datetime-local" id="mh-datetime" value="${escapeHtml(last.datetime || "")}" />
        <span class="hint">留空则取当前时刻。</span>
      </div>
    </div>
    <div class="form-actions">
      <button class="btn btn-primary" id="mh-submit">${icon("hex")}起卦观象</button>
    </div>
  `;
  hydrateIcons(box);
  const methodBox = $("#mh-method", box);
  $$("button", methodBox).forEach((b) => b.addEventListener("click", () => {
    $$("button", methodBox).forEach((x) => x.classList.remove("active"));
    b.classList.add("active");
    $("#mh-numbers", box).style.display = b.dataset.val === "numbers" ? "block" : "none";
    $("#mh-time", box).style.display = b.dataset.val === "time" ? "block" : "none";
  }));
  $("#mh-submit", box).addEventListener("click", async () => {
    const method = $("button.active", methodBox)?.dataset.val || "numbers";
    const question = $("#mh-question", box).value.trim() || "未说明所问之事";
    const payload = { question, method };
    if (method === "numbers") {
      const n1 = $("#mh-n1", box).value, n2 = $("#mh-n2", box).value, n3 = $("#mh-n3", box).value;
      if (!n1 || !n2) { toast("请填写前两个正整数", "err"); return; }
      payload.numbers = [Number(n1), Number(n2), Number(n3 || 0)];
      state.lastInputs.meihua = { question, method, numbers: [n1, n2, n3], datetime: "" };
    } else {
      const dt = $("#mh-datetime", box).value;
      if (dt) payload.datetime = dt;
      state.lastInputs.meihua = { question, method, numbers: ["", "", ""], datetime: dt };
    }
    await submitReading("meihua", payload, null);
  });
}

function tossOne() {
  const coins = [0, 0, 0].map(() => (Math.random() < 0.5 ? 2 : 3));
  const sum = coins.reduce((a, b) => a + b, 0);
  return { coins, sum };
}

function tossKind(sum) {
  return { 6: "老阴 动", 7: "少阳", 8: "少阴", 9: "老阳 动" }[sum] || "";
}

function renderLiuyaoForm(box) {
  const last = state.lastInputs.liuyao || { question: "", gender: "" };
  const ly = state.liuyao;
  box.innerHTML = `
    <h2>六爻问卦</h2>
    <p class="form-desc">静心默念所问之事，依次投掷三枚铜钱六次，自初爻至上爻成卦。字面记二，背面记三。</p>
    <div class="field">
      <label>所问之事</label>
      <textarea class="textarea" id="ly-question" placeholder="例如 近期财运与投资机会如何">${escapeHtml(last.question || "")}</textarea>
    </div>
    <div class="field">
      <label>问事者性别</label>
      <select class="select" id="ly-gender">
        <option value="">不指定</option>
        <option value="男" ${last.gender === "男" ? "selected" : ""}>男</option>
        <option value="女" ${last.gender === "女" ? "selected" : ""}>女</option>
      </select>
      <span class="hint">问感情时用于取用神，其余问事可不填。</span>
    </div>
    <div class="coin-area">
      <div class="coin-row" id="ly-coins">
        <div class="coin">字</div><div class="coin">字</div><div class="coin">字</div>
      </div>
      <div style="text-align:center;font-size:12px;color:var(--ink-3);margin-bottom:10px" id="ly-progress">已摇 ${ly.coins.length} 爻，尚余 ${6 - ly.coins.length} 爻</div>
      <div class="toss-lines" id="ly-tosses">
        ${ly.coins.map((t, i) => `<div class="toss-item"><span>第${i + 1}爻</span><span class="t-coins">${t.coins.map((c) => (c === 2 ? "字" : "背")).join(" ")}</span><span class="t-kind">${tossKind(t.sum)}</span></div>`).join("")}
      </div>
    </div>
    <div class="form-actions">
      <button class="btn btn-ghost" id="ly-toss" ${ly.coins.length >= 6 ? "disabled" : ""}>${icon("coin")}${ly.coins.length >= 6 ? "六爻已成" : `摇第${ly.coins.length + 1}爻`}</button>
      <button class="btn btn-primary" id="ly-submit">${icon("hex")}${ly.coins.length === 6 ? "成卦断事" : "一键成卦"}</button>
    </div>
  `;
  hydrateIcons(box);
  const animateCoins = (coins) => {
    const row = $("#ly-coins", box);
    $$(".coin", row).forEach((c, i) => {
      c.classList.remove("flip");
      void c.offsetWidth;
      setTimeout(() => {
        c.textContent = coins[i] === 2 ? "字" : "背";
        c.classList.add("flip");
      }, i * 70);
    });
  };
  $("#ly-toss", box)?.addEventListener("click", () => {
    if (state.liuyao.coins.length >= 6) return;
    const t = tossOne();
    state.liuyao.coins.push(t);
    animateCoins(t.coins);
    state.lastInputs.liuyao = { question: $("#ly-question", box).value.trim(), gender: $("#ly-gender", box).value };
    setTimeout(() => renderLiuyaoForm(box), 380);
  });
  $("#ly-submit", box).addEventListener("click", async () => {
    const question = $("#ly-question", box).value.trim() || "未说明所问之事";
    const gender = $("#ly-gender", box).value;
    state.lastInputs.liuyao = { question, gender };
    while (state.liuyao.coins.length < 6) state.liuyao.coins.push(tossOne());
    const payload = { question, gender, coins: state.liuyao.coins.map((t) => t.coins) };
    await submitReading("liuyao", payload, null);
    state.liuyao = { coins: [], sums: [], busy: false };
    if (state.technique === "liuyao") renderForm();
  });
}

function renderHepanForm(box) {
  const last = state.lastInputs.hepan || {};
  const relations = ["情侣", "婚姻", "合作", "亲子", "朋友", "通用"];
  const profiles = state.profiles || [];
  const selectedA = Number(last.profile_a_id) || (profiles[0]?.id ?? "");
  const selectedB = Number(last.profile_b_id) || (profiles[1]?.id ?? "");
  const relation = last.relation_type || "情侣";
  const opts = (selected) => `<option value="">请选择命主档案</option>` + profiles.map((p) => `<option value="${p.id}" ${Number(selected) === p.id ? "selected" : ""}>${escapeHtml(p.name)}，${escapeHtml(p.gender)}，${escapeHtml(fmtFullTime(p.birth_datetime))}</option>`).join("");
  box.innerHTML = `
    <h2>合盘分析</h2>
    <p class="form-desc">从命例档案中任选两位命主，合参五行互补、日主十神、四柱合冲、日支宫位与运势节奏。</p>
    ${profiles.length < 2 ? `<div class="hp-tip">命例档案不足两位，请先到命例档案中建立至少两份档案，再回来合盘。</div>` : ""}
    <div class="field">
      <label>甲主档案</label>
      <select class="select" id="hp-a">${opts(selectedA)}</select>
    </div>
    <div class="field">
      <label>乙主档案</label>
      <select class="select" id="hp-b">${opts(selectedB)}</select>
    </div>
    <div class="field">
      <label>合盘类型</label>
      <select class="select" id="hp-relation">
        ${relations.map((r) => `<option value="${r}" ${r === relation ? "selected" : ""}>${r}</option>`).join("")}
      </select>
      <span class="hint">不同类型会调整评分权重，例如合作更看五行与运势同步，婚姻更看日支宫位与配偶星。</span>
    </div>
    <div class="form-actions">
      <button class="btn btn-primary" id="hp-submit" ${profiles.length < 2 ? "disabled" : ""}>${icon("link")}合盘分析</button>
    </div>
  `;
  hydrateIcons(box);
  $("#hp-submit", box).addEventListener("click", async () => {
    const aId = Number($("#hp-a", box).value);
    const bId = Number($("#hp-b", box).value);
    const rel = $("#hp-relation", box).value;
    if (!aId || !bId) { toast("请选择两位命主档案", "err"); return; }
    if (aId === bId) { toast("请选择两位不同命主进行合盘", "err"); return; }
    state.lastInputs.hepan = { profile_a_id: aId, profile_b_id: bId, relation_type: rel };
    await submitReading("hepan", { profile_a_id: aId, profile_b_id: bId, relation_type: rel }, null);
  });
}

function renderXingmingForm(box) {
  const last = state.lastInputs.xingming || { name: "", strokes_override: "" };
  box.innerHTML = `
    <h2>姓名五格</h2>
    <p class="form-desc">依康熙字典笔画计算天格人格地格外格总格，合三才五行与八十一数理。</p>
    <div class="field">
      <label>姓名</label>
      <input class="input" id="xm-name" placeholder="例如 王明轩" value="${escapeHtml(last.name || "")}" />
      <span class="hint">复姓如欧阳、司马、诸葛可自动识别，请输入两字以上汉字姓名。</span>
    </div>
    <details class="advanced">
      <summary>笔画校正，遇生僻字时使用</summary>
      <div class="field" style="margin-top:8px">
        <label>按 字=笔画 填写，多字以空格分隔</label>
        <input class="input" id="xm-override" placeholder="例如 堃=11" value="${escapeHtml(last.strokes_override || "")}" />
      </div>
    </details>
    <div class="form-actions" style="margin-top:18px">
      <button class="btn btn-primary" id="xm-submit">${icon("name")}推演姓名</button>
    </div>
  `;
  hydrateIcons(box);
  $("#xm-submit", box).addEventListener("click", async () => {
    const name = $("#xm-name", box).value.trim();
    const override = $("#xm-override", box).value.trim();
    if (name.length < 2) { toast("请输入至少两个汉字的姓名", "err"); return; }
    state.lastInputs.xingming = { name, strokes_override: override };
    await submitReading("xingming", { name, strokes_override: override }, null);
  });
}

function nowLocalValue() {
  const d = new Date();
  const p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
}

function renderDaliurenForm(box) {
  const pre = state.pendingProfileId ? state.profiles.find((p) => p.id === state.pendingProfileId) : null;
  const last = state.lastInputs.daliuren || {};
  const branches = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"];
  const generals = [["子", "神后"], ["丑", "大吉"], ["寅", "功曹"], ["卯", "太冲"], ["辰", "天罡"], ["巳", "太乙"], ["午", "胜光"], ["未", "小吉"], ["申", "传送"], ["酉", "从魁"], ["戌", "河魁"], ["亥", "登明"]];
  const topics = ["求财", "事业官禄", "婚姻感情", "考试文书", "疾病健康", "词讼官非", "出行迁移", "行人走失", "失物寻找", "家宅田产", "天时", "谒贵求职", "胎产"];
  const gender = pre ? pre.gender : (last.gender || "男");
  const birthYear = pre ? String(pre.birth_datetime || "").slice(0, 4) : (last.birth_year || "");
  let selectedProfile = pre ? pre.id : null;
  let birthDatetime = pre ? (pre.birth_datetime || "") : (last.birth_datetime || "");
  box.innerHTML = `
    <h2>大六壬问卦</h2>
    <p class="form-desc">以问事时间定四柱，占时定时辰，月将加时布天地盘，立四课取三传，依九宗门定课体，并参本命行年、类神用神与外应断事。</p>
    <div class="field">
      <label>从命例档案导入（用于本命行年）</label>
      <select class="select" id="lr-profile">${profileOptions(pre ? pre.id : null)}</select>
    </div>
    <div class="field">
      <label>所问之事</label>
      <textarea class="textarea" id="lr-question" placeholder="例如 此次合作能否达成">${escapeHtml(last.question || "")}</textarea>
    </div>
    <div class="field">
      <label>占事类别（用于取类神用神）</label>
      <select class="select" id="lr-topic">
        <option value="">自动识别</option>
        ${topics.map((t) => `<option value="${t}" ${last.topic === t ? "selected" : ""}>${t}</option>`).join("")}
      </select>
    </div>
    <div class="field">
      <label>问事时间</label>
      <div class="datetime-row">
        <input class="input" type="datetime-local" id="lr-datetime" value="${escapeHtml(last.datetime || nowLocalValue())}" />
        <button type="button" class="btn btn-ghost btn-sm" id="lr-now" title="取当前时刻">${icon("refresh")}此刻</button>
      </div>
      <span class="hint">以所填时刻排年月日时四柱并定月将，时辰以整点分界。</span>
    </div>
    <div class="row">
      <div class="field">
        <label>占时（时辰地支）</label>
        <select class="select" id="lr-hour">
          <option value="">自动按问事时间</option>
          ${branches.map((b) => `<option value="${b}" ${last.hour_branch === b ? "selected" : ""}>${b}时</option>`).join("")}
        </select>
      </div>
      <div class="field">
        <label>月将（由节气定）</label>
        <select class="select" id="lr-month-general">
          <option value="">自动按节气</option>
          ${generals.map(([b, n]) => `<option value="${b}" ${last.month_general === b ? "selected" : ""}>${b} ${n}</option>`).join("")}
        </select>
      </div>
    </div>
    <div class="field">
      <label>昼夜（定贵人顺逆）</label>
      <select class="select" id="lr-daynight">
        <option value="">自动按占时</option>
        <option value="昼" ${last.daynight === "昼" ? "selected" : ""}>昼占</option>
        <option value="夜" ${last.daynight === "夜" ? "selected" : ""}>夜占</option>
      </select>
      <span class="hint">卯至申为昼，酉至寅为夜；可据实际天时手动指定。</span>
    </div>
    <div class="field">
      <label>本命信息（选填，用于本命与行年参看）</label>
      <div class="row">
        <div class="field">
          <label>出生年份或年干支</label>
          <input class="input" id="lr-birth-year" placeholder="如 1990 或 庚午" value="${escapeHtml(birthYear)}" />
        </div>
        <div class="field">
          <label>性别</label>
          <div class="segmented" id="lr-gender">
            <button type="button" data-val="男" class="${gender === "男" ? "active" : ""}">男</button>
            <button type="button" data-val="女" class="${gender === "女" ? "active" : ""}">女</button>
          </div>
        </div>
      </div>
      <div class="row">
        <div class="field">
          <label>本命（选填，如 午 或 庚午）</label>
          <input class="input" id="lr-benming" placeholder="仅知本命时填写" value="${escapeHtml(last.benming || "")}" />
        </div>
        <div class="field">
          <label>行年（选填，如 寅 或 甲寅）</label>
          <input class="input" id="lr-xingnian" placeholder="仅知行年时填写" value="${escapeHtml(last.xingnian || "")}" />
        </div>
      </div>
      <span class="hint">有出生年份与性别可自动推本命与行年；无法推算时可直接填写本命或行年。男行年一岁起丙寅顺行，女行年一岁起壬申逆行。</span>
    </div>
    <div class="field">
      <label>外应（可选，辅助）</label>
      <textarea class="textarea" id="lr-waijing" placeholder="如 起课时见喜鹊飞过，或闻钟声">${escapeHtml(last.waijing || "")}</textarea>
      <span class="hint">外应只作旁证，正断仍以四课三传为本。</span>
    </div>
    <div class="form-actions">
      <button class="btn btn-primary" id="lr-submit">${icon("compass")}起课推演</button>
    </div>
  `;
  hydrateIcons(box);
  const genderBox = $("#lr-gender", box);
  $$("button", genderBox).forEach((b) => b.addEventListener("click", () => {
    $$("button", genderBox).forEach((x) => x.classList.remove("active"));
    b.classList.add("active");
  }));
  $("#lr-profile", box).addEventListener("change", (e) => {
    const id = Number(e.target.value);
    selectedProfile = id || null;
    const p = state.profiles.find((x) => x.id === id);
    if (p) {
      $("#lr-birth-year", box).value = String(p.birth_datetime || "").slice(0, 4);
      $("#lr-benming", box).value = "";
      $("#lr-xingnian", box).value = "";
      birthDatetime = p.birth_datetime || "";
      $$("button", genderBox).forEach((x) => x.classList.toggle("active", x.dataset.val === p.gender));
    } else {
      birthDatetime = "";
    }
  });
  $("#lr-birth-year", box).addEventListener("input", () => { birthDatetime = ""; });
  $("#lr-now", box).addEventListener("click", () => { $("#lr-datetime", box).value = nowLocalValue(); });
  $("#lr-submit", box).addEventListener("click", async () => {
    const question = $("#lr-question", box).value.trim() || "未说明所问之事";
    const datetime = $("#lr-datetime", box).value;
    if (!datetime) { toast("请填写问事时间", "err"); return; }
    const payload = {
      question,
      datetime,
      topic: $("#lr-topic", box).value,
      hour_branch: $("#lr-hour", box).value,
      month_general: $("#lr-month-general", box).value,
      daynight: $("#lr-daynight", box).value,
      birth_year: $("#lr-birth-year", box).value.trim(),
      benming: $("#lr-benming", box).value.trim(),
      xingnian: $("#lr-xingnian", box).value.trim(),
      gender: $("button.active", genderBox)?.dataset.val || "男",
      waijing: $("#lr-waijing", box).value.trim(),
    };
    if (birthDatetime) payload.birth_datetime = birthDatetime;
    state.lastInputs.daliuren = payload;
    await submitReading("daliuren", payload, selectedProfile);
  });
}

function renderZiweiForm(box) {
  const pre = state.pendingProfileId ? state.profiles.find((p) => p.id === state.pendingProfileId) : null;
  const last = state.lastInputs.ziwei || {};
  const birth = pre ? pre.birth_datetime : (last.birth_datetime || "1990-01-01 12:00");
  const [datePart, timePart] = birth.split(" ");
  const name = pre ? pre.name : (last.name || "");
  const gender = pre ? pre.gender : (last.gender || "男");
  box.innerHTML = `
    <h2>紫微斗数排盘</h2>
    <p class="form-desc">以公历出生时间换算农历，定命身十二宫，安十四主星与四化，布大限流年。时辰以北京时间计。</p>
    <div class="field">
      <label>从命例档案导入</label>
      <select class="select" id="zw-profile">${profileOptions(pre ? pre.id : null)}</select>
    </div>
    <div class="field">
      <label>姓名或称呼</label>
      <input class="input" id="zw-name" placeholder="例如 王明轩" value="${escapeHtml(name)}" />
    </div>
    <div class="field">
      <label>性别</label>
      <div class="segmented" id="zw-gender">
        <button type="button" data-val="男" class="${gender === "男" ? "active" : ""}">男</button>
        <button type="button" data-val="女" class="${gender === "女" ? "active" : ""}">女</button>
      </div>
    </div>
    <div class="row">
      <div class="field">
        <label>出生日期</label>
        <input class="input" type="date" id="zw-date" min="1900-01-01" max="2100-12-31" value="${escapeHtml(datePart)}" />
      </div>
      <div class="field">
        <label>出生时刻</label>
        <input class="input" type="time" id="zw-time" value="${escapeHtml(timePart)}" />
      </div>
    </div>
    <span class="hint">二十三时后按次日子时论；闰月十五日及以前归本月，十六日起归下月。</span>
    <div class="form-actions">
      <button class="btn btn-primary" id="zw-submit">${icon("star")}安星排盘</button>
    </div>
  `;
  hydrateIcons(box);
  let selectedProfile = pre ? pre.id : null;
  const genderBox = $("#zw-gender", box);
  $$("button", genderBox).forEach((b) => b.addEventListener("click", () => {
    $$("button", genderBox).forEach((x) => x.classList.remove("active"));
    b.classList.add("active");
  }));
  $("#zw-profile", box).addEventListener("change", (e) => {
    const id = Number(e.target.value);
    selectedProfile = id || null;
    const p = state.profiles.find((x) => x.id === id);
    if (p) {
      $("#zw-name", box).value = p.name;
      const [d, t] = p.birth_datetime.split(" ");
      $("#zw-date", box).value = d;
      $("#zw-time", box).value = t;
      $$("button", genderBox).forEach((x) => x.classList.toggle("active", x.dataset.val === p.gender));
    }
  });
  $("#zw-submit", box).addEventListener("click", async () => {
    const dateVal = $("#zw-date", box).value;
    const timeVal = $("#zw-time", box).value || "12:00";
    if (!dateVal) { toast("请选择出生日期", "err"); return; }
    const payload = {
      name: $("#zw-name", box).value.trim() || "命主",
      gender: $("button.active", genderBox)?.dataset.val || "男",
      birth_datetime: `${dateVal} ${timeVal}`,
    };
    state.lastInputs.ziwei = payload;
    await submitReading("ziwei", payload, selectedProfile);
  });
}

function renderQimenForm(box) {
  const pre = state.pendingProfileId ? state.profiles.find((p) => p.id === state.pendingProfileId) : null;
  const last = state.lastInputs.qimen || {};
  const method = last.method || "zhirun";
  const branches = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"];
  const topics = ["求财", "合作合伙", "事业官禄", "谒贵求人", "胎产子女", "婚姻感情", "考试文书", "出行迁移", "疾病健康", "词讼官非", "失物寻人", "家宅田产", "天时"];
  const dirs = ["东", "东南", "南", "西南", "西", "西北", "北", "东北"];
  const birthYear = pre ? String(pre.birth_datetime || "").slice(0, 4) : (last.birth_year || "");
  let selectedProfile = pre ? pre.id : null;
  let birthDatetime = pre ? (pre.birth_datetime || "") : (last.birth_datetime || "");
  box.innerHTML = `
    <h2>奇门遁甲起局</h2>
    <p class="form-desc">时家转盘奇门，以问事时间与占时排四柱，依节气三元定阴阳遁局，布三奇六仪、九星八门八神，参本命年干、方位与用神断事。</p>
    <div class="field">
      <label>从命例档案导入（用于本命年干）</label>
      <select class="select" id="qm-profile">${profileOptions(pre ? pre.id : null)}</select>
    </div>
    <div class="field">
      <label>所问之事</label>
      <textarea class="textarea" id="qm-question" placeholder="例如 此次合作能否达成">${escapeHtml(last.question || "")}</textarea>
    </div>
    <div class="field">
      <label>占事类别（用于取用神）</label>
      <select class="select" id="qm-topic">
        <option value="">自动识别</option>
        ${topics.map((t) => `<option value="${t}" ${last.topic === t ? "selected" : ""}>${t}</option>`).join("")}
      </select>
    </div>
    <div class="field">
      <label>问事时间</label>
      <div class="datetime-row">
        <input class="input" type="datetime-local" id="qm-datetime" value="${escapeHtml(last.datetime || nowLocalValue())}" />
        <button type="button" class="btn btn-ghost btn-sm" id="qm-now" title="取当前时刻">${icon("refresh")}此刻</button>
      </div>
      <span class="hint">以北京时间起局，二十三时后按次日子时论。置闰法依超神接气置闰，拆补法依实际交节换局。</span>
    </div>
    <div class="row">
      <div class="field">
        <label>占时（时辰地支）</label>
        <select class="select" id="qm-hour">
          <option value="">自动按问事时间</option>
          ${branches.map((b) => `<option value="${b}" ${last.hour_branch === b ? "selected" : ""}>${b}时</option>`).join("")}
        </select>
      </div>
      <div class="field">
        <label>定局方法</label>
        <div class="segmented" id="qm-method">
          <button type="button" data-val="zhirun" class="${method === "zhirun" ? "active" : ""}">置闰法</button>
          <button type="button" data-val="chaibu" class="${method === "chaibu" ? "active" : ""}">拆补法</button>
        </div>
      </div>
    </div>
    <div class="field">
      <label>本命信息（选填，用于本命年干落宫参看）</label>
      <input class="input" id="qm-birth-year" placeholder="出生年份、年干支或年干，如 1990、庚午、庚" value="${escapeHtml(birthYear)}" />
      <span class="hint">年干为命，甲年按旬首遁六仪取宫；导入档案将带入出生时间。</span>
    </div>
    <div class="field">
      <label>方位（可选，辅助）</label>
      <select class="select" id="qm-direction">
        <option value="">不指定</option>
        ${dirs.map((d) => `<option value="${d}" ${last.direction === d ? "selected" : ""}>${d}方</option>`).join("")}
      </select>
      <span class="hint">可填所往之方或来人方位，作旁证参看。</span>
    </div>
    <div class="field">
      <label>外应（可选，辅助）</label>
      <textarea class="textarea" id="qm-waijing" placeholder="如 起局时见鸟鸣，或闻人笑语">${escapeHtml(last.waijing || "")}</textarea>
      <span class="hint">方位与外应只作旁证，正断仍以九宫格局与用神为主。</span>
    </div>
    <div class="form-actions">
      <button class="btn btn-primary" id="qm-submit">${icon("grid")}排局推演</button>
    </div>
  `;
  hydrateIcons(box);
  const methodBox = $("#qm-method", box);
  $$("button", methodBox).forEach((b) => b.addEventListener("click", () => {
    $$("button", methodBox).forEach((x) => x.classList.remove("active"));
    b.classList.add("active");
  }));
  $("#qm-profile", box).addEventListener("change", (e) => {
    const id = Number(e.target.value);
    selectedProfile = id || null;
    const p = state.profiles.find((x) => x.id === id);
    if (p) {
      $("#qm-birth-year", box).value = String(p.birth_datetime || "").slice(0, 4);
      birthDatetime = p.birth_datetime || "";
    } else {
      birthDatetime = "";
    }
  });
  $("#qm-birth-year", box).addEventListener("input", () => { birthDatetime = ""; });
  $("#qm-now", box).addEventListener("click", () => { $("#qm-datetime", box).value = nowLocalValue(); });
  $("#qm-submit", box).addEventListener("click", async () => {
    const question = $("#qm-question", box).value.trim() || "未说明所问之事";
    const datetime = $("#qm-datetime", box).value;
    if (!datetime) { toast("请填写起局时间", "err"); return; }
    const methodVal = $("button.active", methodBox)?.dataset.val || "zhirun";
    const payload = {
      question,
      datetime,
      topic: $("#qm-topic", box).value,
      hour_branch: $("#qm-hour", box).value,
      method: methodVal,
      direction: $("#qm-direction", box).value,
      waijing: $("#qm-waijing", box).value.trim(),
    };
    const qmBirth = $("#qm-birth-year", box).value.trim();
    if (qmBirth) payload.birth_year = qmBirth;
    if (birthDatetime) payload.birth_datetime = birthDatetime;
    state.lastInputs.qimen = payload;
    await submitReading("qimen", payload, selectedProfile);
  });
}

async function submitReading(technique, payload, profileId) {
  const panel = $("#result-panel");
  const btnId = { bazi: "bazi", meihua: "mh", liuyao: "ly", xingming: "xm", hepan: "hp", daliuren: "lr", ziwei: "zw", qimen: "qm" }[technique] || technique;
  const submitBtn = payload.pet ? $("#pet-submit") : $(`#${btnId}-submit`);
  if (submitBtn) submitBtn.disabled = true;
  if (panel) panel.innerHTML = `<div class="paper-card empty" style="padding:60px 20px"><span class="spinner"></span><h3>正在推演</h3><p>排布干支，参详五行，请稍候</p></div>`;
  try {
    const res = await api.readings.calculate({ technique, input: payload, profile_id: profileId || null });
    if (submitBtn && !submitBtn.isConnected) return;
    state.currentReading = res.item;
    renderWorkspaceResult();
    if (state.meta?.stats) state.meta.stats.readings = (state.meta.stats.readings || 0) + 1;
    toast("推演完成，已存入记录", "ok");
    if (window.innerWidth < 960) panel?.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) {
    toast(e.message, "err");
    renderWorkspaceResult();
  } finally {
    if (submitBtn) submitBtn.disabled = false;
  }
}

function attachAiHandler(container, readingId) {
  const btn = $("#ai-interpret-btn", container);
  if (!btn) return;
  btn.addEventListener("click", async () => {
    if (!readingId) return;
    if (!configured()) {
      toast("请先在接口设置中配置大模型", "err");
      navigate("settings");
      return;
    }
    const body = $("#ai-body", container);
    btn.disabled = true;
    const originalHtml = body.innerHTML;
    body.classList.remove("empty-ai");
    body.innerHTML = `<p class="cursor-blink">玄枢正在观盘思索</p>`;
    let full = "";
    await api.readings.ai(readingId, {
      onDelta: (chunk) => {
        full += chunk;
        body.innerHTML = renderMarkdown(full) + `<span class="cursor-blink"></span>`;
        body.scrollTop = body.scrollHeight;
      },
      onDone: (data) => {
        full = data.content || full;
        body.innerHTML = renderMarkdown(full);
        btn.disabled = false;
        btn.innerHTML = `${icon("spark")}<span>重新解读</span>`;
        hydrateIcons(btn);
        if (state.currentReading && state.currentReading.id === readingId) state.currentReading.ai_text = full;
        toast("深度解读已生成", "ok");
      },
      onError: (msg) => {
        body.innerHTML = originalHtml || `<p>${escapeHtml(msg)}</p>`;
        btn.disabled = false;
        toast(msg, "err");
      },
    });
  });
}

/* ================= Chat ================= */

function chatHeaderHtml(session) {
  const tech = session ? session.technique : state.chat.technique;
  const pid = session ? session.profile_id : state.chat.profileId;
  return `
    <div class="chat-head">
      <div class="chat-title">${escapeHtml(session ? cleanText(session.title) : "新的问命")}</div>
      <select class="select" id="chat-tech">
        ${Object.entries(TECH_META).map(([id, m]) => `<option value="${id}" ${tech === id ? "selected" : ""}>${escapeHtml(m.name)}</option>`).join("")}
      </select>
      <select class="select" id="chat-profile">
        <option value="">不指定命主</option>
        ${state.profiles.map((p) => `<option value="${p.id}" ${Number(pid) === p.id ? "selected" : ""}>${escapeHtml(p.name)}</option>`).join("")}
      </select>
      <span class="mode-badge ${configured() ? "online" : "offline"}"><i></i>${configured() ? "AI 在线" : "本地推演"}</span>
      ${session ? `<button class="btn-text" id="chat-del" title="删除对话">${icon("trash")}</button>` : ""}
    </div>`;
}

function renderChat(view) {
  const session = state.chats.find((s) => s.id === state.chat.currentId) || null;
  view.innerHTML = `
    <div class="chat-layout">
      <aside class="paper-card chat-side">
        <div class="chat-side-head">
          <h3>问命对话</h3>
          <button class="btn btn-primary btn-sm" id="chat-new">${icon("plus")}新对话</button>
        </div>
        <div class="session-list" id="session-list"></div>
      </aside>
      <section class="paper-card chat-main">
        <div id="chat-head-wrap">${chatHeaderHtml(session)}</div>
        <div class="chat-body" id="chat-body"></div>
        <div class="chat-input-area">
          <div class="chat-input-row">
            <textarea class="textarea" id="chat-input" placeholder="说说你想问的事，或直接描述你的出生时间"></textarea>
            <button class="send-btn" id="chat-send" title="发送">${icon("send")}</button>
          </div>
          <div class="chat-input-hint">
            <span>Enter 发送，Shift 加 Enter 换行</span>
            <span>${configured() ? "玄枢将结合所选命盘与典籍作答" : "当前为本地推演模式，配置接口后可自然对话"}</span>
          </div>
        </div>
      </section>
    </div>
  `;
  hydrateIcons(view);
  renderSessionList();
  renderChatBody();
  bindChatEvents();
}

function renderSessionList() {
  const box = $("#session-list");
  if (!box) return;
  if (!state.chats.length) {
    box.innerHTML = `<div class="empty" style="padding:26px 8px"><div class="empty-seal" style="width:42px;height:42px;font-size:20px">问</div><p>还没有对话<br>从一个问题开始吧</p></div>`;
    return;
  }
  box.innerHTML = state.chats.map((s) => `
    <div class="session-item ${s.id === state.chat.currentId ? "active" : ""}" data-id="${s.id}">
      <h4>${escapeHtml(cleanText(s.title))}</h4>
      <p><span>${escapeHtml(techLabel(s.technique))}</span><span>${escapeHtml(fmtTime(s.updated_at))}</span></p>
      <button class="session-del" data-del="${s.id}" title="删除">${ICONS.close}</button>
    </div>`).join("");
  $$(".session-item", box).forEach((item) => {
    item.addEventListener("click", (e) => {
      if (e.target.closest(".session-del")) return;
      openSession(Number(item.dataset.id));
    });
  });
  $$(".session-del", box).forEach((btn) => btn.addEventListener("click", (e) => {
    e.stopPropagation();
    const id = Number(btn.dataset.del);
    confirmDialog("删除对话", "删除后该对话的全部消息将不可恢复，确定继续吗", async () => {
      try {
        await api.chats.remove(id);
        if (state.chat.currentId === id) {
          state.chat.currentId = null;
          state.chat.messages = [];
        }
        await loadChats();
        renderSessionList();
        renderChatShell();
        toast("对话已删除", "ok");
      } catch (err) { toast(err.message, "err"); }
    });
  }));
}

function renderChatShell() {
  const session = state.chats.find((s) => s.id === state.chat.currentId) || null;
  const wrap = $("#chat-head-wrap");
  if (wrap) {
    wrap.innerHTML = chatHeaderHtml(session);
    bindChatHeader();
  }
}

function renderChatBody() {
  const body = $("#chat-body");
  if (!body) return;
  const session = state.chats.find((s) => s.id === state.chat.currentId) || null;
  if (!session && !state.chat.messages.length) {
    body.innerHTML = `
      <div class="chat-welcome">
        <div class="cw-seal">玄</div>
        <h2>玄枢在此，静候君问</h2>
        <p>可问流年运势、事业财运、心性天赋，也可直接写下出生年月日时，让玄枢为你起盘细谈。</p>
        <div class="suggestions">
          <button class="suggestion">帮我看看今年的整体运势</button>
          <button class="suggestion">我的性格与天赋在哪里</button>
          <button class="suggestion">近期事业与财运如何</button>
          <button class="suggestion">我适合什么样的伴侣</button>
        </div>
      </div>`;
    $$(".suggestion", body).forEach((b) => b.addEventListener("click", () => {
      const input = $("#chat-input");
      input.value = b.textContent;
      input.focus();
      sendChat();
    }));
    return;
  }
  body.innerHTML = state.chat.messages.map((m) => messageHtml(m)).join("");
  hydrateIcons(body);
  body.scrollTop = body.scrollHeight;
}

function messageHtml(m) {
  const isUser = m.role === "user";
  const content = isUser ? `<p>${escapeHtml(cleanText(m.content)).replace(/\n/g, "<br>")}</p>` : renderMarkdown(m.content);
  return `<div class="msg ${isUser ? "user" : "assistant"} ${m.error ? "error" : ""}">
    <div class="msg-avatar">${isUser ? "我" : "玄"}</div>
    <div class="msg-bubble">${content}${m.created_at ? `<span class="msg-time">${escapeHtml(fmtTime(m.created_at))}</span>` : ""}</div>
  </div>`;
}

function bindChatHeader() {
  const techSel = $("#chat-tech");
  const profSel = $("#chat-profile");
  const session = state.chats.find((s) => s.id === state.chat.currentId);
  techSel?.addEventListener("change", async () => {
    if (session) {
      try {
        await api.chats.update(session.id, { technique: techSel.value });
        session.technique = techSel.value;
        await loadChats();
        renderSessionList();
      } catch (e) { toast(e.message, "err"); }
    } else {
      state.chat.technique = techSel.value;
    }
  });
  profSel?.addEventListener("change", async () => {
    const val = profSel.value ? Number(profSel.value) : null;
    if (session) {
      try {
        await api.chats.update(session.id, { profile_id: val });
        session.profile_id = val;
        await loadChats();
        renderSessionList();
        if (val) toast("已关联命主档案，玄枢将结合命盘作答", "ok");
      } catch (e) { toast(e.message, "err"); }
    } else {
      state.chat.profileId = val;
    }
  });
  $("#chat-del")?.addEventListener("click", () => {
    if (!session) return;
    confirmDialog("删除对话", "删除后该对话的全部消息将不可恢复，确定继续吗", async () => {
      try {
        await api.chats.remove(session.id);
        state.chat.currentId = null;
        state.chat.messages = [];
        await loadChats();
        renderSessionList();
        renderChatShell();
        renderChatBody();
        toast("对话已删除", "ok");
      } catch (e) { toast(e.message, "err"); }
    });
  });
}

function bindChatEvents() {
  bindChatHeader();
  $("#chat-new")?.addEventListener("click", () => {
    state.chat.currentId = null;
    state.chat.messages = [];
    renderSessionList();
    renderChatShell();
    renderChatBody();
    $("#chat-input")?.focus();
  });
  const input = $("#chat-input");
  input?.addEventListener("input", () => {
    input.style.height = "auto";
    input.style.height = Math.min(140, input.scrollHeight) + "px";
  });
  input?.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendChat();
    }
  });
  $("#chat-send")?.addEventListener("click", sendChat);
}

async function openSession(id) {
  try {
    const res = await api.chats.get(id);
    state.chat.currentId = id;
    state.chat.messages = res.messages || [];
    state.chat.technique = res.item.technique;
    state.chat.profileId = res.item.profile_id;
    renderSessionList();
    renderChatShell();
    renderChatBody();
  } catch (e) {
    toast(e.message, "err");
  }
}

async function sendChat() {
  if (state.chat.sending) return;
  const input = $("#chat-input");
  const content = (input?.value || "").trim();
  if (!content) return;
  if (input) { input.value = ""; input.style.height = "auto"; }

  let session = state.chats.find((s) => s.id === state.chat.currentId);
  if (!session) {
    const techSel = $("#chat-tech");
    const profSel = $("#chat-profile");
    const technique = techSel?.value || state.chat.technique || "bazi";
    const profileId = profSel?.value ? Number(profSel.value) : state.chat.profileId;
    try {
      const created = await api.chats.create({ technique, profile_id: profileId, title: content.slice(0, 16) });
      session = created.item;
      state.chats.unshift(session);
      state.chat.currentId = session.id;
      state.chat.technique = technique;
      state.chat.profileId = profileId;
    } catch (e) {
      toast(e.message, "err");
      return;
    }
  }
  state.chat.sending = true;
  const sendBtn = $("#chat-send");
  if (sendBtn) sendBtn.disabled = true;
  const now = localNow();
  const userMsg = { role: "user", content, created_at: now };
  const assistantMsg = { role: "assistant", content: "", created_at: now, streaming: true };
  state.chat.messages.push(userMsg, assistantMsg);
  renderChatBody();
  renderSessionList();
  renderChatShell();

  let full = "";
  const body = $("#chat-body");
  const updateAssistant = () => {
    const nodes = $$(".msg.assistant", body);
    const last = nodes[nodes.length - 1];
    if (!last) return;
    const bubble = $(".msg-bubble", last);
    bubble.innerHTML = (full ? renderMarkdown(full) : "") + `<span class="cursor-blink"></span>`;
    body.scrollTop = body.scrollHeight;
  };
  updateAssistant();

  await api.chats.send(session.id, content, {
    onDelta: (chunk) => {
      full += chunk;
      assistantMsg.content = full;
      updateAssistant();
    },
    onDone: async (data) => {
      full = data.content || full;
      assistantMsg.content = full;
      assistantMsg.streaming = false;
      state.chat.sending = false;
      if (sendBtn) sendBtn.disabled = false;
      renderChatBody();
      await loadChats();
      renderSessionList();
      renderChatShell();
      if (data.mode === "offline") {
        const hint = $(".chat-input-hint span:last-child");
        if (hint) hint.textContent = "当前为本地推演模式，配置接口后可自然对话";
      }
    },
    onError: (msg) => {
      assistantMsg.content = msg;
      assistantMsg.error = true;
      assistantMsg.streaming = false;
      state.chat.sending = false;
      if (sendBtn) sendBtn.disabled = false;
      renderChatBody();
      toast(msg, "err");
    },
  });
}

/* ================= Profiles ================= */

function renderProfiles(view) {
  view.innerHTML = `
    <div class="page-head">
      <div>
        <h2>命例档案</h2>
        <p>保存命主出生信息，起盘问命时可直接引用</p>
      </div>
      <button class="btn btn-primary" id="profile-new">${icon("plus")}新建档案</button>
    </div>
    <div id="profile-list"></div>
  `;
  hydrateIcons(view);
  $("#profile-new").addEventListener("click", () => openProfileModal(null));
  const list = $("#profile-list");
  if (!state.profiles.length) {
    list.innerHTML = `<div class="paper-card empty" style="padding:64px 20px"><div class="empty-seal">卷</div><h3>尚未建立命例档案</h3><p>记录姓名、性别与出生时间，之后每次排盘与问命都能直接引用。</p><button class="btn btn-primary btn-sm" id="profile-empty-new" style="margin-top:8px">${icon("plus")}新建第一份档案</button></div>`;
    hydrateIcons(list);
    $("#profile-empty-new")?.addEventListener("click", () => openProfileModal(null));
    return;
  }
  list.innerHTML = `<div class="profile-grid">${state.profiles.map((p, i) => `
    <article class="paper-card profile-card" style="animation-delay:${i * 0.04}s">
      <div class="profile-card-head">
        <div class="profile-avatar">${escapeHtml(p.name.slice(0, 1))}</div>
        <div>
          <h3>${escapeHtml(p.name)}<span class="chip ${p.gender === "女" ? "red" : "jade"}">${escapeHtml(p.gender)}</span></h3>
          <p>${escapeHtml(p.birth_text || fmtFullTime(p.birth_datetime))}${p.city ? ` ${escapeHtml(p.city)}` : ""}</p>
        </div>
      </div>
      <div class="mini-pillars">
        ${(p.pillars || []).map((x) => `<div class="mini-pillar"><span>${escapeHtml(x.label)}柱</span><b>${escapeHtml(x.gz)}</b></div>`).join("")}
      </div>
      <p class="profile-summary">${escapeHtml(cleanText(p.bazi_summary || ""))}</p>
      ${p.notes ? `<p class="profile-notes">${escapeHtml(cleanText(p.notes))}</p>` : ""}
      <div class="profile-actions">
        <button class="btn btn-primary btn-sm" data-act="read" data-id="${p.id}">${icon("bagua")}排盘</button>
        <button class="btn btn-soft btn-sm" data-act="chat" data-id="${p.id}">${icon("chat")}问命</button>
        <button class="btn btn-ghost btn-sm" data-act="edit" data-id="${p.id}">${icon("edit")}编辑</button>
        <button class="btn btn-ghost btn-sm" data-act="del" data-id="${p.id}">${icon("trash")}</button>
      </div>
    </article>`).join("")}</div>`;
  hydrateIcons(list);
  $$("[data-act]", list).forEach((btn) => btn.addEventListener("click", () => {
    const id = Number(btn.dataset.id);
    const p = state.profiles.find((x) => x.id === id);
    if (!p) return;
    if (btn.dataset.act === "read") {
      state.pendingProfileId = id;
      navigate("workspace", { tech: "bazi", profile: id });
    } else if (btn.dataset.act === "chat") {
      state.chat.profileId = id;
      state.chat.currentId = null;
      state.chat.messages = [];
      navigate("chat", { profile: id });
    } else if (btn.dataset.act === "edit") {
      openProfileModal(p);
    } else if (btn.dataset.act === "del") {
      confirmDialog("删除档案", `确定删除命例档案 ${p.name} 吗，相关推演记录不会被一并删除。`, async () => {
        try {
          await api.profiles.remove(id);
          await loadProfiles();
          renderRoute();
          toast("档案已删除", "ok");
        } catch (e) { toast(e.message, "err"); }
      });
    }
  }));
}

function openProfileModal(profile) {
  const isEdit = !!profile;
  const birth = profile ? profile.birth_datetime : "1990-01-01 12:00";
  const [d, t] = birth.split(" ");
  const gender = profile ? profile.gender : "男";
  openModal(`
    <div class="modal-head">
      <h2>${isEdit ? "编辑命例档案" : "新建命例档案"}</h2>
      <button class="modal-close" data-close-modal>${ICONS.close}</button>
    </div>
    <div class="field">
      <label>姓名或称呼</label>
      <input class="input" id="pf-name" placeholder="例如 王明轩" value="${escapeHtml(profile ? profile.name : "")}" />
    </div>
    <div class="field">
      <label>性别</label>
      <div class="segmented" id="pf-gender">
        <button type="button" data-val="男" class="${gender === "男" ? "active" : ""}">男</button>
        <button type="button" data-val="女" class="${gender === "女" ? "active" : ""}">女</button>
      </div>
    </div>
    <div class="row">
      <div class="field">
        <label>出生日期 公历</label>
        <input class="input" type="date" id="pf-date" min="1900-01-01" max="2100-12-31" value="${escapeHtml(d || "")}" />
      </div>
      <div class="field">
        <label>出生时刻</label>
        <input class="input" type="time" id="pf-time" value="${escapeHtml(t || "12:00")}" />
      </div>
    </div>
    <div class="field">
      <label>出生城市</label>
      <input class="input" id="pf-city" placeholder="选填" value="${escapeHtml(profile ? profile.city || "" : "")}" />
    </div>
    <div class="field">
      <label>补充说明</label>
      <textarea class="textarea" id="pf-notes" placeholder="选填，例如当前关注的事业方向或家庭背景" style="min-height:76px">${escapeHtml(profile ? profile.notes || "" : "")}</textarea>
    </div>
    <div class="modal-actions">
      <button class="btn btn-ghost" data-close-modal>取消</button>
      <button class="btn btn-primary" id="pf-save">${isEdit ? "保存修改" : "建立档案"}</button>
    </div>
  `);
  const modal = $("#modal-root");
  hydrateIcons(modal);
  const gbox = $("#pf-gender", modal);
  $$("button", gbox).forEach((b) => b.addEventListener("click", () => {
    $$("button", gbox).forEach((x) => x.classList.remove("active"));
    b.classList.add("active");
  }));
  $("#pf-save", modal).addEventListener("click", async () => {
    const name = $("#pf-name", modal).value.trim();
    const date = $("#pf-date", modal).value;
    const time = $("#pf-time", modal).value || "12:00";
    if (!name) { toast("请填写姓名或称呼", "err"); return; }
    if (!date) { toast("请选择出生日期", "err"); return; }
    const data = {
      name,
      gender: $("button.active", gbox)?.dataset.val || "男",
      birth_datetime: `${date} ${time}`,
      city: $("#pf-city", modal).value.trim(),
      notes: $("#pf-notes", modal).value.trim(),
    };
    const btn = $("#pf-save", modal);
    btn.disabled = true;
    try {
      if (isEdit) await api.profiles.update(profile.id, data);
      else await api.profiles.create(data);
      await loadProfiles();
      if (state.meta?.stats) state.meta.stats.profiles = state.profiles.length;
      closeModal();
      toast(isEdit ? "档案已更新" : "档案已建立", "ok");
      renderRoute();
    } catch (e) {
      toast(e.message, "err");
      btn.disabled = false;
    }
  });
}

/* ================= Records ================= */

function renderRecords(view) {
  const filters = [["all", "全部"], ["bazi", "八字命盘"], ["meihua", "梅花易数"], ["liuyao", "六爻问卦"], ["xingming", "姓名五格"], ["hepan", "合盘分析"], ["daliuren", "大六壬问卦"], ["ziwei", "紫微斗数"], ["qimen", "奇门遁甲"]];
  view.innerHTML = `
    <div class="page-head">
      <div>
        <h2>推演记录</h2>
        <p>每一次排盘与问卦都已留存，可随时回看与请玄枢再解</p>
      </div>
    </div>
    <div class="filter-bar">
      <div class="filter-chips" id="record-filters">
        ${filters.map(([id, label]) => `<button class="filter-chip ${state.recordFilter === id ? "active" : ""}" data-filter="${id}">${label}</button>`).join("")}
      </div>
      <div class="search-box">
        ${ICONS.search}
        <input id="record-search" placeholder="按标题或摘要查找" value="${escapeHtml(state.recordQuery)}" />
      </div>
    </div>
    <div id="record-list" class="record-list"><div class="skeleton" style="height:76px"></div><div class="skeleton" style="height:76px"></div></div>
  `;
  hydrateIcons(view);
  $$("#record-filters .filter-chip", view).forEach((b) => b.addEventListener("click", () => {
    state.recordFilter = b.dataset.filter;
    renderRoute();
  }));
  const search = $("#record-search", view);
  search.addEventListener("input", debounce(() => {
    state.recordQuery = search.value.trim();
    loadRecords();
  }, 280));
  loadRecords();
}

async function loadRecords() {
  const box = $("#record-list");
  if (!box) return;
  try {
    const res = await api.readings.list({
      technique: state.recordFilter === "all" ? "" : state.recordFilter,
      q: state.recordQuery,
    });
    state.records = res.items || [];
    if (!state.records.length) {
      box.innerHTML = `<div class="paper-card empty" style="padding:56px 20px"><div class="empty-seal">录</div><h3>暂无匹配记录</h3><p>完成一次快速推演，或在对话中向玄枢问命，记录会自动保存在这里。</p></div>`;
      return;
    }
    box.innerHTML = state.records.map((it, i) => `
      <div class="record-item" style="animation-delay:${Math.min(i * 0.03, 0.3)}s">
        <div class="record-icon">${icon(techIcon(it.technique))}</div>
        <div class="record-main">
          <h4>${escapeHtml(cleanText(it.title))}</h4>
          <p>${escapeHtml(cleanText(it.summary || ""))}</p>
        </div>
        <div class="record-meta">
          <div>${it.seq ? `第${it.seq}条 · ` : ""}${escapeHtml(techLabel(it.technique))}${it.has_ai ? " 已解读" : ""}</div>
          <div>${escapeHtml(fmtTime(it.created_at))}</div>
        </div>
        <div class="record-actions">
          <button class="btn btn-ghost btn-sm" data-view="${it.id}">查看</button>
          <button class="btn btn-soft btn-sm" data-ai="${it.id}">${icon("spark")}解读</button>
          <button class="btn btn-ghost btn-sm" data-del="${it.id}">${icon("trash")}</button>
        </div>
      </div>`).join("");
    hydrateIcons(box);
    $$("[data-view]", box).forEach((b) => b.addEventListener("click", () => openReadingModal(Number(b.dataset.view))));
    $$("[data-ai]", box).forEach((b) => b.addEventListener("click", () => openReadingModal(Number(b.dataset.ai), true)));
    $$("[data-del]", box).forEach((b) => b.addEventListener("click", () => {
      const id = Number(b.dataset.del);
      confirmDialog("删除推演记录", "删除后该记录与已生成的解读将不可恢复，确定继续吗", async () => {
        try {
          await api.readings.remove(id);
          toast("记录已删除", "ok");
          loadRecords();
          if (state.meta?.stats) state.meta.stats.readings = Math.max(0, (state.meta.stats.readings || 1) - 1);
        } catch (e) { toast(e.message, "err"); }
      });
    }));
  } catch (e) {
    box.innerHTML = `<div class="paper-card empty"><h3>载入失败</h3><p>${escapeHtml(e.message)}</p></div>`;
  }
}

async function openReadingModal(id, autoAi = false) {
  try {
    const res = await api.readings.get(id);
    const reading = res.item;
    openModal(`
      <div class="modal-head">
        <h2>${reading.seq ? `记录${reading.seq} · ` : ""}${escapeHtml(cleanText(reading.title))}</h2>
        <button class="modal-close" data-close-modal>${ICONS.close}</button>
      </div>
      <div id="record-detail-body" class="result-panel"></div>
    `, { wide: true });
    const body = $("#record-detail-body");
    body.innerHTML = renderRecordDetail(reading, configured());
    hydrateIcons(body);
    attachAiHandler(body, reading.id);
    if (autoAi) {
      const btn = $("#ai-interpret-btn", body);
      if (btn) {
        if (!configured()) {
          toast("请先在接口设置中配置大模型", "err");
        } else {
          setTimeout(() => btn.click(), 60);
        }
      }
    }
  } catch (e) {
    toast(e.message, "err");
  }
}

/* ================= Library ================= */

function renderLibrary(view) {
  const lib = state.library;
  const books = state.meta?.books || [];
  view.innerHTML = `
    <div class="page-head">
      <div>
        <h2>典籍阁</h2>
        <p>${books.length || "八"}部命理典籍原文在库，可随时检索参详</p>
      </div>
    </div>
    <div class="book-grid">
      ${books.map((b) => `
        <button class="book-card ${lib.book === b.name ? "active" : ""}" data-book="${escapeHtml(b.name)}">
          <span class="book-tag">${escapeHtml(b.tag)}</span>
          <h3>${escapeHtml(b.name)}</h3>
          <div class="book-author">${escapeHtml(b.author)}，${escapeHtml(b.era)}</div>
          <p>${escapeHtml(b.intro)}</p>
          <div class="book-count">${b.chars.toLocaleString()} 字，${b.lines.toLocaleString()} 行</div>
        </button>`).join("")}
    </div>
    <div class="library-search">
      <div class="search-box">
        ${ICONS.search}
        <input id="lib-input" placeholder="输入关键词，例如 甲木 正月" value="${escapeHtml(lib.query)}" />
      </div>
      <button class="btn btn-primary" id="lib-search-btn">${icon("search")}检索典籍</button>
      ${lib.book !== "全部" ? `<button class="btn btn-ghost" id="lib-clear-book">查看全部典籍</button>` : ""}
    </div>
    <div id="lib-results"></div>
  `;
  hydrateIcons(view);
  $$(".book-card", view).forEach((card) => card.addEventListener("click", () => {
    const name = card.dataset.book;
    lib.book = lib.book === name ? "全部" : name;
    renderRoute();
    if (state.library.query) doLibrarySearch();
  }));
  $("#lib-search-btn").addEventListener("click", () => doLibrarySearch());
  $("#lib-input").addEventListener("keydown", (e) => { if (e.key === "Enter") doLibrarySearch(); });
  $("#lib-clear-book")?.addEventListener("click", () => { lib.book = "全部"; renderRoute(); if (state.library.query) doLibrarySearch(); });
  renderLibraryResults();
}

function renderLibraryResults() {
  const box = $("#lib-results");
  if (!box) return;
  const lib = state.library;
  if (lib.loading) {
    box.innerHTML = `<div class="skeleton" style="height:88px;margin-bottom:10px"></div><div class="skeleton" style="height:88px"></div>`;
    return;
  }
  if (lib.results === null) {
    box.innerHTML = `<div class="paper-card empty"><div class="empty-seal">典</div><h3>检索典籍原文</h3><p>输入关键词即可在全部典籍中查找原文段落。可点击上方书卡限定检索范围，再配合八字命盘与玄枢对话参详。</p></div>`;
    return;
  }
  if (!lib.results.length) {
    box.innerHTML = `<div class="paper-card empty"><div class="empty-seal">空</div><h3>未找到相关段落</h3><p>可尝试更换关键词，例如日干名、月令名、格局名或神煞名。</p></div>`;
    return;
  }
  const terms = lib.query.split(/\s+/).filter(Boolean).map(s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const pattern = terms.length ? new RegExp(`(${terms.join("|")})`, "giu") : null;
  const highlight = text => pattern ? text.split(pattern).map((part, i) =>
    i % 2 ? `<mark>${escapeHtml(part)}</mark>` : escapeHtml(part)).join("") : escapeHtml(text);
  box.innerHTML = `<div style="font-size:12px;color:var(--ink-3);margin-bottom:10px;letter-spacing:1px">在${escapeHtml(lib.book === "全部" ? "全部典籍" : lib.book)}中找到 ${lib.results.length} 处相关段落</div>` +
    lib.results.map((r, i) => {
      const marked = highlight(r.snippet);
      return `<div class="lib-result" style="animation-delay:${Math.min(i * 0.03, 0.3)}s">
        <div class="lib-result-head"><b>${escapeHtml(r.book)}</b><span>${escapeHtml(r.title)} 第${escapeHtml(r.line)}行</span></div>
        <p>${marked}</p>
        <details class="lib-context"><summary>查看上下文</summary><div></div></details>
      </div>`;
    }).join("");
  box.querySelectorAll(".lib-context").forEach((details, i) => {
    const hit = lib.results[i];
    const target = details.querySelector("div");
    details.addEventListener("toggle", async () => {
      if (!details.open || details.dataset.loaded) return;
      details.dataset.loaded = "1";
      target.textContent = "读取中…";
      try {
        const part = await api.library.context(hit.book, hit.line);
        if (part.digest !== hit.digest) {
          target.textContent = "底本已更新，请重新检索。";
          return;
        }
        target.innerHTML = part.lines.map(row =>
          `<div class="lib-line${row.line === hit.line ? " current" : ""}"><span>${row.line}</span><span>${escapeHtml(row.text)}</span></div>`
        ).join("");
      } catch (err) {
        delete details.dataset.loaded;
        target.textContent = err.message;
      }
    });
  });
}

async function doLibrarySearch() {
  const input = $("#lib-input");
  if (input) state.library.query = input.value.trim();
  if (!state.library.query) { toast("请输入检索关键词", "err"); return; }
  state.library.loading = true;
  state.library.results = null;
  renderLibraryResults();
  try {
    const res = await api.library.search(state.library.query, state.library.book);
    state.library.results = res.items || [];
  } catch (e) {
    state.library.results = [];
    toast(e.message, "err");
  }
  state.library.loading = false;
  renderLibraryResults();
}

/* ================= Settings ================= */

function renderSettings(view) {
  const s = state.settings || {};
  const stats = state.meta?.stats || {};
  view.innerHTML = `
    <div class="settings-grid">
      <section class="paper-card settings-card">
        <h2>大模型接口</h2>
        <p class="settings-desc">支持任何兼容 OpenAI 对话格式的服务。填写服务地址、密钥与模型名称后，即可启用自然对话与深度解读。密钥仅保存在本地数据库。</p>
        <div class="field">
          <label>接口地址</label>
          <input class="input" id="set-base" placeholder="填写兼容 OpenAI 的服务地址，以 v1 结尾" value="${escapeHtml(s.api_base || "")}" />
          <span class="hint">若填写到域名即可，系统会自动补全 v1 与对话路径。</span>
        </div>
        <div class="field">
          <label>接口密钥</label>
          <input class="input" type="password" id="set-key" placeholder="${s.has_key ? "已保存密钥，留空则保持不变" : "填写接口密钥"}" value="" autocomplete="new-password" />
          <span class="hint">${s.has_key ? `当前已保存 ${escapeHtml(s.api_key || "")}` : "尚未填写密钥"}</span>
        </div>
        <div class="row">
          <div class="field">
            <label>模型名称</label>
            <input class="input" id="set-model" placeholder="例如 gpt-4o-mini" value="${escapeHtml(s.model || "")}" />
          </div>
          <div class="field">
            <label>助手称呼</label>
            <input class="input" id="set-name" placeholder="玄枢" value="${escapeHtml(s.assistant_name || "玄枢")}" />
          </div>
        </div>
        <div class="row">
          <div class="field">
            <label>回答温度</label>
            <div class="range-row">
              <input type="range" id="set-temp" min="0" max="1.5" step="0.1" value="${Number(s.temperature ?? 0.7)}" />
              <span class="range-val" id="set-temp-val">${Number(s.temperature ?? 0.7).toFixed(1)}</span>
            </div>
            <span class="hint">数值越低越稳重，越高越发散。</span>
          </div>
          <div class="field">
            <label>最大输出长度</label>
            <input class="input" type="number" id="set-tokens" min="200" max="8192" step="100" value="${Number(s.max_tokens ?? 4096)}" />
            <span class="hint">推理模型会额外消耗输出额度，建议设为 4096 以上；输出未完毕时系统会自动续写补齐。</span>
          </div>
        </div>
        <div class="form-actions">
          <button class="btn btn-primary" id="set-save">${icon("check")}保存设置</button>
          <button class="btn btn-ghost" id="set-test">${icon("spark")}测试连接</button>
        </div>
        ${s.has_key ? `<div style="margin-top:10px"><button class="btn-text" id="set-clear">清除已保存的密钥</button></div>` : ""}
        <div class="status-box" id="set-status">当前状态：${s.configured ? "已配置，AI 对话与深度解读可用" : "未配置，使用本地公式推演模式"}</div>
      </section>

      <div style="display:flex;flex-direction:column;gap:18px">
        <section class="paper-card settings-card">
          <h2>使用说明</h2>
          <ul class="tip-list" style="margin-top:14px">
            <li>自然对话与深度解读需要大模型接口，快速排盘不依赖接口也能使用。</li>
            <li>接口需兼容 OpenAI 的对话补全格式，支持流式返回时体验更佳。</li>
            <li>所有命例、对话、推演记录与密钥均保存在本地 data 目录的数据库中。</li>
            <li>输出文本会自动净化，去除间隔号、斜杠、括号说明与破折号，保持行文干净。</li>
          </ul>
          <div class="stat-row">
            <div class="stat-box"><b>${stats.profiles || 0}</b><span>命例档案</span></div>
            <div class="stat-box"><b>${stats.readings || 0}</b><span>推演记录</span></div>
            <div class="stat-box"><b>${stats.chats || 0}</b><span>对话场次</span></div>
            <div class="stat-box"><b>${stats.messages || 0}</b><span>对话消息</span></div>
          </div>
        </section>
        <section class="paper-card settings-card">
          <h2>当前接口</h2>
          <div class="kv"><span>运行模式</span><span>${s.configured ? "AI 增强模式" : "本地推演模式"}</span></div>
          <div class="kv"><span>模型名称</span><span>${escapeHtml(s.model || "未设置")}</span></div>
          <div class="kv"><span>服务地址</span><span>${s.api_base ? "已设置" : "未设置"}</span></div>
        </section>
      </div>
    </div>
  `;
  hydrateIcons(view);
  const temp = $("#set-temp", view);
  temp.addEventListener("input", () => { $("#set-temp-val", view).textContent = Number(temp.value).toFixed(1); });
  $("#set-save", view).addEventListener("click", async () => {
    const payload = {
      api_base: $("#set-base", view).value.trim(),
      model: $("#set-model", view).value.trim(),
      assistant_name: $("#set-name", view).value.trim() || "玄枢",
      temperature: Number(temp.value),
      max_tokens: Number($("#set-tokens", view).value) || 4096,
    };
    const key = $("#set-key", view).value.trim();
    if (key) payload.api_key = key;
    const btn = $("#set-save", view);
    btn.disabled = true;
    try {
      const res = await api.settings.save(payload);
      state.settings = res.item;
      updateShell();
      toast("设置已保存", "ok");
      renderSettings(view);
    } catch (e) {
      toast(e.message, "err");
      btn.disabled = false;
    }
  });
  $("#set-test", view).addEventListener("click", async () => {
    const status = $("#set-status", view);
    const btn = $("#set-test", view);
    btn.disabled = true;
    status.className = "status-box";
    status.innerHTML = `<span class="spinner" style="width:13px;height:13px;vertical-align:-2px"></span> 正在连接接口并等待模型回复`;
    try {
      const payload = {
        api_base: $("#set-base", view).value.trim(),
        model: $("#set-model", view).value.trim(),
        api_key: $("#set-key", view).value.trim(),
      };
      const res = await api.settings.test(payload);
      if (res.ok) {
        status.className = "status-box ok";
        status.textContent = cleanText(`连接成功，耗时 ${res.latency_ms} 毫秒，模型回复 ${res.reply || "正常"}`);
        toast("接口连接成功", "ok");
      } else {
        status.className = "status-box fail";
        status.textContent = cleanText(`连接失败：${res.message}`);
        toast(res.message, "err");
      }
    } catch (e) {
      status.className = "status-box fail";
      status.textContent = cleanText(`连接失败：${e.message}`);
      toast(e.message, "err");
    }
    btn.disabled = false;
  });
  $("#set-clear", view)?.addEventListener("click", () => {
    confirmDialog("清除密钥", "清除后 AI 对话与深度解读将不可用，快速推演不受影响。确定继续吗", async () => {
      try {
        const res = await api.settings.save({ clear_key: true });
        state.settings = res.item;
        updateShell();
        toast("密钥已清除", "ok");
        renderSettings(view);
      } catch (e) { toast(e.message, "err"); }
    }, "确认清除");
  });
}

/* ================= Start ================= */

boot();

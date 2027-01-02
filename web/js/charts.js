import { renderPet } from "./pets.js";
import { escapeHtml, icon, cleanText, renderMarkdown, TECH_META } from "./ui.js";

function elClass(el) {
  return ["木", "火", "土", "金", "水"].includes(el) ? `el-${el}` : "";
}

function renderSections(sections = []) {
  if (!sections.length) return "";
  return `<div class="sections">${sections.map((s, i) => `
    <section class="paper-card text-section" style="animation:fadeUp .45s ease both;animation-delay:${i * 0.05}s">
      <h3>${escapeHtml(cleanText(s.title || ""))}${s.source ? `<span class="src">${escapeHtml(cleanText(s.source))}</span>` : ""}</h3>
      <p>${escapeHtml(s.verbatim ? s.content : cleanText(s.content || "")).replace(/\n/g, "<br>")}</p>
    </section>`).join("")}</div>`;
}

export function renderAiPanel(readingId, aiText = "", configured = false) {
  const hasText = !!(aiText && aiText.trim());
  return `
    <section class="paper-card ai-panel" id="ai-panel">
      <div class="ai-panel-head">
        <h3>玄枢深度解读</h3>
        <button class="btn btn-soft btn-sm" id="ai-interpret-btn" data-reading-id="${readingId || ""}" ${readingId ? "" : "disabled"}>
          ${icon("spark")}<span>${hasText ? "重新解读" : "请玄枢解读"}</span>
        </button>
      </div>
      <div class="ai-body ${hasText ? "" : "empty-ai"}" id="ai-body">${hasText ? renderMarkdown(aiText) : (configured ? "点击上方按钮，由大模型结合典籍与命盘数据生成一段更细腻的个性化解读。" : "当前尚未配置大模型接口，请前往接口设置填写兼容 OpenAI 的服务信息。配置完成后即可生成深度解读。")}</div>
    </section>`;
}

function renderBaziVisual(r) {
  const p = r.pillars || [];
  const fe = r.five_elements || {};
  const st = r.strength || {};
  const fav = r.favorable || {};
  const luck = r.luck || {};
  const maxScore = Math.max(1, ...Object.values(fe.scores || { 木: 1 }));
  const pillarsHtml = p.map((item) => `
    <div class="pillar ${item.key === "day" ? "day" : ""}">
      <span class="pillar-label">${escapeHtml(item.label)}</span>
      <span class="pillar-god">${escapeHtml(item.ten_god)}</span>
      <div class="pillar-gz">
        <span class="pillar-stem ${elClass(item.stem_element)}">${escapeHtml(item.stem)}</span>
        <span class="pillar-el">${escapeHtml(item.stem_element)}</span>
        <span class="pillar-branch ${elClass(item.branch_element)}">${escapeHtml(item.branch)}</span>
        <span class="pillar-el">${escapeHtml(item.branch_element)}</span>
      </div>
      <div class="pillar-hidden">${(item.hidden || []).map((h) => `<span class="${elClass(h.element)}">${escapeHtml(h.stem)} ${escapeHtml(h.ten_god)}</span>`).join("")}</div>
      <div class="pillar-nayin">${escapeHtml(item.nayin)}</div>
    </div>`).join("");

  const meters = ["木", "火", "土", "金", "水"].map((el) => {
    const score = (fe.scores || {})[el] || 0;
    const pct = Math.round((score / maxScore) * 100);
    return `<div class="meter-row">
      <span class="meter-label"><i class="bg-${el}" style="width:7px;height:7px;border-radius:50%;display:inline-block"></i>${el}</span>
      <div class="meter-track"><div class="meter-fill bg-${el}" style="width:${pct}%"></div></div>
      <span class="meter-val">${score}</span>
    </div>`;
  }).join("");

  if (r.pet) return renderPet(r, { pillarsHtml, meters }, renderSections);
  const shenshaHtml = (r.shensha || []).length
    ? r.shensha.map((s) => `<span class="chip gold" title="${escapeHtml(s.note || "")}">${escapeHtml(s.name)} ${escapeHtml(s.position)}${escapeHtml(s.branch)}</span>`).join("")
    : `<span class="chip">四柱平和</span>`;

  const cyclesHtml = (luck.cycles || []).map((c) => {
    const current = luck.current_cycle && luck.current_cycle.index === c.index;
    return `<div class="luck-item ${current ? "current" : ""}">
      <div class="l-gz"><span class="${elClass(c.stem_element)}">${escapeHtml(c.stem)}</span><span class="${elClass(c.branch_element)}">${escapeHtml(c.branch)}</span></div>
      <div class="l-god">${escapeHtml(c.ten_god)}</div>
      <div class="l-age">${c.start_age}岁至${c.end_age}岁</div>
      <div class="l-year">${c.start_year}年起</div>
    </div>`;
  }).join("");

  const tiaohou = r.tiaohou || {};
  const basisList = (st.basis || []).filter((b) => b.label !== "基础力量");
  const basisSummary = basisList.length
    ? basisList.map((b) => `${b.label}加${b.points}分`).join("，")
    : "无额外加权";
  return `
    <div class="paper-card result-hero">
      <div class="rh-main">
        <h2>${escapeHtml(r.name)} 八字命盘</h2>
        <p>${escapeHtml(r.gender)}命，${escapeHtml(r.birth?.text || "")}。${escapeHtml(r.summary || "")}</p>
      </div>
      <div class="result-stamp">${escapeHtml(st.level || "命盘")}<small>日主旺衰</small></div>
    </div>

    <div class="paper-card pillars">${pillarsHtml}</div>

    <div class="info-grid">
      <div class="paper-card info-card">
        <h3>五行与旺衰</h3>
        <div class="strength-box">
          <div class="strength-ring" style="--pct:${Math.max(4, Math.min(100, st.score || 0))}%"><b>${st.score || 0}<small>分</small></b></div>
          <div class="strength-meta">
            <b>${escapeHtml(st.level || "")}</b>
            <span>日主${escapeHtml(r.day_master?.stem || "")}${escapeHtml(r.day_master?.element || "")}，基础${st.raw_score ?? st.score ?? 0}分，综合${st.score || 0}分。${escapeHtml(basisSummary)}。</span>
          </div>
        </div>
        ${meters}
      </div>
      <div class="paper-card info-card">
        <h3>喜用与调候</h3>
        <div class="tag-row" style="margin-top:0">
          ${(fav.tiaohou_stems || []).length
            ? `<span class="chip jade">调候用神 ${escapeHtml(fav.tiaohou_stems.join("、"))}</span>`
            : ""}
          <span class="chip jade">全局主用 ${escapeHtml((fav.primary || []).join("、"))}</span>
          ${(fav.secondary || []).length ? '<span class="chip">次用 ' + escapeHtml(fav.secondary.join("、")) + '</span>' : ''}
          ${(fav.fuyi_elements || []).length ? `<span class="chip gold">扶抑 喜${escapeHtml(fav.fuyi_elements.join("、"))}</span>` : ""}
          ${(fav.avoid || []).length ? `<span class="chip red">忌 ${escapeHtml(fav.avoid.join("、"))}</span>` : ""}
        </div>
        <div class="kv" style="margin-top:12px"><span>取用依据</span><span>${escapeHtml(fav.reason || "")}${fav.caution ? escapeHtml(fav.caution) : ""}</span></div>
        <div class="kv"><span>当前流年</span><span>${r.current_year?.year || ""}年 ${escapeHtml(r.current_year?.gz || "")}，主${escapeHtml(r.current_year?.ten_god || "")}</span></div>
        <div class="kv"><span>神煞提示</span><span>${shenshaHtml}</span></div>
        ${tiaohou.title ? `<div class="kv"><span>调候条目</span><span>穷通宝鉴 ${escapeHtml((tiaohou.passages || []).map(p => p.title + "第" + p.line + "行").join("、") || tiaohou.title)}</span></div>` : ""}
      </div>
    </div>

    <div class="paper-card info-card">
      <h3>大运走势</h3>
      <div class="kv" style="border-bottom:0;padding-top:0"><span>${escapeHtml(luck.direction || "")}</span><span>${escapeHtml(luck.start_text || "")}，约${escapeHtml(luck.start_date || "")}交运</span></div>
      <div class="luck-scroll">${cyclesHtml}</div>
    </div>

    ${renderSections(r.sections)}
  `;
}

function hexLines(lines = []) {
  return `<div class="hex-lines">${lines.map((ln) => `
    <div class="hex-line ${ln.yang ? "" : "yin"} ${ln.moving ? "moving" : ""}">
      <span class="bar"></span>${ln.yang ? "" : `<span class="bar"></span>`}
    </div>`).join("")}</div>`;
}

function hexCard(item, tag, primary = false) {
  if (!item) return "";
  return `<div class="hex-card ${primary ? "primary" : ""}">
    <span class="hex-tag">${escapeHtml(tag)}</span>
    ${hexLines(item.lines || [])}
    <div class="hex-name">${escapeHtml(item.name || "")}</div>
    <div class="hex-sub">上${escapeHtml(item.upper?.name || "")}${escapeHtml(item.upper?.nature || "")} 下${escapeHtml(item.lower?.name || "")}${escapeHtml(item.lower?.nature || "")}</div>
    <div class="hex-meaning">${escapeHtml(item.meaning || "")}</div>
    ${item.gua_ci ? `<div class="hex-gua">${escapeHtml(item.gua_ci)}</div>` : ""}
  </div>`;
}

function renderMeihuaVisual(r) {
  const rel = r.relations || {};
  const relCard = (title, obj) => obj ? `<div class="kv"><span>${escapeHtml(title)}</span><span>${escapeHtml(obj.name)}，${escapeHtml(obj.text)}</span></div>` : "";
  return `
    <div class="paper-card result-hero">
      <div class="rh-main">
        <h2>梅花易数 观象</h2>
        <p>所问：${escapeHtml(r.question)}。${escapeHtml(r.method_label)}，${escapeHtml(r.time_text)}。</p>
      </div>
      <div class="result-stamp">${escapeHtml(r.fortune)}<small>卦象总评</small></div>
    </div>

    <div class="paper-card hex-showcase">
      ${hexCard(r.ben, "本卦 主当下", true)}
      ${hexCard(r.hu, "互卦 主过程")}
      ${hexCard(r.bian, "变卦 主趋向")}
    </div>

    <div class="info-grid">
      <div class="paper-card info-card">
        <h3>体用生克</h3>
        <div class="kv"><span>体卦</span><span>${escapeHtml(r.ti?.position || "")}${escapeHtml(r.ti?.name || "")}，五行属${escapeHtml(r.ti?.element || "")}，${escapeHtml(r.ti?.image || "")}</span></div>
        <div class="kv"><span>用卦</span><span>${escapeHtml(r.yong?.position || "")}${escapeHtml(r.yong?.name || "")}，五行属${escapeHtml(r.yong?.element || "")}，${escapeHtml(r.yong?.image || "")}</span></div>
        <div class="kv"><span>动爻</span><span>第${r.moving_line}爻发动</span></div>
        ${relCard("体用关系", rel.ti_yong)}
      </div>
      <div class="paper-card info-card">
        <h3>互变之机</h3>
        ${relCard("中间过程", rel.hu)}
        ${relCard("最终趋向", rel.bian)}
        <div class="kv"><span>卦象总评</span><span>${escapeHtml(r.fortune)}，综合得分 ${r.fortune_score}</span></div>
      </div>
    </div>

    ${renderSections(r.sections)}
  `;
}

function lyLine(ln) {
  return `<div class="ly-line ${ln.yang ? "" : "yin"} ${ln.moving ? "moving" : ""}">
    <span class="ly-bar"></span>${ln.yang ? "" : `<span class="ly-bar"></span>`}
  </div>`;
}

function renderLiuyaoVisual(r) {
  const lines = [...(r.ben?.lines || [])].sort((a, b) => b.position - a.position);
  const fushen = r.yong_shen?.fushen;
  const rows = lines.map((ln) => {
    const fs = fushen && fushen.under_position === ln.position ? `${escapeHtml(fushen.liuqin)} ${escapeHtml(fushen.branch)}${escapeHtml(fushen.element)}` : "";
    const changed = ln.changed ? `${escapeHtml(ln.changed.liuqin)} ${escapeHtml(ln.changed.stem)}${escapeHtml(ln.changed.branch)} <span class="${elClass(ln.changed.element)}">${escapeHtml(ln.changed.element)}</span>` : "";
    return `<tr>
      <td class="ly-god">${escapeHtml(ln.liushen)}</td>
      <td class="ly-god">${fs}</td>
      <td><b>${escapeHtml(ln.liuqin)}</b> <span class="${elClass(ln.element)}">${escapeHtml(ln.stem)}${escapeHtml(ln.branch)}${escapeHtml(ln.element)}</span>${ln.moving ? ' <span class="ly-moving">动</span>' : ""}</td>
      <td>${lyLine(ln)}</td>
      <td>${ln.is_shi ? '<span class="ly-shi shi">世</span>' : ln.is_ying ? '<span class="ly-shi ying">应</span>' : ""}</td>
      <td>${changed}</td>
    </tr>`;
  }).join("");

  const yong = r.yong_shen || {};
  return `
    <div class="paper-card result-hero">
      <div class="rh-main">
        <h2>六爻问占 ${escapeHtml(r.ben?.name || "")}</h2>
        <p>所问：${escapeHtml(r.question)}。${escapeHtml(r.day?.date || "")}，日干${escapeHtml(r.day?.day_stem || "")}，月建${escapeHtml(r.day?.month_branch || "")}月。</p>
      </div>
      <div class="result-stamp">${escapeHtml(r.fortune)}<small>卦象总评</small></div>
    </div>

    <div class="paper-card liuyao-board">
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px">
        <span class="chip red">本卦 ${escapeHtml(r.ben?.name || "")}</span>
        <span class="chip">${escapeHtml(r.ben?.palace || "")}宫${escapeHtml(r.ben?.palace_element || "")}</span>
        <span class="chip">${escapeHtml(r.ben?.kind || "")}</span>
        <span class="chip">世${r.ben?.shi}爻 应${r.ben?.ying}爻</span>
        <span class="chip gold">变卦 ${escapeHtml(r.bian?.name || "")}</span>
        <span class="chip jade">用神 ${escapeHtml(yong.label || yong.liuqin || "")}${escapeHtml(yong.line?.branch || "")}${escapeHtml(yong.element || "")} 月令${escapeHtml(yong.state || "")}</span>
      </div>
      <table class="ly-table">
        <thead><tr><th>六神</th><th>伏神</th><th>六亲与纳甲</th><th>卦爻</th><th>世应</th><th>变爻</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
    </div>

    ${renderSections(r.sections)}
  `;
}

function renderXingmingVisual(r) {
  const order = ["天格", "人格", "地格", "外格", "总格"];
  const grids = order.map((key) => {
    const g = r.grids?.[key];
    if (!g) return "";
    return `<div class="grid-card ${key === "人格" ? "core" : ""}">
      <div class="g-name">${escapeHtml(key)}</div>
      <div class="g-num ${elClass(g.element)}">${g.number}</div>
      <div class="g-title">${escapeHtml(g.name)}</div>
      <span class="g-level ${escapeHtml(g.level)}">${escapeHtml(g.level)}</span>
      <div class="g-desc">${escapeHtml(g.desc)}</div>
    </div>`;
  }).join("");
  const sc = r.sancai || {};
  const nodes = (sc.elements || []).map((el, i) => `<div class="sancai-node ${elClass(el)}">${escapeHtml(el)}</div>${i < 2 ? `<span class="sancai-arrow">${escapeHtml((sc.relations || [])[i] || "")}</span>` : ""}`).join("");
  const strokes = (r.strokes || []).map((s) => `<span class="chip">${escapeHtml(s.char)} ${s.strokes}画</span>`).join("");
  return `
    <div class="paper-card result-hero">
      <div class="rh-main">
        <h2>${escapeHtml(r.name)} 姓名五格</h2>
        <p>姓${escapeHtml(r.surname)}，名${escapeHtml(r.given)}。${escapeHtml(r.summary || "")}</p>
      </div>
      <div class="result-stamp">${escapeHtml(r.fortune)}<small>姓名总评</small></div>
    </div>

    <div class="paper-card grids">${grids}</div>

    <div class="paper-card sancai-box">
      <div class="sancai-flow">${nodes}</div>
      <div class="sancai-text">
        <div class="tag-row" style="margin-top:0;margin-bottom:8px">${strokes}</div>
        三才配置评为${escapeHtml(sc.level || "")}。${escapeHtml(sc.text || "")}
      </div>
    </div>

    ${renderSections(r.sections)}
  `;
}

function hepanPersonCard(p, tag) {
  const pillars = (p.pillars || []).map((x) => `
    <div class="hp-pillar">
      <span class="hp-pillar-label">${escapeHtml(x.label)}</span>
      <span class="hp-gz"><b class="${elClass(x.stem_element)}">${escapeHtml(x.stem)}</b><b class="${elClass(x.branch_element)}">${escapeHtml(x.branch)}</b></span>
      <span class="hp-god">${escapeHtml(x.ten_god)}</span>
    </div>`).join("");
  const fav = p.favorable || {};
  return `
    <div class="paper-card info-card">
      <h3>${escapeHtml(tag)} ${escapeHtml(p.name || "")}</h3>
      <div class="kv"><span>基本信息</span><span>${escapeHtml(p.gender || "")}，${escapeHtml(p.birth_text || "")}${p.city ? `，${escapeHtml(p.city)}` : ""}</span></div>
      <div class="hp-pillars">${pillars}</div>
      <div class="tag-row">
        <span class="chip jade">日主 ${escapeHtml(p.day_master?.stem || "")}${escapeHtml(p.day_master?.element || "")}</span>
        <span class="chip">${escapeHtml(p.strength?.level || "")} ${p.strength?.score ?? 0}分</span>
        ${(fav.tiaohou_stems || []).length ? `<span class="chip gold">调候 ${escapeHtml(fav.tiaohou_stems.join("、"))}</span>` : ""}
        <span class="chip">喜用 ${escapeHtml((fav.elements || []).join("、"))}</span>
        ${(fav.avoid || []).length ? `<span class="chip red">忌 ${escapeHtml(fav.avoid.join("、"))}</span>` : ""}
      </div>
      <div class="kv"><span>命局摘要</span><span>${escapeHtml(p.summary || "")}</span></div>
    </div>`;
}

function renderHepanVisual(r) {
  const persons = r.persons || {};
  const pa = persons.a || {};
  const pb = persons.b || {};
  const wx = r.wuxing || {};
  const rel = r.relations || {};
  const palace = r.palace || {};
  const fortune = r.fortune || {};
  const dims = r.dimensions || [];

  const dimHtml = dims.map((d) => {
    const score = Math.max(0, Math.min(100, Number(d.score) || 0));
    return `<div class="hp-dim">
      <div class="hp-dim-head"><span>${escapeHtml(d.title || "")}</span><b>${score}分</b></div>
      <div class="meter-track"><div class="meter-fill" style="width:${score}%;background:linear-gradient(90deg,#c1503b,#b4432f)"></div></div>
      <div class="hp-dim-foot"><span>权重${d.weight}%</span><span>${escapeHtml(d.summary || "")}</span></div>
    </div>`;
  }).join("");

  const wxRows = ["木", "火", "土", "金", "水"].map((el) => {
    const a = Number((wx.pct_a || {})[el] || 0);
    const b = Number((wx.pct_b || {})[el] || 0);
    return `<div class="hp-wx-row">
      <span class="hp-wx-el ${elClass(el)}">${el}</span>
      <div class="hp-wx-bars">
        <div class="hp-wx-bar"><span class="hp-wx-name">${escapeHtml(pa.name || "甲")}</span><div class="meter-track"><div class="meter-fill bg-${el}" style="width:${Math.min(100, a)}%"></div></div><span class="hp-wx-val">${a}%</span></div>
        <div class="hp-wx-bar"><span class="hp-wx-name">${escapeHtml(pb.name || "乙")}</span><div class="meter-track"><div class="meter-fill bg-${el}" style="width:${Math.min(100, b)}%"></div></div><span class="hp-wx-val">${b}%</span></div>
      </div>
    </div>`;
  }).join("");

  const relItems = [...(rel.items || [])].sort((x, y) => Math.abs(y.weight || 0) - Math.abs(x.weight || 0));
  const relHtml = relItems.length
    ? relItems.slice(0, 8).map((it) => `<div class="hp-rel ${it.positive === false ? "bad" : it.positive === true ? "good" : ""}"><span class="hp-rel-kind">${escapeHtml(it.kind || "")}</span><span>${escapeHtml(it.detail || "")}</span></div>`).join("")
    : `<p class="hp-muted">四柱之间未见明显合冲。</p>`;

  const palacePoints = (palace.points || []).slice(0, 5).map((x) => `<p class="hp-note">${escapeHtml(x)}</p>`).join("");
  const cycleChip = (p, c) => c
    ? `<span class="chip ${c.favorable == null ? "" : c.favorable ? "jade" : "red"}">${escapeHtml(p.name || "")} ${escapeHtml(c.gz || "")} ${escapeHtml(c.support_label || (c.favorable ? "与喜用合" : "与喜用违"))}</span>`
    : `<span class="chip">${escapeHtml(p.name || "")} 尚未起运</span>`;
  const yearsHtml = (fortune.a_years || []).map((y, i) => {
    const yb = (fortune.b_years || [])[i] || {};
    const bCount = yb.fav_count ?? 0;
    const bothFav = y.favorable === true && yb.favorable === true;
    const bothBad = y.favorable === false && yb.favorable === false;
    const cls = bothFav ? "jade" : bothBad ? "red" : "";
    return `<span class="chip ${cls}">${y.year} ${escapeHtml(y.gz || "")} 甲主${y.fav_count}喜 乙主${bCount}喜</span>`;
  }).join("");

  return `
    <div class="paper-card result-hero">
      <div class="rh-main">
        <h2>${escapeHtml(r.title || "双人合盘")}</h2>
        <p>${escapeHtml(r.summary || "")}</p>
      </div>
      <div class="result-stamp">${escapeHtml(r.level || "合盘")}<small>合盘 ${r.score ?? 0}分</small></div>
    </div>

    <div class="info-grid">
      ${hepanPersonCard(pa, "甲主")}
      ${hepanPersonCard(pb, "乙主")}
    </div>

    <div class="paper-card info-card">
      <h3>分项评估</h3>
      <div class="hp-dims">${dimHtml}</div>
    </div>

    <div class="info-grid">
      <div class="paper-card info-card">
        <h3>五行互补</h3>
        <p class="hp-summary">${escapeHtml(wx.summary || "")}</p>
        <div class="tag-row">
          <span class="chip jade">喜用互补 ${wx.mutual_support ?? 0}分</span>
          <span class="chip">分布相近 ${wx.similarity ?? 0}%</span>
          <span class="chip ${(wx.conflict ?? 0) >= 30 ? "red" : "gold"}">忌神叠加影响 ${wx.conflict ?? 0}%</span>
        </div>
        <div class="hp-wx">${wxRows}</div>
      </div>
      <div class="paper-card info-card">
        <h3>日主与四柱关系</h3>
        <p class="hp-summary">${escapeHtml(rel.summary || "")}</p>
        <div class="tag-row">
          <span class="chip jade">甲主视乙主为 ${escapeHtml(rel.day_master_relation?.a_sees_b || "")}</span>
          <span class="chip jade">乙主视甲主为 ${escapeHtml(rel.day_master_relation?.b_sees_a || "")}</span>
          <span class="chip">日干 ${escapeHtml(rel.day_stem?.kind || "")}</span>
          <span class="chip ${rel.day_branch?.positive === false ? "red" : rel.day_branch?.positive === true ? "jade" : ""}">日支 ${escapeHtml(rel.day_branch?.kind || "")}</span>
        </div>
        <div class="hp-rels">${relHtml}</div>
      </div>
    </div>

    <div class="info-grid">
      <div class="paper-card info-card">
        <h3>${escapeHtml(palace.title || "日支宫位")}</h3>
        <p class="hp-summary">${escapeHtml(palace.summary || "")}</p>
        ${palacePoints}
      </div>
      <div class="paper-card info-card">
        <h3>大运流年同步</h3>
        <p class="hp-summary">${escapeHtml(fortune.summary || "")}</p>
        <div class="tag-row">
          ${cycleChip(pa, fortune.a_cycle)}
          ${cycleChip(pb, fortune.b_cycle)}
        </div>
        <div class="tag-row">${yearsHtml}</div>
      </div>
    </div>

    <div class="paper-card info-card">
      <h3>合盘要点</h3>
      <div class="tag-row" style="margin-top:0">
        ${(r.highlights || []).map((x) => `<span class="chip jade">${escapeHtml(x)}</span>`).join("")}
      </div>
      <div class="hp-cautions">
        ${(r.cautions || []).map((x) => `<p class="hp-caution">${escapeHtml(x)}</p>`).join("")}
      </div>
    </div>

    ${renderSections(r.sections)}
  `;
}

const LR_EL = { 子: "水", 丑: "土", 寅: "木", 卯: "木", 辰: "土", 巳: "火", 午: "火", 未: "土", 申: "金", 酉: "金", 戌: "土", 亥: "水" };
const LR_AUSP = new Set(["贵人", "六合", "青龙", "太常", "太阴", "天后"]);
const LR_GRID = [["巳", "午", "未", "申"], ["辰", null, null, "酉"], ["卯", null, null, "戌"], ["寅", "丑", "子", "亥"]];

function lrJm(j) {
  return `<span class="lr-jm ${LR_AUSP.has(j) ? "ausp" : ""}">${escapeHtml(j || "")}</span>`;
}

function renderDaliurenVisual(r) {
  const tp = r.tianpan || {}, jm = r.jiang || {}, st = r.states || {};
  const cell = (g) => `<div class="lr-cell">
    <div class="lr-top">${lrJm(jm[tp[g]])}<b class="${elClass(LR_EL[tp[g]])}">${escapeHtml(tp[g] || "")}</b></div>
    <div class="lr-g">${escapeHtml(g)}</div>
  </div>`;
  const inner = [
    `<b>${escapeHtml(r.time?.day_gz || "")}</b><small>日干支 ${escapeHtml(r.time?.hour_gz || "")}时</small>`,
    `<b>${escapeHtml(r.daynight || "")}</b><small>${escapeHtml(r.daynight || "")}贵${escapeHtml(r.guiren?.used || "")}临${escapeHtml(r.guiren?.ground || "")}</small>`,
    `<b>${escapeHtml(r.yuejiang?.name || "")}</b><small>月将加${escapeHtml(r.time?.hour || "")}时 ${escapeHtml(r.guiren?.direction || "")}</small>`,
    `<b>${escapeHtml((r.xun?.kong || []).join(""))}</b><small>空亡 旬首${escapeHtml(r.xun?.head || "")}</small>`,
  ];
  let ni = 0;
  const grid = LR_GRID.map((row) => row.map((g) => g ? cell(g) : `<div class="lr-cell lr-inner">${inner[ni++]}</div>`).join("")).join("");

  const ke = [...(r.ke || [])].reverse().map((k) => `<div class="lr-ke">
    <div class="lr-ke-top">${lrJm(k.jiang)}<b class="${elClass(k.top_el)}">${escapeHtml(k.top)}</b></div>
    <div class="lr-ke-rel">${escapeHtml(k.rel || "")}</div>
    <div class="lr-ke-bot ${elClass(k.bottom_el)}">${escapeHtml(k.bottom)}${k.stem ? "<i>日</i>" : ""}</div>
    <small>第${k.idx}课</small>
  </div>`).join("");

  const chuan = (r.chuan || []).map((c) => `<div class="lr-chuan ${c.kong ? "kong" : ""}">
    <div class="lr-chuan-label">${escapeHtml(c.label)}</div>
    <div class="lr-chuan-top">${lrJm(c.jiang)}<b class="${elClass(LR_EL[c.branch])}">${escapeHtml(c.branch)}</b></div>
    <div class="lr-chuan-name">${escapeHtml(c.name || "")}${c.kong ? '<span class="lr-kong">空</span>' : ""}</div>
    <div class="lr-meta">遁干${escapeHtml(c.dun || "无")} ${escapeHtml(c.qin || "")} ${escapeHtml(c.state || "")}</div>
    <div class="lr-meta">刑${escapeHtml(c.xing || "")} 合${escapeHtml(c.he || "")} 冲${escapeHtml(c.chong || "")}</div>
  </div>`).join("");

  const k = r.keti || {};
  const extras = (r.extra_keti || []);
  const stateChips = Object.entries(st).map(([b, s]) => `<span class="lr-state s-${s}">${escapeHtml(b)}${escapeHtml(s)}</span>`).join("");
  const ys = r.yongshen || {};
  const ysItems = (ys.items || []).map((it) => `<div class="lr-extra"><b>${escapeHtml(it.role || "")}${escapeHtml(it.branch || "")}${it.score !== undefined ? ` 评分${it.score}` : ""}</b>${escapeHtml(cleanText(it.text || ""))}</div>`).join("");
  const bm = r.benming;
  const xn = r.xingnian;
  const mingHtml = (bm || xn) ? `
    ${bm ? `<div class="lr-extra"><b>本命${escapeHtml(bm.ganzhi || bm.branch)}</b>${escapeHtml(cleanText(bm.text || ""))}${bm.score !== undefined ? ` 评分${bm.score}` : ""}</div>` : ""}
    ${xn ? `<div class="lr-extra"><b>行年${escapeHtml(xn.ganzhi || xn.branch)}</b>${escapeHtml(cleanText(xn.text || ""))}${xn.score !== undefined ? ` 评分${xn.score}` : ""}</div>` : ""}` : "";
  const yj = r.yuejiang || {};

  return `
    <div class="paper-card result-hero">
      <div class="rh-main">
        <h2>大六壬问卦 ${escapeHtml(k.name || "")}</h2>
        <p>所问：${escapeHtml(r.question)}。${escapeHtml(r.time?.text || "")}起课，四柱${escapeHtml(r.time?.pillars_text || "")}，占时${escapeHtml(r.time?.hour || "")}时，${escapeHtml(r.daynight || "")}占。</p>
      </div>
      <div class="result-stamp">${escapeHtml(r.fortune)}<small>课象总评</small></div>
    </div>

    <div class="paper-card lr-board">
      <div class="lr-grid">${grid}</div>
      <div class="lr-side">
        <h3>四课</h3>
        <div class="lr-ke-row">${ke}</div>
        <h3>三传</h3>
        <div class="lr-chuan-row">${chuan}</div>
      </div>
    </div>

    <div class="info-grid">
      <div class="paper-card info-card">
        <h3>起课要素</h3>
        <div class="kv"><span>四柱</span><span>${escapeHtml(r.time?.pillars_text || "")}</span></div>
        <div class="kv"><span>占时</span><span>${escapeHtml(r.time?.hour || "")}时${r.time?.hour_source ? "，" + escapeHtml(r.time.hour_source) : ""}</span></div>
        <div class="kv"><span>月将</span><span>${escapeHtml(yj.name || "")}，自${escapeHtml(yj.term || "")}后用事${yj.source ? "，" + escapeHtml(yj.source) : ""}</span></div>
        <div class="kv"><span>昼夜</span><span>${escapeHtml(r.daynight || "")}占${r.daynight_source ? "，" + escapeHtml(r.daynight_source) : ""}</span></div>
        <div class="kv"><span>贵人</span><span>昼贵${escapeHtml(r.guiren?.day || "")} 夜贵${escapeHtml(r.guiren?.night || "")}，用${escapeHtml(r.guiren?.used || "")}临${escapeHtml(r.guiren?.ground || "")}，${escapeHtml(r.guiren?.direction || "")}</span></div>
        <div class="kv"><span>旬首空亡</span><span>旬首${escapeHtml(r.xun?.head || "")}，空亡${escapeHtml((r.xun?.kong || []).join(""))}</span></div>
        <div class="kv"><span>旺相休囚</span><span class="lr-states">${stateChips}</span></div>
      </div>
      <div class="paper-card info-card">
        <h3>课体释义</h3>
        <div class="kv"><span>课体</span><span>${escapeHtml(k.name || "")}${extras.length ? "，兼" + extras.map((e) => escapeHtml(e.name)).join("、") : ""}</span></div>
        <div class="kv"><span>取法</span><span>${escapeHtml(k.rule || "")}</span></div>
        <p class="lr-keti-text">${escapeHtml(cleanText(k.text || ""))}</p>
        ${extras.map((e) => `<div class="lr-extra"><b>${escapeHtml(e.name)}</b>${escapeHtml(cleanText(e.text || ""))}</div>`).join("")}
      </div>
    </div>

    ${(ysItems || mingHtml) ? `
    <div class="info-grid">
      ${ysItems ? `<div class="paper-card info-card">
        <h3>类神与用神</h3>
        <div class="kv"><span>所问</span><span>${escapeHtml(ys.topic || "")}，${escapeHtml(cleanText(ys.desc || ""))}</span></div>
        ${ysItems}
      </div>` : ""}
      ${mingHtml ? `<div class="paper-card info-card">
        <h3>本命与行年</h3>
        ${mingHtml}
      </div>` : ""}
    </div>` : ""}

    ${renderSections(r.sections)}
  `;
}

const ZW_POS = {
  5: [1, 1], 6: [1, 2], 7: [1, 3], 8: [1, 4],
  4: [2, 1], 9: [2, 4],
  3: [3, 1], 10: [3, 4],
  2: [4, 1], 1: [4, 2], 0: [4, 3], 11: [4, 4],
};
const ZW_HUA_CLS = { 禄: "lu", 权: "quan", 科: "ke", 忌: "ji" };
const ZW_LEVEL_CLS = { excellent: "jade", good: "gold", neutral: "", caution: "red" };

function zwStarTag(s, extra = "") {
  const hua = s.sihua ? `<i class="zw-hua hua-${ZW_HUA_CLS[s.sihua] || ""}">${escapeHtml(s.sihua)}</i>` : "";
  const br = s.brightness ? `<small>${escapeHtml(s.brightness)}</small>` : "";
  return `<span class="zw-star ${extra}">${escapeHtml(s.name)}${br}${hua}</span>`;
}

function renderZiweiVisual(r) {
  const palaces = r.palaces || [];
  const byBranch = {};
  palaces.forEach((p) => { byBranch[p.branch_idx] = p; });
  const curDx = r.current_daxian;
  const cells = Object.entries(ZW_POS).map(([br, pos]) => {
    const p = byBranch[Number(br)];
    if (!p) return "";
    const dx = p.da_xian;
    const isCur = !!(curDx && dx && curDx.order === dx.order);
    const major = (p.major || []).map((s) => zwStarTag(s, "major")).join("");
    const lucky = (p.lucky || []).map((s) => zwStarTag(s, "lucky")).join("");
    const sha = (p.sha || []).map((s) => zwStarTag(s, "sha")).join("");
    const misc = (p.misc || []).map((s) => escapeHtml(s.name)).join(" ");
    return `<div class="zw-cell ${p.is_ming ? "ming" : ""} ${p.is_shen ? "shen" : ""} ${isCur ? "current-dx" : ""}" style="grid-row:${pos[0]};grid-column:${pos[1]}">
      <div class="zw-cell-head">
        <span class="zw-pname">${escapeHtml(p.name)}</span>
        <span class="zw-tags">${p.is_ming ? '<b class="zt ming">命</b>' : ""}${p.is_shen ? '<b class="zt shen">身</b>' : ""}</span>
      </div>
      <div class="zw-stars">${major}${lucky}${sha}</div>
      ${misc ? `<div class="zw-misc">${misc}</div>` : ""}
      <div class="zw-cell-foot">
        <span class="zw-gz">${escapeHtml(p.stem)}${escapeHtml(p.branch)}</span>
        ${dx ? `<span class="zw-dxrange">${r.pet ? escapeHtml(dx.start_at.slice(0, 10)) + "起" : `${dx.start_age}至${dx.end_age}`}</span>` : ""}
      </div>
    </div>`;
  }).join("");

  if (r.pet) return renderPet(r, { cells }, renderSections);
  const sihuaChips = (r.sihua || []).map((h) => `<span class="zw-hua-chip hua-${ZW_HUA_CLS[h.hua] || ""}">化${escapeHtml(h.hua)} ${escapeHtml(h.star)} ${escapeHtml(h.palace)}</span>`).join("");
  const center = `<div class="zw-center" style="grid-row:2 / span 2;grid-column:2 / span 2">
    <div class="zw-center-head">
      <b>${escapeHtml(r.name)}</b>
      <span>${escapeHtml(r.yinyang)} · ${escapeHtml(r.wuxing_ju?.name || "")}</span>
    </div>
    <div class="zw-center-grid">
      <div><small>命宫</small><b>${escapeHtml(r.ming_gong || "")}</b></div>
      <div><small>身宫</small><b>${escapeHtml(r.shen_gong || "")}</b></div>
      <div><small>命主</small><b>${escapeHtml(r.ming_zhu || "")}</b></div>
      <div><small>身主</small><b>${escapeHtml(r.shen_zhu || "")}</b></div>
      <div><small>紫微</small><b>${escapeHtml(r.ziwei_branch || "")}</b></div>
      <div><small>天府</small><b>${escapeHtml(r.tianfu_branch || "")}</b></div>
    </div>
    <div class="zw-center-sihua">${sihuaChips}</div>
    <div class="zw-center-foot">${escapeHtml(r.lunar?.text || "")} ${escapeHtml(r.birth?.hour_name || "")}<br>
      当前虚岁 ${r.current_age ?? ""} · ${curDx ? escapeHtml(curDx.palace) + "大限" : "未入大限"}</div>
  </div>`;

  const dxItems = (r.da_xian || []).map((d) => `
    <div class="zw-dx-item ${curDx && curDx.order === d.order ? "current" : ""}">
      <b>${d.start_age}-${d.end_age}岁</b>
      <span>${escapeHtml(d.palace)} ${escapeHtml(d.branch)}</span>
      <small>第${d.order + 1}限</small>
    </div>`).join("");

  const huaRows = (r.sihua || []).map((h) => `
    <div class="kv"><span><i class="zw-hua-dot hua-${ZW_HUA_CLS[h.hua] || ""}"></i>化${escapeHtml(h.hua)}</span>
    <span>${escapeHtml(h.star)}落${escapeHtml(h.palace)} ${escapeHtml(h.branch)}位</span></div>`).join("");

  const ln = r.liunian || {};
  const lnHua = (ln.sihua || []).map((h) => `<span class="chip">化${escapeHtml(h.hua)} ${escapeHtml(h.star)}</span>`).join("");

  const patternsHtml = (r.patterns || []).length ? `
    <div class="paper-card info-card zw-patterns">
      <h3>格局辨识</h3>
      ${r.patterns.map((p) => {
        const cond = p.conditions || {};
        const block = (label, list, cls) => (list || []).length
          ? `<div class="zw-cond ${cls}"><span>${label}</span>${list.map((x) => escapeHtml(x)).join("；")}</div>` : "";
        return `<div class="zw-pattern">
          <div class="zw-pattern-head">
            <b>${escapeHtml(p.name)}</b>
            <span class="chip ${ZW_LEVEL_CLS[p.level] || ""}">${escapeHtml(p.level_label || "")}</span>
            <span class="src">${escapeHtml(p.source || "")}</span>
          </div>
          <p>${escapeHtml(p.description || "")}</p>
          ${block("成立", cond.required, "ok")}
          ${block("加分", cond.bonus, "bonus")}
          ${block("破格", cond.breaking, "break")}
        </div>`;
      }).join("")}
    </div>` : "";

  return `
    <div class="paper-card result-hero">
      <div class="rh-main">
        <h2>${escapeHtml(r.name)} 紫微斗数命盘</h2>
        <p>${escapeHtml(r.gender)}命，${escapeHtml(r.yinyang)}，${escapeHtml(r.birth?.solar || "")}，${escapeHtml(r.lunar?.text || "")}，${escapeHtml(r.birth?.hour_name || "")}。${escapeHtml(r.summary || "")}</p>
      </div>
      <div class="result-stamp">${escapeHtml(r.wuxing_ju?.name || "命盘")}<small>五行局</small></div>
    </div>

    <div class="paper-card zw-board-card">
      <div class="zw-board-scroll">
        <div class="zw-board">${cells}${center}</div>
      </div>
    </div>

    <div class="info-grid">
      <div class="paper-card info-card">
        <h3>命盘要素</h3>
        <div class="kv"><span>公历</span><span>${escapeHtml(r.birth?.solar || "")} ${escapeHtml(r.birth?.hour_name || "")}</span></div>
        <div class="kv"><span>农历</span><span>${escapeHtml(r.lunar?.text || "")}</span></div>
        <div class="kv"><span>命宫身宫</span><span>命宫${escapeHtml(r.ming_branch_name || "")}，身宫${escapeHtml(r.shen_branch_name || "")}</span></div>
        <div class="kv"><span>五行局</span><span>${escapeHtml(r.wuxing_ju?.name || "")}，大限${escapeHtml(r.direction || "")}</span></div>
        <div class="kv"><span>命主身主</span><span>命主${escapeHtml(r.ming_zhu || "")}，身主${escapeHtml(r.shen_zhu || "")}</span></div>
        <div class="kv"><span>紫微天府</span><span>紫微在${escapeHtml(r.ziwei_branch || "")}，天府在${escapeHtml(r.tianfu_branch || "")}</span></div>
        <div class="kv"><span>当前大限</span><span>${curDx ? `${curDx.start_age}至${curDx.end_age}岁，${escapeHtml(curDx.palace)}${escapeHtml(curDx.branch)}位` : "未入大限"}</span></div>
        <div class="kv"><span>流年</span><span>${ln.year || ""}年 ${escapeHtml(ln.gz || "")}，流年命宫在${escapeHtml(ln.ming_palace || "")}${escapeHtml(ln.ming_branch || "")}位</span></div>
      </div>
      <div class="paper-card info-card">
        <h3>生年四化</h3>
        ${huaRows || '<div class="kv"><span>四化</span><span>无</span></div>'}
        ${ln.stars ? '<div class="kv"><span>流曜</span><span>' + escapeHtml(Object.entries(ln.stars).map(([star, b]) => star + "在" + b).join("、")) + '</span></div>' : ""}
        ${r.current_xiaoxian ? '<div class="kv"><span>小限</span><span>' + escapeHtml(r.current_xiaoxian.branch + r.current_xiaoxian.palace) + '</span></div>' : ""}
        ${lnHua ? `<div class="kv"><span>流年四化</span><span class="tag-row" style="margin:0">${lnHua}</span></div>` : ""}
      </div>
    </div>

    <div class="paper-card info-card">
      <h3>大限排布</h3>
      <div class="zw-dx-strip">${dxItems}</div>
    </div>

    ${patternsHtml}
    ${renderSections(r.sections)}
  `;
}

const QM_POS = {
  4: [1, 1], 9: [1, 2], 2: [1, 3],
  3: [2, 1], 7: [2, 3],
  8: [3, 1], 1: [3, 2], 6: [3, 3],
};
const QM_KIND_CLS = { 吉: "jade", 凶: "red", 中: "" };
const QM_LEVEL_CLS = { great: "jade", good: "gold", bad: "red", caution: "red" };

function renderQimenVisual(r) {
  const palaces = r.palaces || [];
  const byGong = {};
  palaces.forEach((p) => { byGong[p.gong] = p; });
  const centerPalace = byGong[5] || {};
  const cells = Object.entries(QM_POS).map(([gong, pos]) => {
    const p = byGong[Number(gong)];
    if (!p) return "";
    const scoreCls = p.score >= 3 ? "good" : (p.score <= -2 ? "bad" : "");
    const tags = [];
    (p.flags || []).forEach((f) => tags.push(`<span class="qm-tag flag">${escapeHtml(f)}</span>`));
    (p.pattern_names || []).slice(0, 4).forEach((n) => tags.push(`<span class="qm-tag">${escapeHtml(n)}</span>`));
    return `<div class="qm-cell ${scoreCls} ${p.kong ? "kong" : ""}" style="grid-row:${pos[0]};grid-column:${pos[1]}">
      <div class="qm-cell-head">
        <span class="qm-god">${escapeHtml(p.god || "")}</span>
        <span class="qm-gname">${escapeHtml(p.name)}<small>${escapeHtml(p.direction || "")}方</small></span>
      </div>
      <div class="qm-star-row">
        <b class="qm-star">${escapeHtml((p.stars || [p.star]).filter(Boolean).join(" "))}</b>
        <span class="qm-state">${escapeHtml(p.star_state || "")}${p.star_luck ? "·" + escapeHtml(p.star_luck) : ""}</span>
      </div>
      <div class="qm-gan-row">
        <span class="qm-tgan">天盘<b>${escapeHtml((p.tian_gan || []).join(" ") || "无")}</b></span>
        <span class="qm-dgan">地盘<b>${escapeHtml(p.di_gan || "")}</b></span>
      </div>
      <div class="qm-gate-row">
        <span class="qm-gate luck-${escapeHtml(p.gate_luck || "中")}">${escapeHtml(p.gate || "")}</span>
        ${p.gate_wang ? '<span class="qm-mark wang">旺</span>' : ""}
        ${p.kong ? '<span class="qm-mark kong">空</span>' : ""}
        ${p.horse ? '<span class="qm-mark horse">马</span>' : ""}
        <span class="qm-score">${p.score > 0 ? "+" : ""}${p.score}</span>
      </div>
      <div class="qm-tags">${tags.join("")}</div>
    </div>`;
  }).join("");

  const ju = r.ju || {};
  const solar = r.solar || {};
  const xun = r.xun || {};
  const zhifu = r.zhifu || {};
  const zhishi = r.zhishi || {};
  const fortune = r.fortune || {};
  const center = `<div class="qm-center" style="grid-row:2;grid-column:2">
    <div class="qm-center-head">
      <b>${escapeHtml(ju.label || "")}</b>
      <span>${escapeHtml(ju.method_label || "")} · ${escapeHtml(ju.yuan || "")}</span>
    </div>
    <div class="qm-center-grid">
      <div><small>值符</small><b>${escapeHtml(zhifu.star || "")}</b><em>落${escapeHtml(zhifu.landed_name || "")}</em></div>
      <div><small>值使</small><b>${escapeHtml(zhishi.gate || "")}</b><em>落${escapeHtml(zhishi.landed_name || "")}</em></div>
      <div><small>旬首</small><b>${escapeHtml(xun.head || "")}</b><em>遁${escapeHtml(xun.yi || "")}</em></div>
      <div><small>空亡</small><b>${escapeHtml((xun.kong || []).join(""))}</b><em>日空${escapeHtml((xun.day_kong || []).join(""))}</em></div>
      <div><small>驿马</small><b>${escapeHtml(r.horse?.branch || "")}</b><em>${escapeHtml(r.horse?.name || "")}</em></div>
      <div><small>节气</small><b>${escapeHtml(solar.term || "")}</b><em>${escapeHtml(ju.status || "")}</em></div>
    </div>
    <div class="qm-center-foot">
      <span>中五宫属土 地盘<b>${escapeHtml(centerPalace.di_gan || "")}</b> 天禽寄坤二</span>
      <span>${escapeHtml(solar.wang_gate || "")}当令 · 局评${escapeHtml(fortune.label || "")} ${fortune.score ?? ""}</span>
    </div>
  </div>`;

  const patternHtml = (r.patterns || []).length ? `
    <div class="paper-card info-card qm-patterns">
      <h3>格局辨识</h3>
      ${r.patterns.map((p) => `<div class="qm-pattern">
        <div class="qm-pattern-head">
          <span class="chip ${QM_LEVEL_CLS[p.level] || ""}">${escapeHtml(p.kind)}格</span>
          <b>${escapeHtml(p.name)}</b>
          <span class="qm-ppal">${escapeHtml(p.palace || "")}</span>
          <span class="src">${escapeHtml(p.source || "")}</span>
        </div>
        <p>${escapeHtml(p.text || "")}</p>
      </div>`).join("")}
    </div>` : "";

  const ys = r.yongshen || {};
  const ysItems = (ys.palaces || []).map((x) => {
    const reasons = (x.reasons || []).length ? `，取用${x.reasons.join("、")}` : "";
    const summary = x.summary || `${x.name} ${x.direction || ""}方 门${x.gate || ""} 星${x.star || ""} 神${x.god || ""}，评分${x.score}`;
    return `<div class="qm-ys-item"><b>${escapeHtml(x.name || "")}${escapeHtml(x.direction || "")}方</b><span>${escapeHtml(summary)}${escapeHtml(reasons)}</span></div>`;
  }).join("");
  const luckyChips = (r.lucky || []).map((p) => `<span class="chip gold">${escapeHtml(p.name)} ${escapeHtml(p.direction)}方 ${escapeHtml(p.gate)}</span>`).join("");
  const bm = r.benming;
  const dir = r.direction;
  const bmDirCard = (bm || dir || r.waijing) ? `
    <div class="paper-card info-card">
      <h3>本命与方位</h3>
      ${bm ? `<div class="kv"><span>本命年干</span><span>${escapeHtml(bm.gan || "")}落${escapeHtml(bm.name || "")}，门${escapeHtml(bm.gate || "")} 星${escapeHtml(bm.star || "")} 神${escapeHtml(bm.god || "")}，宫评${bm.score ?? ""}${bm.relation ? "，" + escapeHtml(bm.relation) : ""}${bm.yongshen_relation ? "，" + escapeHtml(bm.yongshen_relation) : ""}</span></div>` : ""}
      ${dir ? `<div class="kv"><span>方位参看</span><span>${escapeHtml(dir.text || "")}属${escapeHtml(dir.name || "")}${dir.is_center ? "，中五宫无门无星，寄坤二宫参看" : `，门${escapeHtml(dir.gate || "")} 星${escapeHtml(dir.star || "")} 神${escapeHtml(dir.god || "")}，宫评${dir.score ?? ""}`}${dir.yongshen_relation ? "，" + escapeHtml(dir.yongshen_relation) : ""}</span></div>` : ""}
      ${r.waijing ? `<div class="kv"><span>外应</span><span>${escapeHtml(r.waijing)}</span></div>` : ""}
    </div>` : "";

  return `
    <div class="paper-card result-hero">
      <div class="rh-main">
        <h2>奇门遁甲九宫局</h2>
        <p>${escapeHtml(r.datetime || "")}起局，${escapeHtml(r.question || "未填写占问事项")}。${escapeHtml(r.summary || "")}</p>
      </div>
      <div class="result-stamp">${escapeHtml(fortune.label || "局评")}<small>局评</small></div>
    </div>

    <div class="paper-card qm-board-card">
      <div class="qm-board-scroll">
        <div class="qm-board">${cells}${center}</div>
      </div>
    </div>

    <div class="info-grid">
      <div class="paper-card info-card">
        <h3>起局要素</h3>
        <div class="kv"><span>起局时间</span><span>${escapeHtml(r.datetime || "")}</span></div>
        <div class="kv"><span>四柱</span><span>${escapeHtml(["year", "month", "day", "hour"].map((k) => r.pillars?.[k]?.gz || "").join(" "))}</span></div>
        <div class="kv"><span>占时</span><span>${escapeHtml(r.pillars?.hour?.gz || "")}时${r.hour_source ? "，" + escapeHtml(r.hour_source) : ""}</span></div>
        <div class="kv"><span>节气月建</span><span>${escapeHtml(solar.term || "")} ${escapeHtml(solar.term_time || "")}，${escapeHtml(solar.month_gz || "")}月</span></div>
        <div class="kv"><span>定局</span><span>${escapeHtml(ju.method_label || "")} ${escapeHtml(ju.label || "")}，${escapeHtml(ju.yuan || "")}，${escapeHtml(ju.status || "")}</span></div>
        <div class="kv"><span>符头</span><span>${escapeHtml(ju.futou_gz || "")}，${escapeHtml(ju.futou || "")}</span></div>
        <div class="kv"><span>值符值使</span><span>值符${escapeHtml(zhifu.star || "")}落${escapeHtml(zhifu.landed_name || "")}，值使${escapeHtml(zhishi.gate || "")}落${escapeHtml(zhishi.landed_name || "")}</span></div>
        <div class="kv"><span>旬首空亡</span><span>${escapeHtml(xun.head || "")}遁${escapeHtml(xun.yi || "")}，空亡${escapeHtml((xun.kong || []).join(""))}</span></div>
        <div class="kv"><span>驿马旺门</span><span>驿马在${escapeHtml(r.horse?.name || "")}，${escapeHtml(solar.wang_gate || "")}当令</span></div>
      </div>
      <div class="paper-card info-card">
        <h3>用神与吉方</h3>
        <div class="kv"><span>取用</span><span>${escapeHtml(ys.topic || "")}，${escapeHtml(ys.desc || "")}</span></div>
        ${ysItems || '<div class="kv"><span>用神</span><span>未见明显取用宫位</span></div>'}
        ${luckyChips ? `<div class="qm-lucky"><small>三吉门可用之方</small><div class="tag-row">${luckyChips}</div></div>` : ""}
      </div>
    </div>

    ${bmDirCard}
    ${patternHtml}
    ${renderSections(r.sections)}
  `;
}

export function renderResult(result, options = {}) {
  if (!result) return "";
  const tech = result.technique;
  let visual = "";
  if (tech === "bazi") visual = renderBaziVisual(result);
  else if (tech === "meihua") visual = renderMeihuaVisual(result);
  else if (tech === "liuyao") visual = renderLiuyaoVisual(result);
  else if (tech === "xingming") visual = renderXingmingVisual(result);
  else if (tech === "hepan") visual = renderHepanVisual(result);
  else if (tech === "daliuren") visual = renderDaliurenVisual(result);
  else if (tech === "ziwei") visual = renderZiweiVisual(result);
  else if (tech === "qimen") visual = renderQimenVisual(result);
  return `${visual}${renderAiPanel(options.readingId, options.aiText || "", !!options.configured)}`;
}

export function renderRecordDetail(reading, configured = false) {
  return renderResult(reading.result, { readingId: reading.id, aiText: reading.ai_text, configured });
}

export function techIcon(tech) {
  return (TECH_META[tech] || {}).icon || "bagua";
}

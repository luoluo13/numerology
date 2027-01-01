import { escapeHtml as esc, icon } from "./ui.js";

const drafts = { cat: {}, dog: {} };
let subject = "human";

function petForm(tech, species) {
  const dog = species === "dog";
  const d = drafts[species];
  return `<form id="pet-form" class="pet-form">
    <div class="row">
      <div class="field">
        <label for="pet-name">名字</label>
        <input class="input" id="pet-name" name="petName" placeholder="${dog ? "例如 豆包" : "例如 糯米"}" maxlength="60" value="${esc(d.petName)}">
      </div>
      <div class="field">
        <label>性别</label>
        <div class="pet-choices">${["公","母"].map(sex => `
          <label><input type="radio" name="sex" value="${sex}" required ${d.sex === sex ? "checked" : ""}><span>${sex}</span></label>`).join("")}
        </div>
      </div>
    </div>
    <div class="row">
      <div class="field"><label for="pet-birth">出生日期</label>
        <input type="date" id="pet-birth" name="birth" class="input" required min="1900-01-01" max="2100-12-31" value="${esc(d.birth)}">
      </div>
      <div class="field"><label for="pet-time">出生时刻</label>
        <input type="time" id="pet-time" name="time" class="input" required value="${esc(d.time)}">
      </div>
    </div>
    <div class="field"><label for="pet-pace">${tech === "bazi" ? "大运" : "大限"}节奏</label>
      <select id="pet-pace" name="pace" class="select">
        <option value="annual">${tech === "bazi" ? "一年一运" : "一年一限"}</option>
        <option value="growth">按成长换算</option>
      </select>
    </div>
    ${dog ? `<div class="field" id="pet-size-field" hidden>
      <label for="pet-size">成年体型</label>
      <select id="pet-size" name="size" class="select" required disabled>
        <option value="">请选择</option>
        <option value="small">小型犬　9.07 kg 及以下</option>
        <option value="medium">中型犬　超过 9.07 至 22.7 kg</option>
        <option value="large">大型犬　超过 22.7 至 40.8 kg</option>
        <option value="giant">巨型犬　超过 40.8 kg</option>
      </select></div>` : ""}
    <div class="field">
      <label for="pet-as-of">推演时间</label>
      <input class="input" id="pet-as-of" type="datetime-local" name="asOf" step="1"
        min="1900-01-01T00:00" max="2100-12-31T23:59:59" value="${esc(d.asOf)}">
    </div>
    <div class="row pet-observation">
      <div class="field">
        <label for="pet-focus">关注事项</label>
        <select id="pet-focus" class="select" name="focus">
          <option value="bond">相处互动</option><option value="home">环境适应</option>
          <option value="play">玩耍训练</option><option value="travel">外出适应</option>
        </select>
      </div>
      <div class="field">
        <label for="pet-reaction">遇到新事物时</label>
        <select id="pet-reaction" class="select" name="reaction">
          <option value="unknown">未观察</option><option value="approach">主动探索</option>
          <option value="watch">先看再靠近</option><option value="retreat">后退躲避</option>
        </select>
      </div>
    </div>
    <label class="pet-multi"><input type="checkbox" id="pet-multi" name="multi" ${d.multi ? "checked" : ""}>与其他宠物同住</label>
    <div class="form-actions">
      <button class="btn btn-primary" id="pet-submit">${icon(tech === "bazi" ? "bagua" : "star")}${tech === "bazi" ? "排定命盘" : "安星排盘"}</button>
    </div>
  </form>`;
}

function setupForm(container, tech, species, submit) {
  container.innerHTML = petForm(tech, species);
  const form = container.querySelector("form");
  const inputs = form.elements;
  const draft = drafts[species];
  inputs.pace.value = draft.pace || "annual";
  inputs.focus.value = draft.focus || "bond";
  inputs.reaction.value = draft.reaction || "unknown";
  if (inputs.size) inputs.size.value = draft.size || "";
  const beijingNow = () => new Date(Date.now() + 8 * 3600_000).toISOString().slice(0, 19);
  if (!draft.fixedTime) inputs.asOf.value = beijingNow();
  function syncSize() {
    if (!inputs.size) return;
    inputs.size.disabled = inputs.pace.value !== "growth";
    container.querySelector("#pet-size-field").hidden = inputs.size.disabled;
  }
  syncSize();
  const remember = event => {
    if (event?.target === inputs.asOf) draft.fixedTime = !!inputs.asOf.value;
    syncSize();
    Object.assign(draft, Object.fromEntries(new FormData(form)), { multi: inputs.multi.checked });
  };
  form.addEventListener("input", remember);
  form.addEventListener("change", remember);
  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (!draft.fixedTime) inputs.asOf.value = beijingNow();
    remember();
    const pet = { species, sex: draft.sex, pace: draft.pace, focus: draft.focus,
      reaction: draft.reaction, multi: draft.multi };
    if (species === "dog" && pet.pace === "growth") pet.size = draft.size;
    const payload = { name: draft.petName.trim(), birth_datetime: draft.birth + " " + draft.time, pet };
    if (draft.asOf) payload.as_of = draft.asOf;
    await submit(tech, payload, null);
  });
}

export function mountSubjects(box, tech, useProfile, submit, resetResult) {
  if (useProfile) subject = "human";
  const heading = box.querySelector("h2");
  const person = document.createElement("div");
  while (heading.nextSibling) person.append(heading.nextSibling);
  const pets = document.createElement("div");
  const tabs = document.createElement("div");
  tabs.className = "segmented pet-tabs";
  tabs.setAttribute("role", "group");
  tabs.setAttribute("aria-label", "排盘对象");
  tabs.innerHTML = [["human", "人"], ["cat", "猫"], ["dog", "狗"]].map(([id, label]) =>
    `<button type="button" data-subject="${id}">${label}</button>`).join("");
  box.append(tabs, person, pets);
  function select(next) {
    subject = next;
    for (const b of tabs.children) {
      const active = b.dataset.subject === next;
      b.classList.toggle("active", active);
      b.setAttribute("aria-pressed", String(active));
    }
    person.hidden = next !== "human";
    pets.replaceChildren();
    if (person.hidden) setupForm(pets, tech, next, submit);
  }
  tabs.addEventListener("click", event => {
    const next = event.target.closest("button")?.dataset.subject;
    if (!next || next === subject || box.querySelector(".form-actions button:disabled")) return;
    select(next);
    resetResult();
  });
  select(subject);
}

const kv = (key, value) => `<div class="kv"><span>${esc(key)}</span><span>${esc(value)}</span></div>`;

function timeline(r) {
  const bz = !!r.luck;
  const periods = bz ? r.luck.cycles : r.da_xian;
  const current = bz ? r.luck.current_cycle : r.current_daxian;
  const label = bz ? "大运" : "大限";
  const first = bz ? r.luck.start_at : r.first_limit_at;
  const active = current ? (bz ? current.gz + "运" : current.palace + "大限") :
    (bz ? "尚未起运" : "童限在" + r.child_limit);
  const next = current?.end_at || first;
  return `<div class="paper-card info-card pet-periods">
    <h3>${label}排布</h3>
    <div class="pet-now"><strong>${esc(active)}</strong><span>${esc(r.luck?.direction || r.direction)}　${esc(r.pet.pace_label)}</span></div>
    ${kv(current ? (bz ? "下次交运" : "下次交限") : (bz ? "起运时间" : "起限时间"), next)}
    ${current && current.start_at !== first ? kv(bz ? "首运起于" : "首限起于", first) : ""}
    <div class="pet-track">${periods.map(c => `
      <div class="pet-period ${c.active ? "active" : ""}" ${c.active ? 'aria-current="true"' : ""}>
        <small>第${esc(bz ? c.index : c.order + 1)}${bz ? "运" : "限"}　${esc(bz ? c.ten_god : c.branch)}</small>
        <b>${esc(bz ? c.gz : c.palace)}</b>
        <time datetime="${esc(c.start_at.replace(" ", "T"))}" title="${esc(c.start_at)}">${esc(c.start_at.slice(0,10))} 起</time>
      </div>`).join("")}</div>
  </div>`;
}

function fourPillars(r, { pillarsHtml, meters }) {
  const f = r.favorable;
  const flow = r.current_year;
  return `<div class="paper-card pillars">${pillarsHtml}</div>
    <div class="info-grid">
      <div class="paper-card info-card">
        <h3>五行与旺衰</h3>
        ${kv("日主", r.day_master.stem + r.day_master.element + "　" + r.strength.level)}
        ${meters}
      </div>
      <div class="paper-card info-card">
        <h3>取用与流年</h3>
        ${kv("主用", f.primary.join("、"))}
        ${f.secondary.length ? kv("次用", f.secondary.join("、")) : ""}
        ${f.tiaohou_stems.length ? kv("调候", f.tiaohou_stems.join("、")) : ""}
        ${f.avoid.length ? kv("忌", f.avoid.join("、")) : ""}
        ${kv("流年", flow.year + "年 " + flow.gz + "　" + flow.ten_god)}
        ${r.shensha.length ? kv("神煞", r.shensha.map(s => s.position + s.name).join("、")) : ""}
      </div>
    </div>`;
}

function purpleStar(r, { cells }) {
  const ln = r.liunian;
  const hua = rows => rows.map(h => kv(h.star + "化" + h.hua, h.palace + " " + h.branch)).join("");
  return `<div class="paper-card zw-board-card">
      <div class="zw-board-scroll"><div class="zw-board">${cells}
        <div class="zw-center" style="grid-row:2 / span 2;grid-column:2 / span 2">
          <div class="zw-center-head"><b>${esc(r.name)}</b><span>${esc(r.yinyang)} · ${esc(r.wuxing_ju.name)}</span></div>
          <div class="zw-center-grid">${[["命宫",r.ming_gong],["身宫",r.shen_gong],["命主",r.ming_zhu],
            ["身主",r.shen_zhu],["紫微",r.ziwei_branch],["天府",r.tianfu_branch]].map(([k,v]) =>
              `<div><small>${esc(k)}</small><b>${esc(v)}</b></div>`).join("")}</div>
          <div class="zw-center-foot">${esc(r.lunar.text)} ${esc(r.birth.hour_name)}<br>
            ${esc(r.pet.age)} · ${esc(r.current_daxian ? r.current_daxian.palace + "大限" : "童限在" + r.child_limit)}</div>
        </div>
      </div></div>
    </div>
    <div class="info-grid">
      <div class="paper-card info-card"><h3>本命四化</h3>${hua(r.sihua)}
        ${r.current_xiaoxian ? kv("小限",r.current_xiaoxian.palace + " " + r.current_xiaoxian.branch) : ""}
      </div>
      <div class="paper-card info-card"><h3>${esc(ln.gz)}年四化</h3>${hua(ln.sihua)}
        ${kv("流年命宫",ln.ming_palace + " " + ln.ming_branch)}
        ${kv("流曜",Object.entries(ln.stars).map(([s,b]) => s + "在" + b).join("、"))}
      </div>
    </div>
    ${r.patterns.length ? `<details class="paper-card info-card pet-patterns">
      <summary>格局与星位</summary>
      ${r.patterns.map(p => kv([p.name, p.level_label].filter(Boolean).join("　"), [
        p.required.join("，"),
        p.bonus?.length ? "助力有" + p.bonus.join("、") : "",
        p.breaking?.length ? "制约有" + p.breaking.join("、") : ""
      ].filter(Boolean).join("。"))).join("")}
    </details>` : ""}`;
}

export function renderPet(r, fragments, renderSections) {
  const pet = r.pet;
  const bz = r.technique === "bazi";
  const name = bz ? "八字命盘" : "紫微命盘";
  const identity = pet.sex + pet.label + (pet.size_label ? " · " + pet.size_label : "");
  return `<div class="paper-card result-hero">
      <div class="rh-main">
        <h2>${esc(r.name)} ${name}</h2>
        <p>${esc(identity)}　${esc(r.birth.text)}生<br>${esc(r.summary)}</p>
        <p>推演时间　${esc(pet.as_of)}</p>
      </div>
      <div class="result-stamp">${esc(bz ? r.day_master.stem + r.day_master.element : r.wuxing_ju.name)}<small>${bz ? "日主" : "五行局"}</small></div>
    </div>
    ${bz ? fourPillars(r, fragments) : purpleStar(r, fragments)}
    ${timeline(r)}
    ${renderSections(r.sections)}`;
}

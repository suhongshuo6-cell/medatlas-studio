"use strict";
const $ = (id) => document.getElementById(id);
const labels = {
  instagram: "Instagram",
  linkedin: "LinkedIn",
  facebook: "Facebook",
};
const markets = { SG: "新加坡", US: "美国" };
const statuses = { pending: "待审核", approved: "已批准", rejected: "已退回" };
const modes = {
  local: "离线模板",
  ondevice: "本机 AI · 标题与开场",
  model: "模型生成",
  translation: "中文原稿翻译",
};
const keys = [
  "institution",
  "institutionEn",
  "topic",
  "market",
  "goal",
  "landingUrl",
];
const state = {
  brief: {},
  facts: [],
  channels: Object.keys(labels),
  mode: "local",
  config: "brief",
  active: "instagram",
  editing: false,
  run: null,
  edits: {},
  runs: [],
  ready: false,
  busy: false,
  historySeq: 0,
  sampleRun: null,
  sampleLoaded: false,
  editSessions: new Map(),
};
const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const icon = (n) =>
  '<svg class="icon" aria-hidden="true"><use href="#i-' + n + '"/></svg>';
const clone = (data) => JSON.parse(JSON.stringify(data));
const isDirty = (channel) => !!state.edits[channel];
let noticeTimer;
function notify(message, error = false) {
  clearTimeout(noticeTimer);
  const n = $("notice");
  n.classList.toggle("error", error);
  n.hidden = false;
  n.textContent = message;
  noticeTimer = setTimeout(() => (n.hidden = true), error ? 9000 : 3500);
}
async function api(path, payload) {
  const opts = payload
    ? {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }
    : {};
  const res = await fetch(path, opts);
  let data;
  try {
    data = await res.json();
  } catch {
    throw Error("服务暂时没有返回有效结果，请重试。");
  }
  if (!res.ok) {
    const error = Error(data.error || "操作未完成，请重试。");
    error.status = res.status;
    throw error;
  }
  return data;
}
const formatDate = (value) => {
  if (!value) return "";
  const d = new Date(value);
  return Number.isNaN(d.valueOf())
    ? ""
    : new Intl.DateTimeFormat("zh-CN", {
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
      }).format(d);
};
function businessInput(snapshot) {
  return JSON.stringify([
    keys.map((k) => snapshot.brief?.[k] ?? ""),
    snapshot.brief?.copyStyle ?? "patient_guide",
    snapshot.brief?.length ?? "standard",
    (snapshot.facts || []).map((f) => [f.id, f.zh, f.en, f.source || ""]),
    (snapshot.channels || []).slice().sort(),
  ]);
}
function syncBanner() {
  const brief = state.brief;
  $("banner-topic").textContent = brief.topic || "未命名选题";
  $("banner-institution").textContent = [brief.institution, brief.institutionEn]
    .filter(Boolean)
    .join("  /  ");
  $("banner-market").textContent = markets[brief.market] || "选择市场";
  $("banner-channels").textContent = state.channels.length + " 个社媒渠道";
  $("sample-tag").textContent =
    brief.institution === state.seed?.brief.institution
      ? "虚构机构示例"
      : "当前简报";
  $("fact-count").textContent = state.facts.length;
  $("channel-count").textContent = "已选 " + state.channels.length;
  const el = $("brief-mismatch");
  const baseline = state.run || state.sampleRun;
  if (el && baseline) {
    el.hidden = businessInput(state) === businessInput(baseline);
    el.textContent =
      state.run?.mode === "translation"
        ? "风格与篇幅仅用于生成新稿。当前导入译稿保留原文篇幅。"
        : state.run
          ? "设置已调整。下方仍是上次生成的版本，重新生成后更新。"
          : "设置已调整。下方是独立样稿，点击「生成渠道草稿」可按新设置撰写。";
  }
}
function syncInputs() {
  for (const k of keys) $(k).value = state.brief[k] || "";
  $("gen-mode").value = state.mode;
  $("runtime-label").textContent = modes[state.mode] || "本地工作区";
  syncEditorial();
  syncBanner();
  $("channels").innerHTML = Object.entries(labels)
    .map(
      ([k, v]) =>
        '<button type="button" class="channel-choice" data-select="' +
        k +
        '" aria-pressed="' +
        state.channels.includes(k) +
        '">' +
        icon(k) +
        v +
        (state.channels.includes(k)
          ? icon("check")
          : '<span class="empty-tick" aria-hidden="true"></span>') +
        "</button>",
    )
    .join("");
}
function drawFacts() {
  $("fact-count").textContent = state.facts.length;
  $("fact-list").innerHTML = state.facts
    .map(
      (f, n) =>
        '<div class="fact-row"><div class="fact-head"><span class="fact-no">' +
        esc(f.id) +
        '</span><button class="icon-button" data-remove="' +
        n +
        '" aria-label="删除事实 ' +
        esc(f.id) +
        '">' +
        icon("x") +
        '</button></div><label>中文事实<textarea data-fact="' +
        n +
        '" data-key="zh" rows="2">' +
        esc(f.zh) +
        '</textarea></label><label>核对后的英文表述<textarea data-fact="' +
        n +
        '" data-key="en" rows="2" lang="en">' +
        esc(f.en) +
        '</textarea></label><label>来源 / 材料版本<input data-fact="' +
        n +
        '" data-key="source" value="' +
        esc(f.source) +
        '" placeholder="如：国际患者服务手册，第 3 页 · 2026 版"></label></div>',
    )
    .join("");
}
function configTab(tab) {
  state.config = tab;
  for (const t of ["brief", "facts"]) {
    $("config-" + t).hidden = t !== tab;
    $("tab-" + t).setAttribute("aria-pressed", String(t === tab));
  }
}
const fieldNames = { title: "英文标题", body: "正文", cta: "行动引导（CTA）" };
function styleLabel(id) {
  return state.seed?.copyStyles?.find((style) => style.id === id)?.label || id;
}
function lengthChoice(id) {
  return state.seed?.lengths?.find((item) => item.id === id);
}
function syncEditorial() {
  const styles = state.seed?.copyStyles || [],
    lengths = state.seed?.lengths || [];
  const styleId = state.brief.copyStyle || "patient_guide";
  const visual =
    styleId === "family"
      ? "family"
      : styleId === "referral"
        ? "referral"
        : "intake";
  const figure = $("clinical-scene"),
    photo = $("clinical-photo");
  if (figure.dataset.scene !== visual) {
    figure.dataset.scene = visual;
    photo.src = "/assets/med-" + visual + ".jpg";
    photo.alt = {
      intake: "国际接诊台的医护人员向来访者介绍流程",
      family: "医护人员与长者和陪同家属一同核对就诊资料",
      referral: "两位医务人员共同核对转诊交接文件",
    }[visual];
  }
  const selectedStyle = styles.find((item) => item.id === styleId);
  const selectedLength = lengthChoice(state.brief.length || "standard");
  $("copyStyle").innerHTML = styles
    .map(
      (style) =>
        '<option value="' +
        esc(style.id) +
        '">' +
        esc(style.label) +
        "</option>",
    )
    .join("");
  $("copyStyle").value = styleId;
  $("copyStyle").disabled = !styles.length;
  $("copy-style-desc").textContent =
    selectedStyle?.description || "当前服务未提供风格设置。";
  $("length-options").innerHTML = lengths
    .map(
      (item) =>
        '<button type="button" data-length="' +
        esc(item.id) +
        '" aria-pressed="' +
        (item.id === selectedLength?.id) +
        '">' +
        esc(item.label) +
        "</button>",
    )
    .join("");
  $("length-desc").textContent = selectedLength
    ? "目标正文 " +
      selectedLength.minWords +
      "–" +
      selectedLength.maxWords +
      " 英文词，标题和 CTA 另计。"
    : "当前服务未提供篇幅设置。";
}
function adjustEditorial(key, value) {
  state.brief[key] = value;
  syncEditorial();
  syncBanner();
}
$("copyStyle").addEventListener("change", (e) =>
  adjustEditorial("copyStyle", e.target.value),
);
$("length-options").onclick = (e) => {
  const btn = e.target.closest("[data-length]");
  if (!btn) return;
  adjustEditorial("length", btn.dataset.length);
  $("length-options")
    .querySelector('[data-length="' + btn.dataset.length + '"]')
    ?.focus();
};
$("jump-brief").onclick = () => {
  configTab("brief");
  $("institution").focus();
  $("brief-heading").scrollIntoView({ block: "start" });
};
function sampleDraft(channel = state.active) {
  return state.sampleRun?.drafts?.find((d) => d.channel === channel);
}
function eligibleSample(run) {
  return (
    run?.brief?.institutionEn === state.seed?.brief?.institutionEn &&
    run.brief.copyStyle === "patient_guide" &&
    run.brief.length === "standard" &&
    ["instagram", "linkedin", "facebook"].every((c) =>
      run.drafts?.some((d) => d.channel === c && d.body?.length > 300),
    )
  );
}
async function loadEditorialSample() {
  try {
    const fixture = await api("/examples/editorial-sample.json");
    if (eligibleSample(fixture)) state.sampleRun = fixture;
  } catch {
    // A local installation can use the same verified demonstration brief from history.
  }
  if (!state.sampleRun) {
    try {
      const history = await api("/api/runs");
      state.sampleRun =
        history.runs.find(
          (r) =>
            eligibleSample(r) &&
            r.brief.topic === state.seed.brief.topic &&
            JSON.stringify(r.facts) === JSON.stringify(state.seed.facts),
        ) || null;
    } catch {}
  }
  state.sampleLoaded = true;
  if (!state.run) output();
  if (state.sampleRun?.runId && state.sampleRun.exampleStored !== false) {
    try {
      const saved = await api(
        "/api/runs/" + encodeURIComponent(state.sampleRun.runId),
      );
      state.sampleStored = saved.runId === state.sampleRun.runId;
      if (state.sampleStored && !state.run) output();
    } catch {} // Bundled examples remain readable in a new local database.
  }
}
function sampleRecordLink() {
  return state.sampleStored
    ? '<a class="sample-record" target="_blank" rel="noopener" title="在新标签页打开样稿记录" href="#run/' +
        encodeURIComponent(state.sampleRun.runId) +
        '">打开对应生成记录 →</a>'
    : "";
}
async function loadReferralExample() {
  try {
    const reference = await api("/examples/referral-sample.json");
    if (!/^[a-f0-9]{32}$/.test(reference.runId)) return;
    const saved = await api("/api/runs/" + encodeURIComponent(reference.runId));
    if (
      saved.runId !== reference.runId ||
      saved.brief?.copyStyle !== "referral" ||
      saved.brief?.length !== "deep"
    )
      return;
    state.referralRecord = saved.runId;
    if (!state.run && state.sampleRun) output();
  } catch {} // A new database need not contain the optional specialty example.
}
function specialtyLink() {
  if (!state.referralRecord) return "";
  return (
    '<div class="sample-tools"><a class="sample-record" target="_blank" rel="noopener" title="在新标签页打开，保留此页简报" href="#run/' +
    encodeURIComponent(state.referralRecord) +
    '">看专科转诊深度实稿 ↗</a></div>'
  );
}
async function sampleBilingual(draft) {
  let pair = draft?.bilingual;
  if (!pair?.zh && state.sampleStored) {
    try {
      pair = await api("/api/bilingual/read", {
        runId: state.sampleRun.runId,
        channel: draft.channel,
        version: draft.version,
      });
      if (pair.en?.body !== draft.body) pair = null;
    } catch {}
  }
  if (pair?.zh)
    return bilingualRows(pair.zh, pair.en || draft, false, "示例英文");
  return '<p class="helper">这份独立样稿未附同版本中文对照。生成当前简报的稿件后，即可查看并编辑对应中文。</p>';
}
function draftMetrics(run, original, copy = original) {
  const current = copy === original;
  const words =
    current && Number.isInteger(original.wordCount)
      ? original.wordCount
      : countEnglishWords(copy.body);
  const chars =
    current && Number.isInteger(original.characterCount)
      ? original.characterCount
      : countPostCharacters(copy);
  const generation = generationLabel(run, original);
  const note =
    original.channel === "instagram" && chars > 2200
      ? "全文超出 2200 字符，请缩短后再用于 Instagram。"
      : current
        ? original.lengthNote
        : "";
  return (
    '<div id="draft-metrics" class="draft-metrics"><strong>' +
    esc(generation) +
    "</strong><span>正文 " +
    words +
    " 英文词 · 全文 " +
    chars +
    " 字符</span>" +
    (note ? "<small>" + esc(note) + "</small>" : "") +
    "</div>"
  );
}
function generationLabel(run, draft = run.drafts?.[0] || {}) {
  if (run.mode === "translation") return "忠实翻译 · 保留原稿篇幅";
  const style = draft.copyStyle || run.brief?.copyStyle;
  const length = draft.length || run.brief?.length;
  return style && length
    ? [styleLabel(style), lengthChoice(length)?.label || length].join(" · ")
    : "旧版生成 · 未记录目标篇幅";
}
function countEnglishWords(text) {
  return (
    String(text || "").match(/[A-Za-z0-9]+(?:['’\-][A-Za-z0-9]+)*/g)?.length ||
    0
  );
}
function countPostCharacters(copy) {
  return Array.from(
    [copy.title, copy.body, copy.cta].filter(Boolean).join("\n\n"),
  ).length;
}

function renderCopyBody(body) {
  return String(body || "")
    .split(/\r?\n\s*\r?\n/)
    .filter(Boolean)
    .map((block) => {
      const lines = block.trim().split(/\r?\n/);
      const [lead, ...rest] = lines;
      const subheading =
        rest.length &&
        lead.length <= 95 &&
        countEnglishWords(lead) <= 15 &&
        !/[.!;:]$/.test(lead) &&
        !/^[-*•]/.test(lead);
      return (
        "<p>" +
        (subheading
          ? "<strong>" + esc(lead) + "</strong><br>" + esc(rest.join("\n"))
          : esc(lines.join("\n"))) +
        "</p>"
      );
    })
    .join("");
}
function postView(draft, institution, sample) {
  const channel = state.active;
  return (
    '<div class="preview-tray"><article class="post-sheet" lang="en"><div class="post-byline"><img alt="" src="/mark.svg"><div class="byline-detail"><b>' +
    esc(institution) +
    "</b><span>" +
    esc(labels[channel]) +
    " · " +
    (sample ? "Editorial sample" : "English draft") +
    "</span></div>" +
    icon(channel) +
    '</div><div class="post-text"><h3>' +
    esc(draft.title) +
    '</h3><div class="body">' +
    renderCopyBody(draft.body) +
    '</div><p class="cta">' +
    esc(draft.cta) +
    "</p></div></article>" +
    (sample
      ? '<p class="preview-foot">' +
        icon("file") +
        "此独立样稿来自示例机构资料。点击「生成渠道草稿」后可查看当前设置的结果。</p>" +
        sampleRecordLink()
      : "") +
    "</div>"
  );
}
function matchedFacts(d) {
  const ids = d.factIds || [];
  return ids
    .map((id) => (state.run.facts || []).find((f) => f.id === id))
    .filter(Boolean);
}
function output() {
  const run = state.run;
  const options = run ? run.drafts.map((d) => d.channel) : Object.keys(labels);
  if (!options.includes(state.active)) state.active = options[0];
  $("out-tabs").innerHTML = options
    .map(
      (k) =>
        '<button data-output="' +
        esc(k) +
        '" aria-pressed="' +
        (state.active === k) +
        '">' +
        icon(k) +
        esc(labels[k] || k) +
        "</button>",
    )
    .join("");
  const d = run?.drafts.find((d) => d.channel === state.active);
  const status = $("output-state");
  status.className = "substatus";
  if (!d) {
    const example = sampleDraft();
    status.textContent = example ? "独立实稿示例" : "示例";
    status.title = example
      ? "生成方式 · " + (modes[state.sampleRun.mode] || state.sampleRun.mode)
      : "";
    $("output-content").innerHTML = example
      ? '<p id="brief-mismatch" class="mismatch" hidden></p>' +
        languageBar() +
        draftMetrics(state.sampleRun, example) +
        specialtyLink() +
        postView(example, state.sampleRun.brief.institutionEn, true)
      : '<p class="state-line">' +
        (state.sampleLoaded
          ? "当前样稿未载入，可直接生成本次英文稿。"
          : "正在读取示例机构的英文稿…") +
        "</p>";
    syncBanner();
    return;
  }
  status.classList.add(d.status);
  status.textContent = isDirty(d.channel)
    ? "有未保存修改"
    : hasZhEdits(run, d)
      ? "中文改稿待应用"
      : statuses[d.status] || d.status;
  const edited = state.edits[d.channel] || d;
  const preview = state.editing
    ? '<div class="draft-editor">' +
      Object.keys(fieldNames)
        .map(
          (key) =>
            "<label>" +
            fieldNames[key] +
            '<textarea data-part="' +
            key +
            '" rows="' +
            (key === "body" ? 7 : 2) +
            '" lang="en">' +
            esc(edited[key]) +
            "</textarea></label>",
        )
        .join("") +
      "</div>"
    : postView(edited, run.brief.institutionEn, false);
  const risk = d.findings || [],
    facts = matchedFacts(d);
  const checked = run.drafts.filter((x) => x.status === "approved").length;
  const chips = risk
    .map(
      (x) =>
        '<li><span class="find-' +
        (x.level === "block" ? "block" : "warn") +
        '">' +
        (x.level === "block" ? "阻断" : "提示") +
        "</span>" +
        esc(x.reason) +
        (x.snippet ? " · “" + esc(x.snippet) + "”" : "") +
        "</li>",
    )
    .join("");
  const details =
    '<details class="review-details" ' +
    (risk.some((r) => r.level === "block") ? "open" : "") +
    "><summary>风险检查 · " +
    risk.length +
    " 项提示</summary>" +
    (risk.length
      ? "<ul>" + chips + "</ul>"
      : '<div class="helper">当前规则未命中风险，仍需由审核人核对事实和措辞。</div>') +
    '</details><details class="review-details"><summary>引用的机构事实 · ' +
    facts.length +
    " 条</summary><ul>" +
    facts
      .map(
        (f) =>
          "<li><b>" +
          esc(f.id) +
          "</b> " +
          esc(f.zh) +
          "<br>" +
          esc(f.en) +
          (f.source ? "<br>来源 · " + esc(f.source) : "") +
          "</li>",
      )
      .join("") +
    "</ul></details>";
  const actions =
    '<div class="output-actions"><button class="outlined" data-action="edit">' +
    icon(state.editing ? "file" : "edit") +
    (state.editing ? "查看排版" : "编辑文案") +
    "</button>" +
    (isDirty(d.channel) || state.editing
      ? '<button class="outlined" data-action="save">保存修订</button>' +
        '<button class="text-button" data-action="undo-edit" ' +
        (isDirty(d.channel) ? "" : "disabled") +
        ">撤销修改</button>"
      : "") +
    '<button class="approve-btn" data-action="approve">' +
    icon("shield") +
    '签名批准</button><button class="outlined" data-action="reject">退回</button></div>';
  const dirtyExport =
    Object.keys(state.edits).length > 0 ||
    run.drafts.some((draft) => hasZhEdits(run, draft));
  const download =
    checked && !dirtyExport
      ? '<a href="/api/runs/' +
        encodeURIComponent(run.runId) +
        '/export" download>' +
        icon("download") +
        "导出批准稿 (" +
        checked +
        ")</a>"
      : "<span>" +
        (dirtyExport ? "保存修改后可导出" : "批准后可导出") +
        "</span>";
  $("output-content").innerHTML =
    '<p id="brief-mismatch" class="mismatch" hidden>设置已调整。下方仍是上次生成的版本，重新生成后更新。</p>' +
    languageBar() +
    draftMetrics(run, d, edited) +
    preview +
    (run.importedSource?.name
      ? '<p class="revision-info">中文来稿 · ' +
        esc(run.importedSource.name) +
        "</p>"
      : "") +
    details +
    (d.review
      ? '<div class="revision-info">最近操作 · ' +
        esc(d.review.reviewer) +
        " " +
        esc(formatDate(d.review.at)) +
        (d.review.note ? " · " + esc(d.review.note) : "") +
        "</div>"
      : "") +
    actions +
    '<div class="run-info"><span>' +
    esc(modes[run.mode] || run.mode) +
    " · " +
    esc(markets[run.brief.market] || run.brief.market) +
    " · " +
    esc(labels[d.channel]) +
    (d.version ? " · v" + esc(d.version) : "") +
    "</span>" +
    download +
    "</div>";
  syncBanner();
}
function lookupOptions(items) {
  if (!items) return [];
  if (Array.isArray(items))
    return items
      .map((item) =>
        typeof item === "string"
          ? item
          : item.zh || item.label || item.value || item.id,
      )
      .filter(Boolean);
  return Object.keys(items);
}
function listOptions(el, items) {
  $(el).innerHTML = lookupOptions(items)
    .map((x) => '<option value="' + esc(x) + '"></option>')
    .join("");
}
function failFocus(tab, selector, message) {
  configTab(tab);
  document.querySelector(selector)?.focus();
  throw Error(message);
}
function validate() {
  for (const k of ["institution", "institutionEn", "topic", "goal"])
    if (!state.brief[k]?.trim())
      failFocus("brief", "#" + k, "请补全机构名称、主题和转化目标。");
  if (state.brief.landingUrl && !/^https:\/\//i.test(state.brief.landingUrl))
    failFocus(
      "brief",
      "#landingUrl",
      "官方咨询页需要使用完整的 https:// 地址。",
    );
  if (!state.channels.length)
    failFocus("brief", "#channels button", "请至少选择一个生成渠道。");
  if (!state.facts.length)
    failFocus("facts", "#add-fact", "请至少添加一条可核对的机构事实。");
  state.facts.forEach((f, n) => {
    for (const k of ["zh", "en"])
      if (!f[k]?.trim())
        failFocus(
          "facts",
          '[data-fact="' + n + '"][data-key="' + k + '"]',
          "请补全事实 " + f.id + " 的中英表述。",
        );
  });
}
function setBusy(busy) {
  state.busy = busy;
  $("generate").disabled = busy || !state.ready;
  $("import-copy").disabled = busy || !state.ready;
  $("generate").innerHTML = busy
    ? '<span class="spinner" aria-hidden="true"></span><span>正在生成…</span>'
    : icon("spark") + "<span>生成渠道草稿</span>" + icon("arrow");
  ["config-brief", "config-facts", "editorial-settings"].forEach(
    (id) => ($(id).inert = busy),
  );
  $("output-content").inert = busy;
}
async function generate() {
  if (state.busy) return;
  try {
    validate();
  } catch (e) {
    notify(e.message, true);
    return;
  }
  const work = async () => {
    const startingRoute = location.hash;
    setBusy(true);
    try {
      const payload = {
        brief: clone(state.brief),
        facts: clone(state.facts),
        channels: state.channels.slice(),
        mode: state.mode,
      };
      const signature = JSON.stringify(payload);
      if (state.pendingRequest?.signature !== signature)
        state.pendingRequest = { signature, id: crypto.randomUUID() };
      const run = await api("/api/generate", {
        ...payload,
        requestId: state.pendingRequest.id,
      });
      state.pendingRequest = null;
      if (location.hash !== startingRoute) {
        notify("英文稿已生成，可在生成记录中打开。");
        if (location.hash === "#history") historyView();
        return;
      }
      applyRun(run);
      if (location.hash !== "#history")
        window.history.replaceState(
          null,
          "",
          "#run/" + encodeURIComponent(run.runId),
        );
      notify("已生成 " + run.drafts.length + " 份英文稿，等待人工审核。");
      if (matchMedia("(max-width:720px)").matches)
        $("output-panel").scrollIntoView({
          block: "start",
          behavior: "instant",
        });
    } catch (e) {
      notify(e.message, true);
    } finally {
      setBusy(false);
    }
  };
  if (Object.keys(state.edits).length) confirmReplace(work);
  else await work();
}
function applyRun(run) {
  state.run = run;
  state.brief = {
    copyStyle: "patient_guide",
    length: "standard",
    ...clone(run.brief),
  };
  state.facts = clone(run.facts || []);
  state.channels = (run.channels || run.drafts.map((d) => d.channel)).slice();
  if (
    Array.from($("gen-mode").options).some(
      (option) => option.value === run.mode,
    )
  )
    state.mode = run.mode;
  state.active = state.channels.includes(state.active)
    ? state.active
    : state.channels[0];
  state.edits = {};
  state.editing = false;
  syncInputs();
  drawFacts();
  output();
}
function openModal(title, html) {
  $("modal-title").textContent = title;
  $("modal-content").innerHTML = html;
  if (!$("modal").open) $("modal").showModal();
}
function confirmReplace(callback) {
  openModal(
    "替换当前稿件？",
    '<p>当前有尚未保存的稿件修改。继续将放弃这些修改。</p><div class="output-actions"><button class="outlined" id="keep-edit">继续编辑</button><button class="approve-btn" id="replace-edit">放弃修改并继续</button></div>',
  );
  $("keep-edit").onclick = () => $("modal").close();
  $("replace-edit").onclick = () => {
    $("modal").close();
    callback();
  };
}
const flow = [
  ["准备机构事实", "录入机构授权公开的中英资料，每条获得独立编号。"],
  [
    "确定市场与转化目标",
    "选择目标市场、渠道与下一步行动，可附机构官方咨询页。",
  ],
  ["生成渠道草稿", "从事实表取材，按选定方式制作不同平台的英文稿。"],
  ["检查与签名审核", "逐稿核对引用、风险与 CTA。可以编辑、退回或签名批准。"],
  ["导出物料", "按渠道汇总已批准内容供人工发布；填写咨询页时附渠道追踪链接。"],
];
function showGuide() {
  const steps = state.run?.steps || [];
  openModal(
    "工作流说明",
    '<ol class="flow-list">' +
      flow
        .map(
          ([t, s], i) =>
            '<li><span class="flow-num">0' +
            (i + 1) +
            "</span><div><strong>" +
            t +
            "</strong><p>" +
            s +
            "</p></div></li>",
        )
        .join("") +
      "</ol>" +
      (steps.length
        ? '<details class="review-details"><summary>查看本次生成步骤</summary><ul>' +
          steps
            .map(
              (s) =>
                "<li><b>" + esc(s.name) + "</b> " + esc(s.detail) + "</li>",
            )
            .join("") +
          "</ul></details>"
        : ""),
  );
}
async function submitReview(action, reviewer = "", note = "") {
  const d = state.run.drafts.find((d) => d.channel === state.active);
  const edit = state.edits[d.channel] || d;
  const payload = {
    runId: state.run.runId,
    channel: d.channel,
    title: edit.title,
    body: edit.body,
    cta: edit.cta,
    action,
    reviewer,
    note,
  };
  payload.version = edit.version;
  const next = await api("/api/review", payload);
  if (state.run?.runId !== payload.runId) return;
  state.run = next;
  delete state.edits[d.channel];
  state.editing = false;
  output();
}
function reviewModal(action) {
  const label = action === "approve" ? "批准" : "退回";
  openModal(
    "签名" + label + " · " + labels[state.active],
    '<form class="review-form" id="review-form"><label>审核人署名<input id="reviewer" name="reviewer" required maxlength="80" autocomplete="name"></label><label>审核意见' +
      (action === "approve" ? "（选填）" : "") +
      '<textarea id="review-note" ' +
      (action === "reject" ? "required" : "") +
      ' rows="3"></textarea></label><p class="helper">' +
      (action === "approve"
        ? "请确认英文文案与所引事实一致，机构已核定对外使用范围。"
        : "写明修改要求，便于编辑修订后再次送审。") +
      '</p><p id="review-error" class="dialog-error" role="alert" hidden></p><button class="approve-btn approved-submit" type="submit">确认' +
      label +
      "</button></form>",
  );
  $("reviewer").value = state.reviewer || "";
  $("reviewer").focus();
  $("review-form").onsubmit = async (e) => {
    e.preventDefault();
    const btn = e.submitter;
    btn.disabled = true;
    try {
      const reviewer = $("reviewer").value.trim();
      if (!reviewer) throw Error("请填写审核人署名。");
      const note = $("review-note").value.trim();
      if (action === "reject" && !note) throw Error("请填写退回意见。");
      await submitReview(action, reviewer, note);
      if (!btn.isConnected || !$("modal").open) return;
      state.reviewer = reviewer;
      $("modal").close();
      notify("已记录审核结果。");
    } catch (err) {
      $("review-error").hidden = false;
      $("review-error").textContent = err.message;
    } finally {
      btn.disabled = false;
    }
  };
}
function historyTitle(run) {
  if (run.mode !== "translation") return run.brief.topic;
  const zh =
    run.drafts?.[0]?.sourceZh ??
    run.importedSource?.zh ??
    run.drafts?.[0]?.bilingual?.zh ??
    {};
  if (zh.title?.trim()) return zh.title.trim();
  const file = run.importedSource?.name?.trim();
  if (
    file &&
    !["粘贴原稿.txt", "手动输入", "编辑录入的中文文案"].includes(file)
  )
    return file;
  const lead = zh.body
    ?.trim()
    .match(/^[^。！？!?\n]+[。！？!?]?/u)?.[0]
    ?.trim();
  if (!lead) return file || "未命名中文来稿";
  const chars = Array.from(lead);
  return chars.length > 48 ? chars.slice(0, 48).join("") + "…" : lead;
}
async function historyView() {
  const seq = ++state.historySeq;
  const list = $("history-list");
  list.innerHTML = '<p class="history-empty">正在载入生成记录…</p>';
  try {
    const data = await api("/api/runs");
    if (seq !== state.historySeq) return;
    state.runs = data.runs;
    $("history-count").textContent = data.runs.length + " 个任务";
    list.innerHTML = data.runs.length
      ? data.runs
          .map(
            (r, i) =>
              '<div class="history-row"><div><h3>' +
              esc(historyTitle(r)) +
              "</h3><p>" +
              esc(r.brief.institution) +
              " · " +
              esc(markets[r.brief.market] || r.brief.market) +
              (r.mode === "translation"
                ? " · 中文来稿"
                : " · " + esc(generationLabel(r))) +
              '</p></div><div class="history-platforms">' +
              r.drafts.map((d) => esc(labels[d.channel])).join(" / ") +
              "<p>" +
              r.drafts.filter((d) => d.status === "approved").length +
              " / " +
              r.drafts.length +
              " 已批准</p></div><time>" +
              esc(formatDate(r.createdAt)) +
              '</time><button class="outlined" data-restore="' +
              i +
              '">打开稿件' +
              icon("arrow") +
              "</button></div>",
          )
          .join("")
      : '<div class="history-empty"><strong>还没有生成记录</strong><span>在编辑台生成第一份稿件后，会保存在这里。</span></div>';
  } catch (err) {
    if (seq === state.historySeq)
      list.innerHTML =
        '<div class="history-empty">' +
        esc(err.message) +
        ' <button class="text-button" id="retry-history">重试</button></div>';
  }
}
async function showRoute() {
  const route = location.hash;
  const history = location.hash === "#history";
  $("studio-view").hidden = history;
  $("history-view").hidden = !history;
  ["studio", "history"].forEach((k) => {
    const active = history === (k === "history");
    $("nav-" + k).classList.toggle("active", active);
    if (active) $("nav-" + k).setAttribute("aria-current", "page");
    else $("nav-" + k).removeAttribute("aria-current");
  });
  if (history) {
    historyView();
    return;
  }
  if (!state.ready) return;
  if (!route.startsWith("#run/")) {
    if (state.run) resetLanding();
    return;
  }
  const id = route.slice(5);
  try {
    if (!/^[a-f0-9]{32}$/.test(id))
      throw Error("生成记录链接无效，请从生成记录选择任务。");
    const run = await api("/api/runs/" + id);
    if (location.hash !== route) return;
    applyRun(run);
    const local = state.editSessions.get(run.runId);
    if (local) {
      state.edits = local.edits;
      state.active = local.channel;
      state.editing = isDirty(state.active);
      output();
    }
  } catch (err) {
    if (location.hash !== route) return;
    window.history.replaceState(null, "", "#studio");
    resetLanding();
    notify(err.message, true);
  }
}
for (const k of keys)
  $(k).addEventListener("input", () => {
    state.brief[k] = $(k).value;
    syncBanner();
  });
$("gen-mode").onchange = (e) => {
  state.mode = e.target.value;
  $("runtime-label").textContent = modes[state.mode] || "本地工作区";
};
$("channels").onclick = (e) => {
  const b = e.target.closest("button[data-select]");
  if (!b) return;
  const k = b.dataset.select;
  state.channels = state.channels.includes(k)
    ? state.channels.filter((x) => x !== k)
    : [...state.channels, k];
  syncInputs();
  $("channels")
    .querySelector('[data-select="' + k + '"]')
    ?.focus();
};
$("tab-brief").onclick = () => configTab("brief");
$("tab-facts").onclick = () => configTab("facts");
$("add-fact").onclick = () => {
  let n = 1;
  while (state.facts.some((f) => f.id === "F" + String(n).padStart(2, "0")))
    n++;
  state.facts.push({
    id: "F" + String(n).padStart(2, "0"),
    zh: "",
    en: "",
    source: "",
  });
  drawFacts();
  syncBanner();
  $("fact-list").querySelector(".fact-row:last-child textarea")?.focus();
};
$("fact-list").oninput = (e) => {
  const n = e.target.dataset.fact;
  if (n !== undefined) {
    state.facts[+n][e.target.dataset.key] = e.target.value;
    syncBanner();
  }
};
$("fact-list").onclick = (e) => {
  const b = e.target.closest("[data-remove]");
  if (b) {
    state.facts.splice(+b.dataset.remove, 1);
    drawFacts();
    syncBanner();
  }
};
$("out-tabs").onclick = (e) => {
  const b = e.target.closest("[data-output]");
  if (!b) return;
  state.active = b.dataset.output;
  state.editing = isDirty(state.active);
  output();
  $("out-tabs")
    .querySelector('[data-output="' + state.active + '"]')
    ?.focus();
};
$("output-content").oninput = (e) => {
  if (!e.target.dataset.part) return;
  const d = state.run.drafts.find((d) => d.channel === state.active);
  state.edits[state.active] ||= {
    title: d.title,
    body: d.body,
    cta: d.cta,
    version: d.version,
  };
  state.edits[state.active][e.target.dataset.part] = e.target.value;
  const metrics = $("draft-metrics");
  if (metrics)
    metrics.outerHTML = draftMetrics(state.run, d, state.edits[state.active]);
  if (
    Object.keys(copyFields).every(
      (key) => d[key] === state.edits[state.active][key],
    )
  )
    delete state.edits[state.active];
  $("output-state").textContent = isDirty(d.channel)
    ? "有未保存修改"
    : statuses[d.status];
  const undo = $("output-content").querySelector('[data-action="undo-edit"]');
  if (undo) undo.disabled = !isDirty(d.channel);
  const download = $("output-content").querySelector(".run-info a");
  if (download) {
    const span = document.createElement("span");
    span.textContent = "保存修改后可导出";
    download.replaceWith(span);
  }
};
$("output-content").onclick = async (e) => {
  const b = e.target.closest("[data-action]");
  if (!b || state.busy) return;
  const act = b.dataset.action;
  if (act === "bilingual") {
    openBilingual();
    return;
  }
  const d = state.run?.drafts.find((d) => d.channel === state.active);
  if (
    d &&
    hasZhEdits(state.run, d) &&
    ["edit", "save", "approve", "reject"].includes(act)
  ) {
    notify("请先在“中英对照 / 中文改稿”应用或撤销这份中文修改。", true);
    return;
  }
  if (act === "undo-edit" && d) {
    delete state.edits[d.channel];
    state.editing = false;
    output();
    notify("已恢复当前已保存的英文版本。");
    return;
  }
  if (act === "edit") {
    state.editing = !state.editing;
    output();
    if (state.editing) $("output-content").querySelector("textarea")?.focus();
  }
  if (act === "save") {
    b.disabled = true;
    try {
      await submitReview("save");
      notify("修订已保存，等待重新审核。");
    } catch (err) {
      notify(err.message, true);
      b.disabled = false;
    }
  }
  if (act === "approve" || act === "reject") reviewModal(act);
};
$("history-list").onclick = (e) => {
  if (e.target.id === "retry-history") {
    historyView();
    return;
  }
  const b = e.target.closest("[data-restore]");
  if (!b) return;
  if (state.busy) {
    notify("请等待当前任务生成完成。");
    return;
  }
  const restore = () => {
    state.edits = {};
    location.hash =
      "#run/" + encodeURIComponent(state.runs[+b.dataset.restore].runId);
    window.scrollTo(0, 0);
  };
  if (Object.keys(state.edits).length) confirmReplace(restore);
  else restore();
};
$("generate").onclick = generate;
$("guide").onclick = showGuide;
$("modal").addEventListener("click", (e) => {
  if (e.target === $("modal")) {
    const r = $("modal").getBoundingClientRect();
    if (
      e.clientX < r.left ||
      e.clientX > r.right ||
      e.clientY < r.top ||
      e.clientY > r.bottom
    )
      $("modal").close();
  }
});
function resetLanding() {
  const seed = state.seed;
  if (!seed) return;
  state.run = null;
  state.edits = {};
  state.editing = false;
  state.active = "instagram";
  state.brief = {
    copyStyle: "patient_guide",
    length: "standard",
    ...clone(seed.brief),
  };
  state.facts = clone(seed.facts);
  state.channels = Object.keys(labels);
  state.mode = seed.engineMode || "local";
  syncInputs();
  drawFacts();
  configTab("brief");
  output();
}
window.addEventListener("hashchange", (event) => {
  const before = new URL(event.oldURL).hash || "#studio",
    after = new URL(event.newURL).hash || "#studio";
  if (before !== after) {
    if (state.run) {
      if (Object.keys(state.edits).length)
        state.editSessions.set(state.run.runId, {
          channel: state.active,
          edits: state.edits,
        });
      else state.editSessions.delete(state.run.runId);
    }
    workspaceDialog = null;
    document
      .querySelectorAll("dialog[open]")
      .forEach((dialog) => dialog.close());
  }
  showRoute();
});
async function boot() {
  try {
    const data = await api("/api/bootstrap");
    state.seed = clone(data);
    state.brief = {
      copyStyle: "patient_guide",
      length: "standard",
      ...clone(data.brief),
    };
    state.facts = clone(data.facts);
    const available = lookupOptions(
      data.availableModes || [data.engineMode || "local"],
    ).filter((k) => modes[k]);
    state.mode =
      (available.includes(data.engineMode) ? data.engineMode : available[0]) ||
      "local";
    $("gen-mode").innerHTML = (available.length ? available : ["local"])
      .map(
        (k) => '<option value="' + esc(k) + '">' + esc(modes[k]) + "</option>",
      )
      .join("");
    listOptions("topic-options", data.topics);
    listOptions("goal-options", data.goals);
    state.ready = true;
    loadEditorialSample();
    loadReferralExample();
    syncInputs();
    drawFacts();
    output();
    setBusy(false);
    showRoute();
  } catch (err) {
    $("banner-topic").textContent = "未能载入工作区";
    $("banner-institution").textContent =
      "请确认本地服务已启动，然后刷新页面。";
    notify(err.message, true);
  }
}

const copyFields = { title: "标题", body: "正文", cta: "行动引导（CTA）" };
const emptyCopy = () => ({ title: "", body: "", cta: "" });
const bilingualCache = new Map();
let workspaceDialog = null;
let importBuffer = null;
const tabKey = (run, draft) =>
  run.runId + "/" + draft.channel + "/v" + draft.version;
const hasZhEdits = (run, draft) =>
  !!bilingualCache.get(tabKey(run, draft))?.dirty;
const cachedFor = (run, draft) => bilingualCache.get(tabKey(run, draft));
function languageBar() {
  const d = state.run?.drafts.find((item) => item.channel === state.active);
  return (
    '<div class="language-bar"><span><i></i> 英文稿' +
    (d
      ? " · v" + esc(d.version)
      : "示例 · " + esc(modes[state.sampleRun?.mode] || "实稿")) +
    '</span><button class="text-button" data-action="bilingual">' +
    icon("book") +
    (d ? "中英对照 / 中文改稿" : "查看示例对照") +
    (d && hasZhEdits(state.run, d)
      ? ' <span class="change-dot" title="有待应用的中文修改"></span>'
      : "") +
    "</button></div>"
  );
}
function startWork(kind, kicker, title) {
  const session = { kind, locked: false };
  workspaceDialog = session;
  $("work-kicker").textContent = kicker;
  $("work-title").textContent = title;
  $("work-content").innerHTML = "";
  $("work-close").disabled = false;
  if (!$("work-dialog").open) $("work-dialog").showModal();
  return session;
}
function dismissWork() {
  if (workspaceDialog?.locked) return;
  $("work-dialog").close();
}
$("work-close").onclick = dismissWork;
$("work-dialog").addEventListener("cancel", (e) => {
  if (workspaceDialog?.locked) e.preventDefault();
});
$("work-dialog").addEventListener("close", () => {
  if (!$("work-dialog").open) workspaceDialog = null;
});
$("work-dialog").addEventListener("click", (event) => {
  if (event.target !== $("work-dialog")) return;
  const r = $("work-dialog").getBoundingClientRect();
  if (
    event.clientX < r.left ||
    event.clientX > r.right ||
    event.clientY < r.top ||
    event.clientY > r.bottom
  )
    dismissWork();
});
function lockWork(session, on, preventClose = on) {
  session.locked = preventClose;
  if (workspaceDialog !== session) return;
  const content = $("work-content");
  content.inert = on;
  content.setAttribute("aria-busy", String(on));
  $("work-close").disabled = preventClose;
}
function workMessage(message, error = false) {
  const el = $("work-status");
  if (!el) return;
  el.textContent = message;
  el.hidden = !message;
  el.classList.toggle("bad", error);
}
function activateWorkContent() {
  const content = $("work-content");
  content.inert = false;
  content.setAttribute("aria-busy", "false");
}
function bilingualRows(zh, en, editable, label) {
  return (
    '<div class="pair-head"><b>中文' +
    (editable ? "编辑稿" : "对照") +
    "</b><b>" +
    esc(label) +
    '</b></div><div class="bilingual-fields">' +
    Object.entries(copyFields)
      .map(([key, name]) => {
        const chinese = editable
          ? "<label><span>" +
            name +
            ' · 中文</span><textarea rows="' +
            (key === "body" ? 6 : 2) +
            '" data-zh-field="' +
            key +
            '">' +
            esc(zh[key]) +
            "</textarea></label>"
          : '<div><span class="field-caption">' +
            name +
            " · 中文</span><p>" +
            esc(zh[key] || "（空）") +
            "</p></div>";
        return (
          '<div class="translation-pair">' +
          chinese +
          '<div class="english-side"><span class="field-caption">' +
          name +
          ' · English</span><p lang="en">' +
          esc(en[key] || "（空）") +
          "</p></div></div>"
        );
      })
      .join("") +
    "</div>"
  );
}
function renderBilingual(session) {
  if (workspaceDialog !== session) return;
  const cache = session.cache,
    preview = cache.preview;
  const source =
    {
      translation: "由当前英文译出",
      editor: "来自已应用的中文改稿",
      import: "来自导入的中文原稿",
    }[cache.source] || "本地对照";
  const finding = preview?.findings || [];
  const findings = finding.length
    ? '<ul class="preview-risks">' +
      finding
        .map(
          (f) =>
            '<li><span class="find-' +
            (f.level === "block" ? "block" : "warn") +
            '">' +
            (f.level === "block" ? "阻断" : "提示") +
            "</span> " +
            esc(f.reason) +
            (f.snippet ? " · " + esc(f.snippet) : "") +
            "</li>",
        )
        .join("") +
      "</ul>"
    : "";
  const hint = preview
    ? "请逐项核对候选英文，应用后该渠道将生成待审的新版本。"
    : cache.dirty
      ? "中文修改暂存于本页。生成英文预览后，可逐项比较并应用。"
      : "可直接编辑左侧中文，再生成候选英文。";
  $("work-content").innerHTML =
    '<div class="work-body"><div class="work-context"><span>' +
    esc(source) +
    "</span><span>稿件 v" +
    esc(session.version) +
    "</span></div>" +
    bilingualRows(
      cache.zh,
      preview?.en || cache.en,
      true,
      preview ? "候选英文预览" : "当前英文",
    ) +
    findings +
    '</div><div class="work-bottom"><p id="work-status" role="status">' +
    esc(hint) +
    '</p><div class="work-buttons"><button class="text-button" id="reset-zh" ' +
    (!cache.dirty ? "disabled" : "") +
    '>撤销中文修改</button><button class="outlined" id="zh-preview" ' +
    (!cache.dirty ? "disabled" : "") +
    '>生成英文预览</button><button class="approve-btn" id="zh-apply" ' +
    (!preview ? "disabled" : "") +
    ">" +
    icon("check") +
    "应用为待审新版本</button></div></div>";
  activateWorkContent();
  $("work-content")
    .querySelectorAll("[data-zh-field]")
    .forEach(
      (field) =>
        (field.oninput = () => {
          cache.zh[field.dataset.zhField] = field.value;
          cache.dirty = Object.keys(copyFields).some(
            (k) => cache.zh[k] !== cache.original[k],
          );
          if (cache.preview) {
            cache.preview = null;
            $("work-content").querySelector(
              ".pair-head b:last-child",
            ).textContent = "当前英文";
            $("work-content")
              .querySelectorAll(".english-side p")
              .forEach(
                (p, i) =>
                  (p.textContent =
                    cache.en[Object.keys(copyFields)[i]] || "（空）"),
              );
            $("work-content").querySelector(".preview-risks")?.remove();
          }
          $("zh-apply").disabled = true;
          $("reset-zh").disabled = !cache.dirty;
          $("zh-preview").disabled = !cache.dirty;
          workMessage(
            cache.dirty
              ? "中文已修改，重新生成英文预览后可应用。"
              : "中文与当前版本一致。",
          );
        }),
    );
  if (session.older) {
    const bar = document.createElement("p");
    bar.className = "restore-copy";
    bar.textContent = "先前版本有尚未应用的中文修改。 ";
    const button = document.createElement("button");
    button.className = "text-button";
    button.textContent = "带入已修改的字段";
    bar.append(button);
    $("work-content").querySelector(".work-context").after(bar);
    button.onclick = () => {
      const old = session.older;
      for (const key of Object.keys(copyFields))
        if (old.zh[key] !== old.original[key]) cache.zh[key] = old.zh[key];
      cache.dirty = Object.keys(copyFields).some(
        (key) => cache.zh[key] !== cache.original[key],
      );
      cache.preview = null;
      old.dirty = false;
      old.preview = null;
      session.older = null;
      renderBilingual(session);
    };
  }
  $("reset-zh").onclick = () => {
    cache.zh = clone(cache.original);
    cache.dirty = false;
    cache.preview = null;
    renderBilingual(session);
  };
  $("zh-preview").onclick = async () => {
    if (!cache.zh.body.trim()) {
      workMessage("请填写中文正文。", true);
      return;
    }
    lockWork(session, true, false);
    workMessage("正在翻译中文改稿并检查候选英文…");
    try {
      const next = await api("/api/bilingual/preview", {
        ...session.key,
        zh: clone(cache.zh),
      });
      if (workspaceDialog !== session) return;
      cache.preview = next;
      renderBilingual(session);
    } catch (err) {
      bilingualError(session, err);
    } finally {
      lockWork(session, false);
    }
  };
  $("zh-apply").onclick = async () => {
    if (!cache.preview) return;
    lockWork(session, true);
    workMessage("正在应用候选英文…");
    try {
      const run = await api("/api/bilingual/apply", {
        ...session.key,
        previewId: cache.preview.previewId,
      });
      cache.dirty = false;
      cache.preview = null;
      if (state.run?.runId === run.runId) {
        state.run = run;
        state.editing = false;
        output();
      }
      if (workspaceDialog !== session) return;
      $("work-dialog").close();
      notify("中文改稿已应用，英文新版本等待审核。");
    } catch (err) {
      bilingualError(session, err);
    } finally {
      lockWork(session, false);
    }
  };
}
function bilingualError(session, error) {
  if (workspaceDialog !== session) return;
  workMessage(error.message, true);
  if (error.status !== 409) return;
  const button = document.createElement("button");
  button.type = "button";
  button.className = "text-button";
  button.textContent = "载入最新版本";
  $("work-status").append(" ", button);
  button.onclick = async () => {
    try {
      const run = await api(
        "/api/runs/" + encodeURIComponent(session.key.runId),
      );
      if (workspaceDialog !== session || state.run?.runId !== run.runId) return;
      state.run = run;
      output();
      await openBilingual();
    } catch (err) {
      workMessage(err.message, true);
    }
  };
}
async function openBilingual() {
  const run = state.run,
    d = run?.drafts.find((item) => item.channel === state.active);
  if (!d) {
    const session = startWork(
      "sample",
      "EDITORIAL SAMPLE · " + labels[state.active],
      "中英对照示例",
    );
    $("work-content").innerHTML =
      '<div class="work-body"><p role="status">正在读取此示例的中英对照…</p></div>';
    activateWorkContent();
    const content = await sampleBilingual(sampleDraft());
    if (workspaceDialog !== session) return;
    $("work-content").innerHTML =
      '<div class="work-body">' +
      content +
      '</div><div class="work-bottom"><p>这是独立示例。可打开对应生成记录或生成自己的渠道稿件后改稿。</p>' +
      sampleRecordLink() +
      "</div>";
    return;
  }
  if (isDirty(d.channel)) {
    notify("请先保存当前英文修订，再打开对应版本的中文对照。", true);
    return;
  }
  const session = startWork(
    "bilingual",
    labels[d.channel] + "  /  BILINGUAL EDITOR",
    "中英对照 / 中文改稿",
  );
  Object.assign(session, {
    version: d.version,
    key: { runId: run.runId, channel: d.channel, version: d.version },
  });
  $("work-content").innerHTML =
    '<div class="work-body"><p id="work-status" role="status">正在读取当前版本的中英对照…</p></div>';
  activateWorkContent();
  try {
    let cache = cachedFor(run, d);
    if (!cache) {
      const result = await api("/api/bilingual/read", session.key);
      if (workspaceDialog !== session) return;
      cache = {
        source: result.source,
        en: result.en,
        original: clone(result.zh),
        zh: clone(result.zh),
        dirty: false,
        preview: null,
      };
      bilingualCache.set(tabKey(run, d), cache);
    }
    if (workspaceDialog !== session) return;
    session.cache = cache;
    session.older = Array.from(bilingualCache.entries())
      .reverse()
      .find(
        ([key, value]) =>
          key !== tabKey(run, d) &&
          key.startsWith(run.runId + "/" + d.channel + "/v") &&
          value.dirty,
      )?.[1];
    renderBilingual(session);
  } catch (err) {
    if (workspaceDialog === session) {
      $("work-content").innerHTML =
        '<div class="work-body"><p id="work-status" class="bad" role="alert">' +
        esc(err.message) +
        '</p><button class="outlined" id="retry-language">重试</button></div>';
      $("retry-language").onclick = openBilingual;
      if (err.status === 409) bilingualError(session, err);
    }
  }
}
$("work-dialog").addEventListener("close", () => {
  if (state.ready) output();
});
function posterContext(channel = state.active) {
  const run = state.run,
    d =
      run?.drafts.find((item) => item.channel === channel) ||
      (!run ? sampleDraft(channel) : null),
    edit = state.edits[channel];
  return {
    run,
    channel,
    brief: run ? run.brief : state.sampleRun?.brief || state.brief,
    facts: run?.facts || state.sampleRun?.facts || state.facts,
    draft: d ? { ...d, ...edit } : null,
    dirty: !!edit || !!(run && d && hasZhEdits(run, d)),
  };
}
$("make-poster").onclick = () => {
  if (!window.MedAtlasPosters?.open) {
    notify("海报组件未就绪，请刷新后重试。", true);
    return;
  }
  window.MedAtlasPosters.open({
    ...posterContext(),
    getContext: posterContext,
  });
};

function readAsBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1]);
    reader.onerror = () => reject(Error("未能读取文件，请重新选择。"));
    reader.readAsDataURL(file);
  });
}
const importBodyLimit = 3500;
function updateImportBodyHint(body) {
  const length = Array.from(body.trim()).length;
  const tooLong = length > importBodyLimit;
  $("import-body-hint").textContent =
    `正文 ${length} / ${importBodyLimit} 字。` +
    (tooLong
      ? `已超出 ${length - importBodyLimit} 字，请在上方拆短后分篇导入。`
      : "长稿可在上方拆短，分篇导入。");
  $("import-body-hint").classList.toggle("over-limit", tooLong);
  $("import-body").setAttribute("aria-invalid", String(tooLong));
  return tooLong;
}
function renderImport(session) {
  if (workspaceDialog !== session) return;
  const data = session.data;
  const channelOptions = Object.entries(labels)
    .map(
      ([key, value]) =>
        '<option value="' +
        esc(key) +
        '" ' +
        (key === data.channel ? "selected" : "") +
        ">" +
        esc(value) +
        "</option>",
    )
    .join("");
  const warnings = (data.warnings || [])
    .map((h) => "<li>" + esc(h) + "</li>")
    .join("");
  const paste = data.source === "paste";
  const sourceForm = paste
    ? '<label class="raw-label">中文原文<textarea id="raw-copy" rows="3" placeholder="在此粘贴整篇文案，可包含「标题」「正文」「行动引导」等段落。">' +
      esc(data.raw) +
      '</textarea></label><button class="outlined" id="parse-paste" type="button">提取可编辑字段</button>'
    : '<label for="source-file" class="file-select">' +
      icon("file") +
      '<span><strong>选择本地文档</strong><small>TXT、Markdown 或 Word（.docx），最大 5 MiB</small></span><input type="file" id="source-file" accept=".txt,.md,.docx"></label>';
  const fields = Object.entries(copyFields)
    .map(
      ([key, label]) =>
        "<label>" +
        label +
        (key === "body" ? "" : " <small>（选填）</small>") +
        '<textarea id="import-' +
        key +
        '" rows="' +
        (key === "body" ? 4 : 1) +
        '" data-import-key="' +
        key +
        '" ' +
        (key === "body" ? 'required aria-describedby="import-body-hint"' : "") +
        ">" +
        esc(data.zh[key]) +
        "</textarea>" +
        (key === "body"
          ? '<small class="body-limit" id="import-body-hint"></small>'
          : "") +
        "</label>",
    )
    .join("");
  $("work-content").innerHTML =
    '<div class="work-body import-body"><p class="import-context">' +
    icon("location") +
    "使用当前简报 · " +
    esc(state.brief.institution) +
    " · " +
    esc(markets[state.brief.market] || state.brief.market) +
    '</p><div class="source-tabs"><button data-import-tab="paste" aria-pressed="' +
    paste +
    '">粘贴原稿</button><button data-import-tab="file" aria-pressed="' +
    !paste +
    '">上传文件</button></div><div class="source-box">' +
    sourceForm +
    '</div><div class="import-section-title"><h3>核对中文字段</h3><span>' +
    esc(data.sourceName || "手动填写") +
    "</span></div>" +
    (warnings ? '<ul class="parse-warnings">' + warnings + "</ul>" : "") +
    '<div class="import-fields">' +
    fields +
    '<label>生成渠道<select id="import-channel">' +
    channelOptions +
    '</select></label></div></div><div class="work-bottom"><p id="work-status" role="status">' +
    esc(data.status || "翻译将保存为独立的待审稿件。") +
    '</p><div class="work-buttons"><button class="approve-btn" id="translate-import">' +
    icon("arrow") +
    " 翻译并新建稿件</button></div></div>";
  activateWorkContent();
  updateImportBodyHint(data.zh.body);
  $("work-content")
    .querySelectorAll("[data-import-tab]")
    .forEach(
      (b) =>
        (b.onclick = () => {
          data.source = b.dataset.importTab;
          renderImport(session);
        }),
    );
  $("work-content")
    .querySelectorAll("[data-import-key]")
    .forEach(
      (f) =>
        (f.oninput = () => {
          data.zh[f.dataset.importKey] = f.value;
          if (f.dataset.importKey === "body") updateImportBodyHint(f.value);
          data.pending = null;
        }),
    );
  $("import-channel").onchange = (e) => {
    data.channel = e.target.value;
    data.pending = null;
  };
  if (paste) {
    $("raw-copy").oninput = (e) => (data.raw = e.target.value);
    $("parse-paste").onclick = () => {
      if (!data.raw.trim()) {
        workMessage("请先粘贴中文原稿。", true);
        $("raw-copy").focus();
        return;
      }
      extractImport(
        session,
        new File([data.raw], "粘贴原稿.txt", { type: "text/plain" }),
      );
    };
  } else
    $("source-file").onchange = (e) => {
      if (e.target.files[0]) extractImport(session, e.target.files[0]);
    };
  if (state.seed?.translationAvailable === false) {
    $("translate-import").disabled = true;
    workMessage("本机翻译模型暂不可用。仍可提取并核对中文稿件。", true);
  }
  $("translate-import").onclick = () => {
    if (updateImportBodyHint(data.zh.body)) {
      workMessage("正文超出单稿翻译上限，请在正文框中拆短后再导入。", true);
      $("import-body").focus();
      return;
    }
    if (!data.zh.body.trim()) {
      workMessage(
        data.raw.trim()
          ? "请先提取可编辑字段，或直接填写中文正文。"
          : "请填写中文正文或先上传文档。",
        true,
      );
      $("import-body").focus();
      return;
    }
    if (
      data.source === "paste" &&
      data.raw.trim() &&
      data.raw !== data.parsedRaw
    ) {
      workMessage("粘贴的原文有新改动，请先提取字段。", true);
      $("parse-paste").focus();
      return;
    }
    if (Object.keys(state.edits).length)
      confirmReplace(() => submitImport(session));
    else submitImport(session);
  };
}
async function extractImport(session, file) {
  if (!/\.(txt|md|docx)$/i.test(file.name)) {
    workMessage("请选择 .txt、.md 或 .docx 文件。", true);
    return;
  }
  if (file.size > 5 * 1024 * 1024) {
    workMessage("文件超过 5 MiB，请缩小后重试。", true);
    return;
  }
  const data = session.data;
  lockWork(session, true, false);
  workMessage("正在本机提取文案…");
  try {
    const result = await api("/api/import-file", {
      name: file.name,
      data: await readAsBase64(file),
    });
    if (workspaceDialog !== session) return;
    data.zh = { ...emptyCopy(), ...result.zh };
    data.sourceName = result.sourceName;
    data.warnings = result.warnings || [];
    data.pending = null;
    if (data.source === "paste") data.parsedRaw = data.raw;
    data.status = "已提取可编辑字段。请核对标题、正文和行动引导。";
    renderImport(session);
  } catch (err) {
    workMessage(err.message, true);
  } finally {
    lockWork(session, false);
  }
}
async function submitImport(session) {
  const data = session.data;
  const payload = {
    brief: clone(state.brief),
    channel: data.channel,
    zh: clone(data.zh),
    sourceName: data.sourceName || "手动输入",
  };
  delete payload.brief.copyStyle;
  delete payload.brief.length;
  const signature = JSON.stringify(payload);
  if (data.pending?.signature !== signature)
    data.pending = { signature, id: crypto.randomUUID() };
  lockWork(session, true);
  workMessage("正在翻译并建立独立的渠道稿件…");
  try {
    const run = await api("/api/import-copy", {
      ...payload,
      requestId: data.pending.id,
    });
    if (workspaceDialog !== session) {
      if (importBuffer === data) importBuffer = null;
      notify("导入译稿已保存，可在生成记录中打开。");
      if (location.hash === "#history") historyView();
      return;
    }
    $("work-dialog").close();
    importBuffer = null;
    applyRun(run);
    window.history.replaceState(
      null,
      "",
      "#run/" + encodeURIComponent(run.runId),
    );
    notify("已创建英文待审稿，可打开中英对照核对原文。");
    $("output-panel").scrollIntoView({ block: "start", behavior: "instant" });
  } catch (err) {
    workMessage(err.message, true);
  } finally {
    lockWork(session, false);
  }
}
$("import-copy").onclick = () => {
  if (!state.ready || state.busy) return;
  const session = startWork("import", "MANUSCRIPT IMPORT", "导入中文文案");
  importBuffer ||= {
    source: "paste",
    channel: state.channels.includes(state.active)
      ? state.active
      : state.channels[0] || "instagram",
    raw: "",
    parsedRaw: "",
    sourceName: "",
    zh: emptyCopy(),
    warnings: [],
  };
  session.data = importBuffer;
  renderImport(session);
};
window.addEventListener("beforeunload", (e) => {
  const pending =
    Object.keys(state.edits).length ||
    Array.from(state.editSessions.values()).some(
      (s) => Object.keys(s.edits).length,
    ) ||
    Array.from(bilingualCache.values()).some((x) => x.dirty) ||
    (importBuffer &&
      (importBuffer.raw.trim() ||
        Object.values(importBuffer.zh).some((s) => s.trim())));
  if (pending) {
    e.preventDefault();
    e.returnValue = "";
  }
});

boot();

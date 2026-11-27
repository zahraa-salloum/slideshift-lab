"use strict";
/* SlideShift Lab front end. Plain JavaScript, no build step.
   Everything that comes from a deck or a model is written with textContent,
   never innerHTML, and generated slides only ever load inside a sandboxed iframe. */

const STORE_KEY = "slideshift-lab-v1";
const THEME_ROLES = [
  ["primary", "Primary", "Titles, header strip, buttons"],
  ["accent", "Accent", "Underlines, bullets, highlights"],
  ["background", "Background", "Slide background"],
  ["text", "Text", "Body text"],
];

const state = {
  config: null,
  values: {},          // knob key -> value (kept even while an optional knob is off)
  enabled: {},         // optional knob key -> bool
  theme: { primary: "#12355B", accent: "#F2A541", background: "#FFFFFF", text: "#1A1A1A" },
  provider: "mock",
  model: "",
  imageProvider: "mock",
  imageModel: "",
  deck: null,
  selected: new Set(),
  run: null,
  variant: {},         // slide number -> repeat shown
  openCheck: {},       // slide number -> check name shown
  rendered: {},        // slide number -> signature of what the card shows
  timer: null,
};

const $ = (id) => document.getElementById(id);
const MODE_NAMES = { template: "template", raw_html: "raw HTML", lesson: "lesson page" };
const LESSON_WIDTHS = [["Phone", 390], ["Tablet", 768], ["Full width", 0]];

function h(tag, props, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") el.className = value;
    else if (key === "text") el.textContent = value;
    else if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else if (key === "dataset") Object.assign(el.dataset, value);
    else if (key in el && key !== "list") el[key] = value;
    else el.setAttribute(key, value);
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child.nodeType ? child : document.createTextNode(String(child)));
  }
  return el;
}

async function api(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      if (body && body.detail) message = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch (_) { /* not JSON */ }
    throw new Error(message);
  }
  return response.json();
}

/* ------------------------------------------------------------ persistence */
function save() {
  // Only the settings the user changed are kept. A setting left at its default follows the
  // default, so a default improved later (such as a prompt) reaches users with saved settings.
  const knobs = state.config.knobs;
  const data = {
    values: Object.fromEntries(knobs.filter((k) => JSON.stringify(state.values[k.key]) !== JSON.stringify(knobDefault(k)))
      .map((k) => [k.key, state.values[k.key]])),
    enabled: Object.fromEntries(knobs.filter((k) => k.optional && state.enabled[k.key] !== knobDefaultEnabled(k))
      .map((k) => [k.key, state.enabled[k.key]])),
    theme: state.theme,
    provider: state.provider, model: state.model, deckId: state.deck ? state.deck.id : null,
    imageProvider: state.imageProvider, imageModel: state.imageModel,
    // The options each checkbox list had, so an option added later can come in with its default.
    options: Object.fromEntries(state.config.knobs.filter((k) => k.type === "multi")
      .map((k) => [k.key, k.options.map(([value]) => value)])),
  };
  try { localStorage.setItem(STORE_KEY, JSON.stringify(data)); } catch (_) { /* storage may be blocked */ }
}

function restore() {
  try { return JSON.parse(localStorage.getItem(STORE_KEY) || "null"); } catch (_) { return null; }
}

/* ------------------------------------------------------------------ knobs */
function knobDefault(knob) { return knob.default; }
function knobDefaultEnabled(knob) { return knob.optional ? !!knob.enabled : true; }

function isChanged(knob) {
  if (knob.optional && state.enabled[knob.key] !== knobDefaultEnabled(knob)) return true;
  if (knob.optional && !state.enabled[knob.key]) return false;
  return JSON.stringify(state.values[knob.key]) !== JSON.stringify(knobDefault(knob));
}

function resetKnobs() {
  for (const knob of state.config.knobs) {
    state.values[knob.key] = structuredClone(knobDefault(knob));
    if (knob.optional) state.enabled[knob.key] = knobDefaultEnabled(knob);
  }
}

function applyKnobs(saved) {
  // saved is a knob dict as stored in a run: null means "optional knob switched off".
  for (const knob of state.config.knobs) {
    if (!(knob.key in saved)) continue;
    const value = saved[knob.key];
    if (knob.optional) {
      state.enabled[knob.key] = value !== null;
      if (value !== null) state.values[knob.key] = value;
    } else if (value !== null) {
      state.values[knob.key] = value;
    }
  }
}

function knobPayload() {
  const out = {};
  for (const knob of state.config.knobs) {
    out[knob.key] = knob.optional && !state.enabled[knob.key] ? null : state.values[knob.key];
  }
  return out;
}

function buildControl(knob, refresh) {
  const key = knob.key;
  const set = (value) => { state.values[key] = value; save(); refresh(); };
  if (knob.type === "number" || knob.type === "int") {
    const range = h("input", { type: "range", min: knob.min, max: knob.max, step: knob.step, value: state.values[key],
      "aria-label": knob.label });
    const box = h("input", { type: "number", min: knob.min, max: knob.max, step: knob.step, value: state.values[key],
      "aria-label": knob.label + " value" });
    const read = (source, other) => {
      let value = parseFloat(source.value);
      if (Number.isNaN(value)) return;
      value = Math.min(knob.max, Math.max(knob.min, value));
      if (knob.type === "int") value = Math.round(value);
      other.value = value;
      set(value);
    };
    range.addEventListener("input", () => read(range, box));
    box.addEventListener("change", () => { read(box, range); box.value = state.values[key]; });
    return [range, box];
  }
  if (knob.type === "select") {
    const select = h("select", { "aria-label": knob.label, onchange: (e) => set(e.target.value) },
      knob.options.map(([value, label]) => h("option", { value, text: label, selected: value === state.values[key] })));
    return [select];
  }
  if (knob.type === "bool") {
    const box = h("input", { type: "checkbox", checked: !!state.values[key], onchange: (e) => set(e.target.checked) });
    return [h("label", {}, box, " On")];
  }
  if (knob.type === "multi") {
    return [h("div", { class: "multi" }, knob.options.map(([value, label]) =>
      h("label", {}, h("input", {
        type: "checkbox", checked: state.values[key].includes(value),
        onchange: (e) => {
          const chosen = new Set(state.values[key]);
          if (e.target.checked) chosen.add(value); else chosen.delete(value);
          set(knob.options.map((o) => o[0]).filter((v) => chosen.has(v)));
        },
      }), label)))];
  }
  if (knob.type === "text") {
    return [h("input", { type: "text", value: state.values[key], style: "width:100%", "aria-label": knob.label,
      oninput: (e) => set(e.target.value) })];
  }
  // textarea and json
  const area = h("textarea", { class: knob.type === "json" ? "small" : "", spellcheck: false, "aria-label": knob.label,
    oninput: (e) => set(e.target.value) });
  area.value = state.values[key];
  return [area];
}

function renderKnobs() {
  const root = $("knobs");
  root.replaceChildren();
  const groups = [];
  for (const knob of state.config.knobs) {
    let group = groups.find((g) => g.name === knob.group);
    if (!group) { group = { name: knob.group, knobs: [] }; groups.push(group); }
    group.knobs.push(knob);
  }
  for (const group of groups) {
    const inner = h("div", { class: "inner" });
    for (const knob of group.knobs) inner.append(renderKnob(knob));
    root.append(h("details", { class: "group", open: group.name !== "Prompts" },
      h("summary", { text: group.name }), inner));
  }
  updateChangedCount();
}

function renderKnob(knob) {
  const box = h("div", { class: "knob" });
  const dot = h("span", { class: "dot", title: "Changed from the default", hidden: true });
  const refresh = () => {
    dot.hidden = !isChanged(knob);
    box.classList.toggle("off", !!knob.optional && !state.enabled[knob.key]);
    updateChangedCount();
    updateModelHint();
  };
  const name = h("span", { class: "name" }, knob.label, dot);
  let toggle = null;
  if (knob.optional) {
    const check = h("input", { type: "checkbox", checked: !!state.enabled[knob.key],
      onchange: (e) => { state.enabled[knob.key] = e.target.checked; save(); refresh(); } });
    toggle = h("label", { class: "send", title: "When off, this setting is not sent and the provider default applies" },
      check, " send it");
  }
  box.append(h("div", { class: "head" }, name, toggle));
  box.append(h("div", { class: "control" }, buildControl(knob, refresh)));
  if (knob.type === "textarea") {
    box.append(h("button", { type: "button", class: "ghost", text: "Restore default text",
      onclick: () => { state.values[knob.key] = knob.default; save(); renderKnobs(); } }));
  }
  box.append(h("p", { class: "help", text: knob.help }));
  if (knob.expect && knob.expect.length) {
    box.append(h("table", { class: "expect" },
      knob.expect.map(([when, then]) => h("tr", {}, h("td", { text: when }), h("td", { text: then })))));
  }
  if (knob.note) box.append(h("p", { class: "note", text: knob.note }));
  refresh();
  return box;
}

function updateChangedCount() {
  if (!state.config) return;
  const count = state.config.knobs.filter(isChanged).length;
  $("changedCount").textContent = count ? `${count} setting(s) changed from default (blue dot)` : "All settings at default";
}

/* -------------------------------------------------------------- providers */
function currentProvider() {
  return state.config.providers.find((p) => p.id === state.provider) || state.config.providers[0];
}

function currentModel() {
  return $("modelCustom").value.trim() || $("modelSelect").value;
}

function renderProviders(extraModels) {
  const select = $("provider");
  select.replaceChildren(...state.config.providers.map((p) =>
    h("option", { value: p.id, text: p.label + (p.ready ? "" : "  (not set up)"), selected: p.id === state.provider })));
  const provider = currentProvider();
  state.provider = provider.id;
  const status = $("providerStatus");
  if (provider.ready) {
    status.textContent = provider.type === "mock"
      ? "Offline fake model. Higher temperature makes it sloppier, so you can watch the checks work."
      : "Ready.";
    status.className = "status ok";
  } else {
    status.textContent = `Not set up. Add ${provider.missing.join(", ")} to the .env file, then press Reload providers.`;
    status.className = "status error";
  }
  const ids = provider.models.map((m) => m.id);
  for (const id of extraModels || []) if (!ids.includes(id)) ids.push(id);
  const modelSelect = $("modelSelect");
  modelSelect.replaceChildren(...ids.map((id) => h("option", { value: id, text: id })));
  if (!ids.length) modelSelect.append(h("option", { value: "", text: "no shortlist, fetch the list or type an id" }));
  $("fetchReference").hidden = !(provider.reference_tasks || []).length;
  $("referenceModels").replaceChildren();
  if (ids.includes(state.model)) { modelSelect.value = state.model; $("modelCustom").value = ""; }
  else if (state.model && !extraModels) $("modelCustom").value = state.model;
  updateModelHint();
}

function updateModelHint() {
  if (!state.config) return;
  const provider = currentProvider();
  const model = currentModel();
  state.model = model;
  const known = provider.models.find((m) => m.id === model);
  const wantsImage = ["image", "both", "auto"].includes(state.values.input_mode);
  const parts = [];
  if (known) {
    parts.push(known.vision ? "Can read slide images." : "Text only model.");
    if (known.input_price !== null && known.input_price !== undefined) {
      parts.push(`Price per million tokens: ${known.input_price} in, ${known.output_price} out (USD).`);
    } else {
      parts.push("No price set in providers.json, so cost will show as unknown.");
    }
    if (wantsImage && !known.vision) {
      parts.push(state.values.input_mode === "auto"
        ? "Warning: auto sends images for scanned slides and drawn diagrams, but this model can not see them."
        : "Warning: slide input includes images but this model can not see them.");
    }
  } else if (model) {
    parts.push("Not in providers.json, so the lab does not know its price or whether it reads images.");
  }
  $("modelHint").textContent = parts.join(" ");
}

/* The image model, for Generate a new picture (app/images.py). Kept apart from the run's model, since
   it is used after a run, and in the main project it becomes an admin setting. */
function imageProviders() { return state.config.providers.filter((p) => p.image_api); }

function renderImageProviders() {
  const providers = imageProviders();
  const provider = providers.find((p) => p.id === state.imageProvider) || providers[0];
  if (!provider) return;
  state.imageProvider = provider.id;
  $("imageProvider").replaceChildren(...providers.map((p) =>
    h("option", { value: p.id, text: p.label + (p.ready ? "" : "  (not set up)"), selected: p.id === provider.id })));
  const status = $("imageProviderStatus");
  status.textContent = provider.ready ? (provider.image_api === "mock" ? "Offline fake image model: it inverts the colors of the picture." : "Ready.")
    : `Not set up. Add ${provider.missing.join(", ")} to the .env file, then press Reload providers.`;
  status.className = "status " + (provider.ready ? "ok" : "error");
  const ids = provider.image_models.map((m) => m.id);
  $("imageModelSelect").replaceChildren(...ids.map((id) => h("option", { value: id, text: id })));
  if (ids.includes(state.imageModel)) { $("imageModelSelect").value = state.imageModel; $("imageModelCustom").value = ""; }
  else if (state.imageModel) $("imageModelCustom").value = state.imageModel;
  updateImageHint();
}

function updateImageHint() {
  const provider = imageProviders().find((p) => p.id === state.imageProvider);
  if (!provider) return;
  state.imageModel = $("imageModelCustom").value.trim() || $("imageModelSelect").value;
  const known = provider.image_models.find((m) => m.id === state.imageModel);
  $("imageModelHint").textContent = !known ? "Not in providers.json, so the lab does not know its price."
    : known.price_per_image !== null && known.price_per_image !== undefined ? `About $${known.price_per_image} per picture.`
    : "No price per picture in providers.json (billed by tokens, or not checked yet), so cost shows as unknown.";
}

/* ------------------------------------------------------------------ theme */
function renderPalettes() {
  const select = $("palette");
  select.replaceChildren(h("option", { value: "", text: "Custom colors" }),
    ...(state.config.palettes || []).map((p) => h("option", { value: p.id, text: p.name })));
  showPalette();
}

function showPalette() {
  // Shows which palette the current colors match, or Custom once a color is edited.
  const match = (state.config.palettes || []).find((p) =>
    THEME_ROLES.every(([role]) => p.theme[role] === state.theme[role]));
  $("palette").value = match ? match.id : "";
  const link = $("paletteSource");
  link.hidden = !(match && match.source);
  if (match && match.source) link.href = match.source;
}

function renderTheme() {
  const root = $("theme");
  root.replaceChildren();
  for (const [role, label, use] of THEME_ROLES) {
    const picker = h("input", { type: "color", value: state.theme[role], "aria-label": label + " color picker" });
    const text = h("input", { type: "text", value: state.theme[role], maxLength: 7, "aria-label": label + " hex code" });
    picker.addEventListener("input", () => { state.theme[role] = picker.value.toUpperCase(); text.value = state.theme[role]; showPalette(); save(); });
    text.addEventListener("change", () => {
      let value = text.value.trim();
      if (/^[0-9a-fA-F]{6}$/.test(value)) value = "#" + value;
      if (/^#[0-9a-fA-F]{6}$/.test(value)) { state.theme[role] = value.toUpperCase(); picker.value = value; showPalette(); save(); }
      text.value = state.theme[role];
    });
    root.append(h("div", { class: "swatch" }, h("label", { text: label }),
      h("div", { class: "pair" }, picker, text), h("small", { text: use })));
  }
  showPalette();
}

/* ------------------------------------------------------------------- deck */
function setDeck(deck, keepSelection) {
  state.deck = deck;
  if (!keepSelection) state.selected = new Set(deck.slides.map((s) => s.number));
  $("deckBody").hidden = false;
  const readSeconds = Object.values(deck.timings || {}).reduce((sum, value) => sum + value, 0);
  $("deckName").textContent = `${deck.name} (${deck.slides.length} slides`
    + (readSeconds ? `, read in ${readSeconds.toFixed(1)}s)` : ")");
  $("deckWarnings").replaceChildren(...deck.warnings.map((w) => h("li", { text: w })));
  $("useSuggested").hidden = false;
  $("themeSource").textContent = `Suggestion comes from ${deck.theme_source}. Please confirm it against the real brand color.`;
  renderThumbs();
  save();
}

function renderThumbs() {
  const deck = state.deck;
  $("thumbs").replaceChildren(...deck.slides.map((slide) => {
    const picture = slide.image
      ? h("img", { src: `/api/decks/${deck.id}/slides/${slide.number}.png`, alt: `Slide ${slide.number}`, loading: "lazy" })
      : h("div", { class: "noimg", text: "no image" });
    return h("button", {
      type: "button", class: "thumb" + (state.selected.has(slide.number) ? " on" : ""),
      "aria-pressed": state.selected.has(slide.number) ? "true" : "false",
      onclick: () => {
        if (state.selected.has(slide.number)) state.selected.delete(slide.number); else state.selected.add(slide.number);
        renderThumbs();
      },
    }, picture, h("span", { text: `${slide.number}. ${slide.title || "(no title)"}` }));
  }));
  $("pickCount").textContent = `${state.selected.size} of ${deck.slides.length} selected`;
}

async function refreshDeckList() {
  const decks = await api("/api/decks");
  const select = $("deckSelect");
  select.replaceChildren(h("option", { value: "", text: "a deck uploaded earlier" }),
    ...decks.map((d) => h("option", { value: d.id, text: `${d.name} (${d.slides} slides)` })));
}

async function deleteDeck() {
  const select = $("deckSelect");
  const status = $("deckStatus");
  const id = select.value || (state.deck && state.deck.id);
  if (!id) { status.textContent = "Choose a deck in the list first."; status.className = "status error"; return; }
  const option = [...select.options].find((o) => o.value === id);
  const name = option ? option.text : (state.deck && state.deck.name) || id;
  if (!confirm(`Delete ${name}? Runs made from it are kept, without the original slide images.`)) return;
  try {
    await api(`/api/decks/${id}`, { method: "DELETE" });
    if (state.deck && state.deck.id === id) {
      state.deck = null;
      state.selected = new Set();
      $("deckBody").hidden = true;
      $("deckWarnings").replaceChildren();
      save();
    }
    status.textContent = "Deck deleted.";
    status.className = "status ok";
    await refreshDeckList();
  } catch (error) {
    status.textContent = error.message;
    status.className = "status error";
  }
}

async function uploadDeck() {
  const file = $("file").files[0];
  const status = $("deckStatus");
  if (!file) { status.textContent = "Choose a PDF or PPTX file first."; status.className = "status error"; return; }
  status.textContent = "Reading the deck. A PPTX can take up to a minute while PowerPoint exports the images.";
  status.className = "status";
  $("upload").disabled = true;
  try {
    const body = new FormData();
    body.append("file", file);
    const deck = await api("/api/decks", { method: "POST", body });
    status.textContent = "Deck loaded.";
    status.className = "status ok";
    setDeck(deck, false);
    refreshDeckList();
  } catch (error) {
    status.textContent = error.message;
    status.className = "status error";
  } finally {
    $("upload").disabled = false;
  }
}

/* -------------------------------------------------------------------- run */
async function startRun() {
  const error = $("runError");
  error.textContent = "";
  if (!state.deck) { error.textContent = "Upload or reopen a deck first."; return; }
  if (!state.selected.size) { error.textContent = "Select at least one slide."; return; }
  const model = currentModel();
  if (!model) { error.textContent = "Choose or type a model."; return; }
  try {
    const run = await api("/api/runs", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        deck_id: state.deck.id, slides: [...state.selected], provider: state.provider, model,
        theme: state.theme, knobs: knobPayload(), label: $("label").value,
      }),
    });
    showRun(run, true);
  } catch (e) {
    error.textContent = e.message;
  }
}

function showRun(run, fresh) {
  if (fresh) {
    state.variant = {}; state.openCheck = {}; state.rendered = {};
    $("results").replaceChildren();
  }
  state.run = run;
  renderProgress();
  renderSummary();
  renderResults();
  clearTimeout(state.timer);
  if (run.status === "running") {
    state.timer = setTimeout(async () => {
      try { showRun(await api(`/api/runs/${run.id}`), false); }
      catch (e) { $("runError").textContent = e.message; }
    }, 700);
  } else {
    refreshHistory();
  }
}

function renderProgress() {
  const run = state.run;
  const running = run.status === "running";
  $("run").disabled = running;
  $("stop").hidden = !running;
  $("progress").hidden = false;
  const { done, total, message } = run.progress;
  $("barFill").style.width = (total ? Math.round(100 * done / total) : 0) + "%";
  $("progressText").textContent = `${done} of ${total}. ${message}`;
  $("runError").textContent = run.status === "error" ? run.error : "";
}

function fmtCost(value) {
  if (value === null || value === undefined) return "unknown";
  return "$" + (value < 0.01 ? value.toFixed(5) : value.toFixed(3));
}

/* For a provider that bills in its own unit (Cloudflare Neurons): units used and share of the free allowance. */
function usageLine(s) {
  if (s.usage_units === null || s.usage_units === undefined) return null;
  let text = `This run used about ${s.usage_units} ${s.usage_unit_name}`;
  if (s.usage_free_per_day) {
    const share = 100 * s.usage_units / s.usage_free_per_day;
    text += `, which is ${share < 0.1 ? "under 0.1" : share.toFixed(1)}% of the free ${s.usage_free_per_day} per day`
      + ` (roughly ${Math.floor(s.usage_free_per_day / Math.max(s.usage_units, 0.1))} runs like this one)`;
  }
  text += ". The cost shown is what it would be at the paid rate. It is worked out from the token counts"
    + " and the prices in providers.json, so treat it as an estimate.";
  return h("p", { class: "hint", text });
}

/* One sentence on where the run's time went: model, our own steps, and the rest. */
function timeLine(s) {
  const parts = [["model", s.model_seconds], ["browser measuring", s.browser_seconds],
    ["text and color checks", s.check_seconds], ["building the HTML", s.render_seconds],
    ["starting the browser", s.browser_start_seconds], ["everything else", s.other_seconds]]
    .filter(([, value]) => value !== undefined && value !== null);
  if (parts.length < 2) return null;      // a run saved before timings were recorded
  let text = "Where the time went: " + parts.map(([name, value]) => `${name} ${value}s`).join(", ") + ".";
  if (s.first_token_mean !== null && s.first_token_mean !== undefined) {
    text += ` The model's first words arrived after ${s.first_token_mean}s on average`;
    text += s.tokens_per_second ? `, then it wrote ${s.tokens_per_second} tokens per second.` : ".";
  }
  if (s.tokens_estimated) text += " The provider sent no token counts, so tokens and cost are estimates.";
  if (s.deck_read_seconds) text += ` Reading the deck took ${s.deck_read_seconds}s when it was uploaded.`;
  return h("p", { class: "hint", text });
}

/* With "auto" slide input, which slides were also sent as an image. */
function inputLine(run) {
  if (run.knobs.input_mode !== "auto" || !run.slide_input) return null;
  const withImage = Object.entries(run.slide_input).filter(([, value]) => value !== "text").map(([n]) => n);
  return h("p", { class: "hint", text: withImage.length
    ? `Slide input auto: slide image sent for slide${withImage.length > 1 ? "s" : ""} ${withImage.join(", ")}, text only for the rest.`
    : "Slide input auto: every slide was sent as text only." });
}

/* The figures of a run: what happened to each one in figure mode "rebuild", and the edits a lecturer can
   make (app/edits.py): keep the original or the diagram, edit a chart's numbers, ask an image model for
   a new picture and choose it. With figure mode "keep" every figure is a picture, so only new pictures. */
function figureRows(run) {
  if ((run.diagrams || []).length) return run.diagrams;
  if (!state.deck || state.deck.id !== run.deck_id || run.knobs.output_mode === "raw_html") return [];
  return state.deck.slides.filter((s) => run.slides.includes(s.number))
    .flatMap((s) => (s.figures || []).map((f) => ({ figure: f.id, slide: s.number, kind: "", status: "picture", labels: "", reason: "" })));
}

/* The same text as images.default_prompt, so the box starts with what the server would send. */
function defaultImagePrompt(slideNumber) {
  const slide = state.deck && state.deck.slides.find((s) => s.number === slideNumber);
  const title = slide && slide.title ? slide.title.trim() : "";
  return `Redraw this figure${title ? ` from the lecture slide "${title}"` : " from a lecture slide"} as a clean, modern `
    + "illustration for students. Keep what it shows, and keep every label and number exactly as in the original. No extra text.";
}

function diagramLine(run) {
  const records = figureRows(run);
  if (!records.length) return null;
  const rebuilt = (run.diagrams || []).length > 0;
  const s = (run.summary && run.summary.diagrams) || {};
  const head = rebuilt
    ? `Figures: ${s.rebuilt || 0} of ${records.length} rebuilt as diagrams`
      + (s.unverified ? ` (${s.unverified} could not be verified)` : "")
      + `, ${s.kept || 0} kept as pictures by the model, ${s.fallback || 0} put back after a problem.`
    : `Figures: ${records.length} picture${records.length > 1 ? "s" : ""}, shown as on the slides.`;
  const repeat = state.variant[0] || 1;
  const mine = (run.edits || []).filter((e) => e.repeat === repeat);
  // The last choice for each figure counts, and so do the last numbers given for a chart.
  const chosen = {};
  const numbers = {};
  const made = {};
  for (const e of mine) {
    if (e.action === "figure") chosen[e.figure] = e;
    if (e.action === "figure_data") numbers[e.figure] = e.values;
    if (e.action === "figure_image") (made[e.figure] = made[e.figure] || []).push(e);
  }
  const canEdit = run.status !== "running" && run.knobs.output_mode !== "raw_html";
  const isChart = (r) => r.status === "rebuilt" && r.spec && (r.kind === "bar_chart" || r.kind === "line_chart");
  // Pictures (never rebuilt, kept by the model, or put back) and rebuilt flows can get a new picture.
  const canImage = (r) => r.status !== "rebuilt" || r.kind === "flow";
  const shownAs = (r) => {
    const c = chosen[r.figure];
    if (c && c.choice === "image") return "image:" + c.image;
    if (r.status !== "rebuilt") return "original";
    return c ? c.choice : "generated";
  };
  const choose = (r, choice, image) => sendEdit({ action: "figure", figure: r.figure, choice, repeat, ...(image ? { image } : {}) });
  const choice = (r) => {
    const now = shownAs(r);
    const label = now.startsWith("image:") ? "new picture " : now === "original" ? "original picture " : "diagram ";
    if (!canEdit) return label;
    return h("span", {}, label,
      now !== "original" ? h("button", { type: "button", class: "ghost", text: "Keep the original",
        title: "Builds the page again with this choice and runs the checks again. No model call.",
        onclick: () => choose(r, "original") }) : null,
      r.status === "rebuilt" && now !== "generated" ? h("button", { type: "button", class: "ghost", text: "Use the diagram",
        onclick: () => choose(r, "generated") }) : null);
  };
  const toggle = (key, id) => h("button", { type: "button", class: "ghost",
    text: state[key] === id ? "Close" : key === "editingFigure" ? "Edit numbers" : "New picture",
    onclick: () => { state[key] = state[key] === id ? "" : id; renderSummary(); } });
  const numbersEditor = (r) => {
    const series = r.spec.series || [];
    const current = numbers[r.figure] || series.map((x) => x.values);
    const inputs = series.map((_, i) => (r.spec.categories || []).map((_, j) => h("input", {
      type: "text", inputmode: "decimal", size: 6, value: current[i][j] === null || current[i][j] === undefined ? "" : String(current[i][j]),
      "aria-label": `${series[i].name || "values"}, ${r.spec.categories[j]}` })));
    const save = () => sendEdit({ action: "figure_data", figure: r.figure, repeat,
      values: inputs.map((row) => row.map((input) => input.value.trim() === "" ? null : input.value.trim())) })
      .then((ok) => { if (ok) { state.editingFigure = ""; renderSummary(); } });
    return h("tr", {}, h("td", { colspan: 7 },
      h("div", { class: "tablewrap" }, h("table", {},
        h("tr", {}, h("th", { text: r.spec.x_label || "" }), series.map((x, i) => h("th", { text: x.name || `Series ${i + 1}` }))),
        (r.spec.categories || []).map((category, j) => h("tr", {}, h("td", { text: category }),
          series.map((_, i) => h("td", {}, inputs[i][j])))))),
      h("p", { class: "hint", text: "Empty means no value. The chart is checked and drawn again by code, no model call. "
        + "The labels and series names stay as they were read." }),
      h("button", { type: "button", text: "Save the numbers", onclick: save })));
  };
  const imageEditor = (r) => {
    const prompt = h("textarea", { rows: 3, maxlength: 1000, value: defaultImagePrompt(r.slide), "aria-label": "Prompt for the new picture" });
    const status = h("p", { class: "hint", text: `Sent to ${state.imageProvider} / ${state.imageModel || "(no image model chosen)"} with the original picture. One paid call per picture.` });
    const generate = h("button", { type: "button", text: "Generate a new picture" });
    generate.onclick = async () => {
      generate.disabled = true;
      status.textContent = "Generating. This can take up to a minute.";
      const ok = await sendEdit({ action: "figure_image", figure: r.figure, repeat, prompt: prompt.value,
        provider: state.imageProvider, model: state.imageModel });
      generate.disabled = false;
      status.textContent = ok ? "Done. Choose it below to put it on the page." : $("runError").textContent;
    };
    const now = shownAs(r);
    const pictures = (made[r.figure] || []).map((e) => h("figure", { class: "newpic" },
      h("img", { src: `/api/runs/${run.id}/images/${e.image}`, alt: `New picture for ${r.figure}`, loading: "lazy" }),
      h("figcaption", { class: "hint", text: `${e.model}${e.cost !== null && e.cost !== undefined ? `, about $${e.cost}` : ""}: ${e.prompt}` }),
      now === "image:" + e.image ? h("span", { class: "badge pass", text: "On the page" })
        : h("button", { type: "button", class: "ghost", text: "Use this picture", onclick: () => choose(r, "image", e.image) })));
    return h("tr", {}, h("td", { colspan: 7 }, prompt, h("div", { class: "row" }, generate), status,
      pictures.length ? h("div", { class: "newpics" }, pictures) : null));
  };
  const open = Object.keys(chosen).length || Object.keys(numbers).length || Object.keys(made).length
    || state.editingFigure || state.imageFigure;
  return h("details", { class: "more", open: open ? true : null },
    h("summary", { text: head }),
    run.knobs.repeats > 1 ? h("p", { class: "hint", text: `Choices apply to repeat ${repeat}.` }) : null,
    h("div", { class: "tablewrap" }, h("table", {},
      h("thead", {}, h("tr", {}, ["Figure", "Slide", "Kind", "Result", "Labels", "Reason", "Shown as"].map((t) => h("th", { text: t })))),
      h("tbody", {}, records.flatMap((r) => [h("tr", {},
        [r.figure, String(r.slide), r.kind || "", r.status, numbers[r.figure] ? "edited" : r.labels || "",
          (r.cached ? "(cached) " : "") + (r.reason || "")]
          .map((t) => h("td", { text: t })),
        h("td", {}, choice(r), canEdit && isChart(r) ? toggle("editingFigure", r.figure) : null,
          canEdit && canImage(r) ? toggle("imageFigure", r.figure) : null)),
        state.editingFigure === r.figure && isChart(r) ? numbersEditor(r) : null,
        state.imageFigure === r.figure && canImage(r) ? imageEditor(r) : null].filter(Boolean))))));
}

/* Template mode: every slide of the run in one file (app/export.py), edits included, deleted slides left out. */
function deckLinks(run) {
  if (run.knobs.output_mode !== "template" || run.status === "running") return null;
  const repeat = run.knobs.repeats > 1 ? (state.variant[run.slides[0]] || 1) : 1;
  const base = `/api/runs/${run.id}/deck`;
  return h("p", { class: "row wrap" }, h("b", { text: "Download all slides:" }),
    h("a", { href: `${base}.pdf?repeat=${repeat}`, text: "PDF" }),
    h("a", { href: `${base}.pptx?repeat=${repeat}`, text: "PowerPoint (PPTX)",
      title: "One picture of each slide on a 16:9 slide. It looks like the page, but the text can not be edited." }),
    h("span", { class: "hint", text: "The PPTX slides are pictures, so their text can not be edited yet." }),
    run.knobs.repeats > 1 ? h("span", { class: "hint", text: `Repeat ${repeat}.` }) : null);
}

/* Use tools: how many tool calls the model made, by tool, and how many model requests they took. */
function toolLine(run, s) {
  if (!run.knobs.use_tools || run.knobs.output_mode === "raw_html") return null;
  const names = Object.entries(s.tool_calls_by_name || {}).filter(([, n]) => n).map(([name, n]) => `${name} ${n}`);
  return h("p", { class: "hint", text: `Tools: ${s.tool_calls || 0} tool call(s)`
    + (names.length ? ` (${names.join(", ")})` : "")
    + `${s.tool_errors ? `, ${s.tool_errors} with an error` : ""}, ${s.model_requests || 0} model requests`
    + ` for ${s.calls} model calls, ${s.tool_seconds || 0}s spent in the tools.` });
}

/* Failed calls and unusable replies, counted by type (app/errors.py). */
function errorLine(s) {
  const types = Object.values(s.error_types || {});
  if (!types.length) return null;
  return h("p", { class: "hint", text: "Errors by type: " + types.map((t) => `${t.label} ${t.count}`).join(", ") + "." });
}

function errorName(key) {
  const known = state.run.summary && state.run.summary.error_types && state.run.summary.error_types[key];
  return known ? known.label : key.replace(/_/g, " ");
}

function renderSummary() {
  const run = state.run;
  const panel = $("summaryPanel");
  const s = run.summary || {};
  if (run.status === "running" || !s.slides) { panel.hidden = true; return; }
  panel.hidden = false;
  const stat = (value, label) => h("div", { class: "stat" }, h("b", { text: value }), h("span", { text: label }));
  const stats = h("div", { class: "stats" },
    stat(`${s.passed} / ${s.slides}`, run.knobs.output_mode === "lesson" ? "lesson page(s) passed every check" : "slides passed every check"),
    stat(String(s.calls), `model calls${s.retries ? `, ${s.retries} retried` : ""}`),
    stat(`${s.input_tokens} / ${s.output_tokens}`, "tokens in / out"),
    stat(fmtCost(s.cost), "total cost"),
    stat(fmtCost(s.cost_per_pass), "cost per passed slide"),
    stat(`${s.model_seconds}s`, `model time (${s.wall_seconds}s in total)`),
    s.consistency_mean !== null && s.consistency_mean !== undefined
      ? stat(Math.round(s.consistency_mean * 100) + "%", "text consistency across repeats") : null);
  const rows = Object.values(s.checks || {}).map((c) => {
    const total = c.pass + c.fail + c.warn + c.skipped || 1;
    const seg = (cls, n) => h("div", { class: cls, style: `width:${100 * n / total}%` });
    const text = [`${c.pass} pass`, c.fail ? `${c.fail} fail` : null, c.warn ? `${c.warn} warning` : null,
      c.skipped ? `${c.skipped} skipped` : null].filter(Boolean).join(", ");
    return h("div", { class: "checkrow" }, h("span", { text: c.label }),
      h("div", { class: "meter" }, seg("p", c.pass), seg("w", c.warn), seg("f", c.fail)), h("span", { text }));
  });
  const browser = /^(msedge|chrome|chromium)$/.test(run.browser)
    ? `Layout measured in ${run.browser}.` : `Layout check skipped: ${run.browser}`;
  $("summary").replaceChildren(...[
    h("p", { class: "hint", text: `${run.provider} / ${run.model}, ${MODE_NAMES[run.knobs.output_mode] || run.knobs.output_mode} mode. ${browser}` }),
    deckLinks(run), stats, usageLine(s), timeLine(s), inputLine(run), diagramLine(run), toolLine(run, s), errorLine(s), ...rows,
    run.status !== "done" ? h("p", { class: "status error", text: run.error }) : null,
  ].filter(Boolean));
}

function renderResults() {
  const run = state.run;
  const bySlide = new Map();
  for (const result of run.results) {
    if (!bySlide.has(result.slide)) bySlide.set(result.slide, []);
    bySlide.get(result.slide).push(result);
  }
  const root = $("results");
  for (const number of [...bySlide.keys()].sort((a, b) => a - b)) {
    const variants = bySlide.get(number).sort((a, b) => a.repeat - b.repeat);
    if (!(number in state.variant)) state.variant[number] = variants[0].repeat;
    const signature = `${variants.length}|${state.variant[number]}|${state.openCheck[number] || ""}|${run.status === "running" ? "r" : "d"}|${state.lessonWidth || 0}|${editCount(run)}|${run.patch_preview ? run.patch_preview.at + run.patch_preview.prompt : ""}|${state.patchTarget || ""}`;
    if (state.rendered[number] === signature) continue;
    state.rendered[number] = signature;
    const card = number === 0 ? renderLessonCard(variants) : renderCard(number, variants);
    const old = root.querySelector(`[data-slide="${number}"]`);
    if (old) old.replaceWith(card);
    else {
      const after = [...root.children].find((el) => Number(el.dataset.slide) > number);
      if (after) root.insertBefore(card, after); else root.append(card);
    }
  }
}

/* Edits (app/edits.py): delete a section or a slide of a finished run. The page is built and
   checked again by code, with no model call. The run's summary keeps what the model did. */
function editCount(run) { return (run.edits || []).length; }

async function sendEdit(action) {
  const run = state.run;
  $("runError").textContent = "";
  try {
    const path = action === "undo" ? `/api/runs/${run.id}/edits/undo?repeat=${state.editRepeat}`
      : `/api/runs/${run.id}/edits`;
    showRun(await api(path, action === "undo" ? { method: "POST" }
      : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(action) }), false);
    return true;
  } catch (e) { $("runError").textContent = e.message; return false; }
}

function editTools(run, result) {
  if (run.status === "running") return null;
  const mine = (run.edits || []).filter((e) => e.repeat === result.repeat);
  if (!mine.length) return null;
  return h("span", { class: "row", style: "margin:0" },
    h("span", { class: "badge skipped", text: `${mine.length} edit${mine.length > 1 ? "s" : ""}` }),
    h("button", { type: "button", class: "ghost", text: "Undo last edit",
      onclick: () => { state.editRepeat = result.repeat; sendEdit("undo"); } }));
}

function editNotes(result) {
  return result.edited && result.edit_notes && result.edit_notes.length
    ? h("p", { class: "hint", text: "Edited, built and checked again with no model call: " + result.edit_notes.join(" ") }) : null;
}

/* Change with a prompt (app/patches.py): one prompt for one slide, then a preview to accept or reject.
   `target` is {slide: n} or {section: id}. The preview shows the original slides, the part as it is
   now and the proposed version side by side, with the checks of the whole page. */
function patchKey(target) { return target.section ? `section:${target.section}` : `slide:${target.slide}`; }

function patchButton(run, target) {
  if (run.status === "running") return null;
  const key = patchKey(target);
  return h("button", { type: "button", class: "ghost", text: state.patchTarget === key ? "Close" : "Change with a prompt",
    title: "The model gets your prompt and only this part. Code builds the page again and checks it. You see a preview first.",
    onclick: () => { state.patchTarget = state.patchTarget === key ? "" : key; renderResults(); } });
}

function patchPanel(run, result, target, slideNumbers, template) {
  if (state.patchTarget !== patchKey(target)) return null;
  const preview = run.patch_preview && run.patch_preview.repeat === result.repeat
    && patchKey(run.patch_preview) === patchKey(target) ? run.patch_preview : null;
  const prompt = h("textarea", { rows: 2, maxlength: 1000, value: state.patchPrompt || "",
    placeholder: "What to change, for example: put the three steps in a steps component",
    oninput: (e) => { state.patchPrompt = e.target.value; } });
  const status = h("p", { class: "hint", text: "Wording and structure only. The content must stay as on the slide, and colors or layout can not be asked for." });
  const ask = h("button", { type: "button", text: preview ? "Ask again" : "Preview the change" });
  ask.onclick = async () => {
    ask.disabled = true;
    status.textContent = "Asking the model, then checking the page. Failed checks are repaired as in a run.";
    try {
      showRun(await api(`/api/runs/${run.id}/patch`, { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...target, prompt: prompt.value, repeat: result.repeat }) }), false);
    } catch (e) { status.textContent = e.message; status.className = "status error"; ask.disabled = false; }
  };
  const box = h("div", { class: "patch" }, h("h4", { text: target.section ? `Change section ${target.section}` : `Change slide ${target.slide}` }),
    prompt, h("div", { class: "row" }, ask), status);
  if (!preview) return box;
  const v = encodeURIComponent(preview.at + preview.prompt);
  const frame = (which, title) => {
    const pane = h("div", { class: template ? "frame" : "patchframe" });
    const iframe = h("iframe", { src: `/api/runs/${run.id}/patch/${which}.html?v=${v}`, title, sandbox: "allow-scripts" });
    pane.append(iframe);
    if (template) scaleFrame(pane, iframe);
    return pane;
  };
  const sameDeck = state.deck && state.deck.id === run.deck_id;
  const originals = h("div", { class: "strip" }, (preview.slides || slideNumbers).map((n) => {
    const slide = sameDeck ? state.deck.slides.find((x) => x.number === n) : null;
    return slide && slide.image ? h("img", { src: `/api/decks/${run.deck_id}/slides/${n}.png`, alt: `Original slide ${n}` })
      : h("span", { class: "hint", text: `slide ${n}` });
  }));
  const passed = preview.status === "pass";
  const calls = preview.attempts.length;
  box.append(
    h("div", { class: "panes three" },
      h("div", { class: "pane" }, h("h4", { text: "Original slide" }), originals),
      h("div", { class: "pane" }, h("h4", { text: "Now" }), frame("before", "The part as it is now")),
      h("div", { class: "pane" }, h("h4", { text: "Proposed" }), preview.has_after ? frame("after", "The proposed change")
        : h("div", { class: "empty", text: "The reply could not be used." }))),
    h("p", { class: passed ? "status ok" : "status error", text: passed
      ? `Every check passed on the whole page (${calls} model call${calls > 1 ? "s" : ""}). Nothing outside this part changed.`
      : `The change still failed its checks after ${calls} model call${calls > 1 ? "s" : ""}, so the slide keeps its current version.` }),
    h("div", { class: "chips" }, preview.checks.map((c) => h("span", { class: `chip ${c.status}`, text: `${c.label}: ${c.status}` }))),
    passed ? null : h("ul", {}, preview.checks.filter((c) => c.status === "fail").flatMap((c) => c.findings.slice(0, 4))
      .map((f) => h("li", { text: f.detail }))),
    h("div", { class: "row" },
      passed ? h("button", { type: "button", text: "Accept", onclick: () => patchDecision(run, "accept") }) : null,
      h("button", { type: "button", class: "ghost", text: passed ? "Reject" : "Close and keep the slide",
        onclick: () => patchDecision(run, "reject") })));
  return box;
}

async function patchDecision(run, decision) {
  $("runError").textContent = "";
  try {
    showRun(await api(`/api/runs/${run.id}/patch/${decision}`, { method: "POST" }), false);
    state.patchTarget = ""; state.patchPrompt = "";
    renderResults();
  } catch (e) { $("runError").textContent = e.message; }
}

function scaleFrame(frame, iframe) {
  const apply = () => { iframe.style.transform = `scale(${frame.clientWidth / 1280})`; };
  new ResizeObserver(apply).observe(frame);
  apply();
}

function renderCard(number, variants) {
  const run = state.run;
  const result = variants.find((v) => v.repeat === state.variant[number]) || variants[0];
  const slide = state.deck && state.deck.id === run.deck_id ? state.deck.slides.find((s) => s.number === number) : null;
  const rerender = () => { delete state.rendered[number]; renderResults(); };

  const header = h("header", {},
    h("h3", { text: `Slide ${number}${slide && slide.title ? ": " + slide.title : ""}` }),
    h("div", { class: "row", style: "margin:0" },
      variants.length > 1 ? h("span", { class: "variants" }, "Repeat ", variants.map((v) =>
        h("button", { type: "button", class: "ghost" + (v.repeat === result.repeat ? " on" : ""), text: String(v.repeat),
          title: `Repeat ${v.repeat}: ${v.status}`,
          onclick: () => { state.variant[number] = v.repeat; state.openCheck[number] = ""; rerender(); } }))) : null,
      run.summary && run.summary.consistency && run.summary.consistency[number] !== undefined
        ? h("span", { class: "hint", text: `consistency ${Math.round(run.summary.consistency[number] * 100)}%` }) : null,
      editTools(run, result),
      result.deleted ? h("span", { class: "badge skipped", text: "Deleted" }) : h("span", { class: "badge " + result.status,
        text: result.status === "pass" ? "Passed" : result.status === "fail" ? "Failed checks" : "Model call failed" }),
      run.status !== "running" && run.knobs.output_mode === "template" && !result.deleted
        ? h("button", { type: "button", class: "ghost", text: "Delete slide",
          title: "Removes this slide and numbers the others again. No model call.",
          onclick: () => sendEdit({ action: "delete_slide", slide: number, repeat: result.repeat }) }) : null,
      run.knobs.output_mode === "template" && !result.deleted && result.spec ? patchButton(run, { slide: number }) : null));
  if (result.deleted) {
    return h("section", { class: "card", dataset: { slide: String(number) } }, header,
      h("p", { class: "hint", text: "Deleted by an edit. Undo last edit brings it back." }));
  }

  const original = h("div", { class: "frame" });
  if (slide && slide.image) original.append(h("img", { src: `/api/decks/${run.deck_id}/slides/${number}.png`, alt: `Original slide ${number}` }));
  else original.append(h("div", { class: "empty", text: "No image of the original slide" }));

  const generated = h("div", { class: "frame" });
  const base = `/api/runs/${run.id}/slides/${number}/${result.repeat}`;
  if (result.has_html) {
    const iframe = h("iframe", { src: `${base}/html?v=${editCount(run)}`, title: `Generated slide ${number}`, sandbox: "allow-scripts", loading: "lazy" });
    generated.append(iframe);
    scaleFrame(generated, iframe);
  } else {
    generated.append(h("div", { class: "empty", text: result.error
      ? (result.error_type ? `${errorName(result.error_type)}: ` : "") + result.error
      : "No slide could be built from the model reply." }));
  }

  return h("section", { class: "card", dataset: { slide: String(number) } }, header,
    h("div", { class: "panes" },
      h("div", { class: "pane" }, h("h4", { text: "Original" }), original),
      h("div", { class: "pane" }, h("h4", { text: "Generated" }), generated)),
    run.knobs.output_mode === "template" ? patchPanel(run, result, { slide: number }, [number], true) : null,
    editNotes(result), cardBody(number, result, base, rerender));
}

/* Checks, steps and raw replies. Shared by slide cards and the lesson card. */
function cardBody(number, result, base, rerender) {
  const body = h("div", { class: "cardbody" });
  const chips = h("div", { class: "chips" });
  const open = state.openCheck[number] || (result.checks.find((c) => c.status === "fail") || {}).name || "";
  for (const check of result.checks) {
    chips.append(h("button", {
      type: "button", class: `chip ${check.status}` + (check.name === open ? " open" : ""),
      text: `${check.label}: ${check.status}`, "aria-expanded": check.name === open ? "true" : "false",
      onclick: () => { state.openCheck[number] = check.name === open ? "none" : check.name; rerender(); },
    }));
  }
  body.append(chips);
  const shown = result.checks.find((c) => c.name === open);
  if (shown) {
    body.append(h("div", { class: "findings" }, h("b", { text: shown.summary }),
      shown.findings.length ? h("ul", {}, shown.findings.map((f) => h("li", { text: f.detail }))) : null));
  }
  if (result.attempts.length) {
    const steps = result.attempts.map((a) => {
      const name = (a.part ? `part ${a.part} ` : "") + (a.kind === "generate" ? "first attempt"
        : a.kind === "auto_fit" ? "automatic fit" : a.kind === "auto_nest" ? "automatic bullet structure"
        : a.kind === "join" ? "parts joined" : "repair");
      const fails = Object.values(a.checks).filter((v) => v === "fail").length;
      const cost = a.kind === "auto_fit" || a.kind === "auto_nest" || a.kind === "join" ? "no model call"
        : `${a.input_tokens} in, ${a.output_tokens} out, ${a.latency}s`
          + (a.first_token !== null && a.first_token !== undefined ? `, first words after ${a.first_token}s` : "")
          + (a.usage_estimated ? ", tokens estimated" : "") + (a.truncated ? ", cut off" : "")
          + (a.repair_input ? `, input ${a.repair_input}` : "")
          + (a.hidden_sections && a.hidden_sections.length
            ? `, failing section(s) ${a.hidden_sections.join(", ")} not shown to the model` : "")
          + (a.tool_calls && a.tool_calls.length
            ? `, ${a.rounds} requests, tools: ${a.tool_calls.map((t) => t.name + (t.error ? " (error)" : "")).join(", ")}` : "");
      const errors = (a.errors || []).map(errorName).join(", ");
      return `${name} (${fails} failing, ${cost}${errors ? ", " + errors : ""}${a.note ? ", " + a.note : ""})`;
    });
    body.append(h("div", { class: "attempts" }, h("b", { text: "Steps: " }), steps.join("  then  ")));
  }
  if (result.parts && result.parts.length) {
    body.append(h("div", { class: "attempts" }, h("b", { text: "Parts: " }), result.parts.map((p) =>
      `part ${p.part}, slides ${p.slides[0]} to ${p.slides[p.slides.length - 1]}: ${p.status}`
      + (p.recall !== null && p.recall !== undefined ? `, ${Math.round(p.recall * 100)}% of words kept` : "")
      + (p.truncated ? ", cut off" : "") + `, ${p.input_tokens} in, ${p.output_tokens} out`).join(".  ")));
  }
  const sent = result.attempts.find((a) => a.kind === "generate");
  body.append(h("details", { class: "more" }, h("summary", { text: "Model reply, slide spec and request settings" }),
    result.has_html ? h("p", {}, h("a", { href: base + "/html", target: "_blank", rel: "noopener", text: "Open the generated slide in a new tab" }),
      " . ", number === 0 ? h("a", { href: base + "/html?download=1", text: "Download as HTML" })
        : h("a", { href: base + "/pdf", text: "Download as PDF" }),
      result.has_screenshot ? [" . ", h("a", { href: base + "/png", target: "_blank", rel: "noopener", text: "Screenshot used by the checks" })] : null) : null,
    h("b", { text: "Settings actually sent to the provider" }), h("pre", { text: JSON.stringify(sent ? sent.sent : {}, null, 1) }),
    result.spec ? [h("b", { text: "Slide spec (what the model chose)" }), h("pre", { text: JSON.stringify(result.spec, null, 1) })] : null,
    h("b", { text: "Raw model reply" }), h("pre", { text: result.raw || "(empty)" }),
    result.attempts.filter((a) => a.raw && a.raw !== result.raw).flatMap((a) => [
      h("b", { text: `Earlier reply that was replaced (${a.kind === "generate" ? "first attempt" : "repair"})` }),
      h("pre", { text: a.raw })])));

  return body;
}

/* Lesson mode: one page built from several slides, previewed at phone, tablet or full width. */
function renderLessonCard(variants) {
  const number = 0;
  const run = state.run;
  const result = variants.find((v) => v.repeat === state.variant[number]) || variants[0];
  const rerender = () => { delete state.rendered[number]; renderResults(); };
  const base = `/api/runs/${run.id}/slides/0/${result.repeat}`;
  const sameDeck = state.deck && state.deck.id === run.deck_id;

  const header = h("header", {},
    h("h3", { text: `Lesson page from slide${run.slides.length > 1 ? "s" : ""} ${run.slides.join(", ")}` }),
    h("div", { class: "row", style: "margin:0" },
      variants.length > 1 ? h("span", { class: "variants" }, "Repeat ", variants.map((v) =>
        h("button", { type: "button", class: "ghost" + (v.repeat === result.repeat ? " on" : ""), text: String(v.repeat),
          title: `Repeat ${v.repeat}: ${v.status}`,
          onclick: () => { state.variant[number] = v.repeat; state.openCheck[number] = ""; rerender(); } }))) : null,
      editTools(run, result),
      h("span", { class: "badge " + result.status,
        text: result.status === "pass" ? "Passed" : result.status === "fail" ? "Failed checks" : "Model call failed" })));

  const canEdit = run.status !== "running" && !!result.spec;
  // With the original slides kept, a prompt changes one slide. Regrouped, it changes one section.
  const keepSlides = run.knobs.lesson_structure === "keep";
  const openTarget = (state.patchTarget || "").startsWith("section:") ? { section: state.patchTarget.slice(8) }
    : (state.patchTarget || "").startsWith("slide:") ? { slide: Number(state.patchTarget.slice(6)) } : null;
  const deletedSlides = new Set((run.edits || []).filter((e) => e.repeat === result.repeat && e.action === "delete_slide").map((e) => e.slide));
  const strip = h("div", { class: "strip" }, run.slides.map((n) => {
    const slide = sameDeck ? state.deck.slides.find((x) => x.number === n) : null;
    const picture = slide && slide.image
      ? h("img", { src: `/api/decks/${run.deck_id}/slides/${n}.png`, alt: `Original slide ${n}`, title: `Original slide ${n}`, loading: "lazy" })
      : h("span", { class: "hint", text: `slide ${n}` });
    if (!canEdit) return picture;
    return h("span", { class: "stripslide" }, picture, deletedSlides.has(n)
      ? h("span", { class: "hint", text: "deleted" })
      : [h("button", { type: "button", class: "ghost", text: `Delete slide ${n}`,
        title: "Removes every section shown with this slide. No model call.",
        onclick: () => sendEdit({ action: "delete_slide", slide: n, repeat: result.repeat }) }),
        keepSlides ? patchButton(run, { slide: n }) : null]);
  }));

  const view = h("div", { class: "lessonview" });
  if (result.has_html) {
    const width = state.lessonWidth || 0;
    view.append(h("div", { class: "row wrap" }, h("span", { class: "hint", text: "Preview as" }),
      LESSON_WIDTHS.map(([label, w]) => h("button", {
        type: "button", class: "ghost" + (w === width ? " on" : ""), text: w ? `${label} (${w} px)` : label,
        onclick: () => { state.lessonWidth = w; rerender(); } })),
      h("a", { href: base + "/html", target: "_blank", rel: "noopener", text: "Open in a new tab" }),
      h("a", { href: base + "/html?download=1", text: "Download as HTML", title: "The interactive page as one file, pictures included." })));
    if (run.knobs.lesson_layout === "slides") {
      view.append(h("p", { class: "hint", text: "Shown as slides. Click inside the page, then press Space or the arrow keys, or use Previous and Next." }));
    }
    view.append(h("iframe", { class: "lessonframe", src: `${base}/html?v=${editCount(run)}`, title: "Generated lesson page",
      sandbox: "allow-scripts", style: width ? `width:${width}px` : "" }));
  } else {
    view.append(h("p", { class: "status error", text: result.error
      ? (result.error_type ? `${errorName(result.error_type)}: ` : "") + result.error
      : "No page could be built from the model reply." }));
  }

  const sections = (result.spec && result.spec.sections) || [];
  const plan = sections.length ? h("div", { class: "plan" },
    h("h4", { text: "What the model chose, and why" }),
    h("div", { class: "tablewrap" }, h("table", {},
      h("tr", {}, ["", "Component", "Heading", "From slides", "Reason given by the model", ""].map((t) => h("th", { text: t }))),
      sections.map((section, index) => h("tr", {},
        h("td", { class: "num", text: String(index + 1) }),
        h("td", {}, h("span", { class: "badge skipped", text: section.component.replace("_", " ") })),
        h("td", { text: section.heading || "(continues the section above)" }),
        h("td", { text: (section.source_slides || []).join(", ") }),
        h("td", { class: "wraptext", text: section.reason || "" }),
        h("td", {}, canEdit && sections.length > 1 ? h("button", { type: "button", class: "ghost", text: "Delete",
          title: "Removes this section and numbers the others again. No model call.",
          // Plans saved before sections had ids get s1, s2, ... in order (lesson.with_ids).
          onclick: () => sendEdit({ action: "delete_section", section: section.id || `s${index + 1}`, repeat: result.repeat }) }) : null,
          canEdit && !keepSlides ? patchButton(run, { section: section.id || `s${index + 1}` }) : null)))))) : null;
  const sectionOf = (id) => sections.find((x, i) => (x.id || `s${i + 1}`) === id);
  const patch = canEdit && openTarget ? patchPanel(run, result, openTarget,
    openTarget.slide ? [openTarget.slide] : ((sectionOf(openTarget.section) || {}).source_slides || []), false) : null;

  return h("section", { class: "card", dataset: { slide: "0" } }, header,
    h("div", { class: "pane", style: "padding:12px 14px 0" }, h("h4", { text: "Original slides" }), strip),
    patch, view, videoPanel(run, result), editNotes(result), plan, cardBody(number, result, base, rerender));
}

/* Explainer video (app/video.py): the model writes a script for the lesson page, code checks it,
   then makes the voice, the frames, a player page and an MP4. Settings in "Explainer video". */
const VIDEO_KNOBS = ["video_voice", "video_max_slides", "video_max_seconds", "video_scene_words", "narration_strictness", "video_mp4"];

function videoPanel(run, result) {
  if (run.status === "running" || !result.has_html) return null;
  const video = run.video && run.video.repeat === result.repeat ? run.video : null;
  const status = h("p", { class: "hint", text: video ? "" : "A short narrated video of this page. Only for a small deck. "
    + "The voice says only what is on the slides, and the video is made only from a page that passed its checks." });
  const make = h("button", { type: "button", text: video ? "Make the video again" : "Make a video" });
  make.onclick = async () => {
    make.disabled = true;
    status.className = "hint";
    status.textContent = "Writing and checking the script, then the voice and the frames. This can take a minute.";
    const all = knobPayload();
    const knobs = Object.fromEntries(VIDEO_KNOBS.filter((k) => k in all).map((k) => [k, all[k]]));
    try {
      showRun(await api(`/api/runs/${run.id}/video`, { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ repeat: result.repeat, knobs }) }), false);
    } catch (e) { status.textContent = e.message; status.className = "status error"; make.disabled = false; }
  };
  const box = h("div", { class: "patch" }, h("h4", { text: "Explainer video" }), h("div", { class: "row" }, make), status);
  if (!video) return box;
  const v = encodeURIComponent(video.at);
  const calls = video.attempts.length;
  const passed = video.status === "pass";
  box.append(
    h("p", { class: passed ? "status ok" : "status error", text: passed
      ? `Script passed its checks (${calls} model call${calls > 1 ? "s" : ""}). ${video.scenes.length} scenes`
        + (video.seconds ? `, ${video.seconds} seconds` : "") + `, voice: ${video.voice}.`
      : video.note || `The script still failed its checks after ${calls} model call${calls > 1 ? "s" : ""}, so no video was made.` }),
    h("div", { class: "chips" }, video.checks.map((c) => h("span", { class: `chip ${c.status}`, text: `${c.label}: ${c.status}` }))),
    h("ul", {}, video.checks.filter((c) => c.status !== "pass").flatMap((c) => c.findings.slice(0, 4))
      .map((f) => h("li", { text: f.detail }))),
    passed && video.note ? h("p", { class: "hint", text: video.note }) : null);
  if (video.has_mp4) {
    box.append(h("video", { class: "lessonframe", controls: true, src: `/api/runs/${run.id}/video.mp4?v=${v}`, style: "height:auto;aspect-ratio:16/9" }));
  } else if (video.has_player) {
    box.append(h("iframe", { class: "lessonframe", src: `/api/runs/${run.id}/video.html?v=${v}`, title: "Explainer video player",
      sandbox: "allow-scripts" }));
  }
  if (video.has_player) {
    box.append(h("div", { class: "row wrap" },
      h("a", { href: `/api/runs/${run.id}/video.html?download=1`, text: "Download the player (HTML)" }),
      video.has_mp4 ? h("a", { href: `/api/runs/${run.id}/video.mp4`, text: "Download MP4" }) : null,
      h("a", { href: `/api/runs/${run.id}/video.srt`, text: "Download captions (.srt)" })));
  }
  if (video.scenes && video.scenes.length) {
    box.append(h("details", { class: "more" }, h("summary", { text: "Script" }),
      h("ol", {}, video.scenes.map((s) => h("li", { text: `Section ${s.section}: ${s.narration}`
        + (s.highlight && s.highlight.length ? `  [highlighted: ${s.highlight.join(" | ")}]` : "") })))));
  }
  return box;
}

/* ---------------------------------------------------------------- history */
async function refreshHistory() {
  const runs = await api("/api/runs");
  const table = $("history");
  const head = ["When", "Note", "Model", "Mode", "Temp", "Passed", "Colors", "Added", "Lost", "Footer", "Struct.", "Layout", "Close.", "Consist.", "Cost", ""];
  const pct = (value) => (value !== null && value !== undefined ? Math.round(value * 100) + "%" : "");
  const fails = (run, name) => {
    const c = ((run.summary || {}).checks || {})[name];
    return c ? String(c.fail) : "";
  };
  table.replaceChildren(h("tr", {}, head.map((t) => h("th", { text: t }))), ...runs.slice(0, 60).map((run) => {
    const s = run.summary || {};
    return h("tr", { class: state.run && state.run.id === run.id ? "current" : "" },
      h("td", { text: run.created.replace("T", " ") }),
      h("td", { text: run.label || "" }),
      h("td", { text: run.model, title: run.provider }),
      h("td", { text: MODE_NAMES[run.knobs.output_mode] || run.knobs.output_mode }),
      h("td", { class: "num", text: run.knobs.temperature === null ? "off" : String(run.knobs.temperature) }),
      h("td", { class: "num", text: s.slides ? `${s.passed} / ${s.slides}` : run.status }),
      h("td", { class: "num", text: fails(run, "colors") }), h("td", { class: "num", text: fails(run, "added_text") }),
      h("td", { class: "num", text: fails(run, "lost_text") }), h("td", { class: "num", text: fails(run, "footer_text") }),
      h("td", { class: "num", text: fails(run, "structure") }), h("td", { class: "num", text: fails(run, "layout") }),
      h("td", { class: "num", text: pct(s.closeness_mean), title: "How near the output is to the source: words, order and numbers" }),
      h("td", { class: "num", text: pct(s.consistency_mean) }),
      h("td", { class: "num", text: s.slides ? fmtCost(s.cost) : "" }),
      h("td", {},
        h("button", { type: "button", class: "ghost", text: "Open", onclick: () => openRun(run.id) }), " ",
        h("button", { type: "button", class: "ghost", text: "Use these settings", onclick: () => useSettings(run) })));
  }));
  if (!runs.length) table.append(h("tr", {}, h("td", { colSpan: head.length, text: "No runs yet." })));
}

async function openRun(id) {
  try {
    const run = await api(`/api/runs/${id}`);
    if (!state.deck || state.deck.id !== run.deck_id) {
      try { setDeck(await api(`/api/decks/${run.deck_id}`), false); } catch (_) { /* deck was removed */ }
    }
    showRun(run, true);
    $("summaryPanel").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) { $("runError").textContent = e.message; }
}

function useSettings(run) {
  applyKnobs(run.knobs);
  state.theme = { ...run.theme };
  state.provider = run.provider;
  state.model = run.model;
  renderProviders();
  renderKnobs();
  renderTheme();
  save();
  $("side").scrollTop = 0;
}

/* A saved checkbox list, plus any option that is ticked by default and did not exist when it was
   saved (such as the figure component). Settings saved before options were recorded get every
   default option they lack, once. */
function withNewOptions(knob, saved) {
  const value = saved.values[knob.key];
  if (knob.type !== "multi" || !Array.isArray(value)) return value;
  const known = (saved.options && saved.options[knob.key]) || [];
  return [...value, ...knob.default.filter((option) => !known.includes(option) && !value.includes(option))];
}

/* ------------------------------------------------------------------- init */
async function init() {
  state.config = await api("/api/config");
  resetKnobs();
  const saved = restore();
  if (saved) {
    for (const knob of state.config.knobs) {
      if (saved.values && knob.key in saved.values) state.values[knob.key] = withNewOptions(knob, saved);
      if (knob.optional && saved.enabled && knob.key in saved.enabled) state.enabled[knob.key] = saved.enabled[knob.key];
    }
    if (saved.theme) state.theme = { ...state.theme, ...saved.theme };
    if (saved.provider) state.provider = saved.provider;
    if (saved.model) state.model = saved.model;
    if (saved.imageProvider) state.imageProvider = saved.imageProvider;
    if (saved.imageModel) state.imageModel = saved.imageModel;
  }
  renderProviders();
  renderImageProviders();
  renderKnobs();
  renderPalettes();
  renderTheme();

  $("palette").addEventListener("change", (e) => {
    const palette = (state.config.palettes || []).find((p) => p.id === e.target.value);
    if (!palette) return;
    state.theme = { ...palette.theme };
    renderTheme();
    save();
  });
  $("provider").addEventListener("change", (e) => { state.provider = e.target.value; state.model = ""; $("modelCustom").value = ""; renderProviders(); save(); });
  $("modelSelect").addEventListener("change", () => { $("modelCustom").value = ""; updateModelHint(); save(); });
  $("modelCustom").addEventListener("input", () => { updateModelHint(); save(); });
  $("imageProvider").addEventListener("change", (e) => { state.imageProvider = e.target.value; state.imageModel = ""; $("imageModelCustom").value = ""; renderImageProviders(); save(); });
  $("imageModelSelect").addEventListener("change", () => { $("imageModelCustom").value = ""; updateImageHint(); save(); });
  $("imageModelCustom").addEventListener("input", () => { updateImageHint(); save(); });
  $("fetchModels").addEventListener("click", async () => {
    const hint = $("modelHint");
    hint.textContent = "Asking the provider for its model list.";
    try {
      const data = await api(`/api/providers/${state.provider}/models`);
      renderProviders(data.models);
      hint.textContent = `${data.models.length} models listed by the provider.`;
    } catch (e) { hint.textContent = e.message; }
  });
  // Other kinds of model (Cloudflare's image models) for reference only. They are shown as plain
  // text, never as options, because the lab can not run them yet.
  $("fetchReference").addEventListener("click", async () => {
    const box = $("referenceModels");
    box.replaceChildren(h("p", { class: "hint", text: "Asking the provider for its other models." }));
    try {
      const data = await api(`/api/providers/${state.provider}/reference-models`);
      box.replaceChildren(
        h("p", { class: "hint", text: "For reference only. The lab can not run these yet. See USABLE_MODELS.md for prices." }),
        ...Object.entries(data.groups).map(([task, names]) =>
          h("details", { class: "more" }, h("summary", { text: `${task} (${names.length})` }),
            h("ul", {}, names.map((name) => h("li", { text: name }))))));
    } catch (e) { box.replaceChildren(h("p", { class: "hint", text: e.message })); }
  });
  $("reloadProviders").addEventListener("click", async () => {
    state.config.providers = (await api("/api/config")).providers;
    renderProviders();
    renderImageProviders();
  });
  $("resetKnobs").addEventListener("click", () => { resetKnobs(); save(); renderKnobs(); });
  $("upload").addEventListener("click", uploadDeck);
  $("deleteDeck").addEventListener("click", deleteDeck);
  $("deckSelect").addEventListener("change", async (e) => {
    if (!e.target.value) return;
    try { setDeck(await api(`/api/decks/${e.target.value}`), false); $("deckStatus").textContent = ""; }
    catch (err) { $("deckStatus").textContent = err.message; $("deckStatus").className = "status error"; }
  });
  document.querySelectorAll("[data-pick]").forEach((button) => button.addEventListener("click", () => {
    if (!state.deck) return;
    const all = state.deck.slides.map((s) => s.number);
    const pick = button.dataset.pick;
    state.selected = new Set(pick === "all" ? all : pick === "first" ? all.slice(0, 3) : []);
    renderThumbs();
  }));
  $("useSuggested").addEventListener("click", () => {
    if (!state.deck) return;
    state.theme = { ...state.deck.suggested_theme };
    renderTheme();
    save();
  });
  $("run").addEventListener("click", startRun);
  $("stop").addEventListener("click", () => { if (state.run) api(`/api/runs/${state.run.id}/cancel`, { method: "POST" }); });

  await refreshDeckList();
  if (saved && saved.deckId) {
    try { setDeck(await api(`/api/decks/${saved.deckId}`), false); } catch (_) { /* deck no longer exists */ }
  }
  await refreshHistory();
}

init().catch((error) => { $("runError").textContent = "The lab could not start: " + error.message; });

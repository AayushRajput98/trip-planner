/* ============================================================================
   JOURNAL — the Journal tab: what actually happened each day, as short
   bullets with an optional time, place and kind (which picks the icon).
   Separate from the planned timetable on the Itinerary tab. Mirrors
   bookings.js's shape: fetch at boot, render into one container, wire clicks.
   ========================================================================== */
let JOURNAL = [];
let journalFilter = "";

const JOURNAL_KINDS = {
  travel: { label: "On the road", icon: "car",    color: "#3a6b8a" },
  food:   { label: "Food",        icon: "fork",   color: "var(--rust)" },
  coffee: { label: "Coffee",      icon: "cup",    color: "var(--jcoffee)" },
  sight:  { label: "Sights",      icon: "camera", color: "var(--green)" },
  stay:   { label: "Stay",        icon: "bed",    color: "var(--maroon)" },
  shop:   { label: "Shopping",    icon: "bag",    color: "var(--jshop)" },
  fun:    { label: "Fun",         icon: "sparkle", color: "var(--gold)" },
  note:   { label: "Note",        icon: "notes",  color: "var(--muted)" },
};

async function loadJournal() {
  JOURNAL = await Api.listJournal();
  renderJournal();
}

function jEsc(s) { return escapeHtml(s); }

function journalDateParts(iso) {
  const d = new Date(iso + "T00:00:00");
  if (isNaN(d)) return { wd: "", dm: iso || "" };
  return {
    wd: d.toLocaleDateString("en-IN", { weekday: "short" }).toUpperCase(),
    dm: d.toLocaleDateString("en-IN", { day: "numeric", month: "short" }),
  };
}

function journalRouteHtml(title) {
  const stops = (title || "").split(/\s*(?:→|->)\s*/).filter(Boolean);
  if (stops.length < 2) return `<div class="jtitle">${jEsc(title || "")}</div>`;
  return `<div class="jroute">${stops.map((s, i) =>
    `${i ? `<span class="jroute-arrow">${icon("arrowRight", 14)}</span>` : ""}<span class="jroute-stop">${jEsc(s)}</span>`
  ).join("")}</div>`;
}

function journalBulletHtml(b) {
  const k = JOURNAL_KINDS[b.kind] || JOURNAL_KINDS.note;
  const meta = [
    b.time ? `<span class="jtime">${icon("clock", 12)} ${jEsc(b.time)}</span>` : "",
    b.place ? `<span class="jplace">${icon("mapPin", 12)} ${jEsc(b.place)}</span>` : "",
  ].join("");
  return `
    <li class="jbullet" style="--k:${k.color}">
      <span class="jicon" title="${k.label}">${icon(k.icon, 15)}</span>
      <div class="jbody">
        ${meta ? `<div class="jmeta">${meta}</div>` : ""}
        <div class="jtext">${jEsc(b.text)}</div>
      </div>
    </li>`;
}

function journalEntryHtml(e, i) {
  const { wd, dm } = journalDateParts(e.date);
  const bullets = (e.bullets || []).filter(b => !journalFilter || b.kind === journalFilter);
  const places = new Set((e.bullets || []).map(b => b.place).filter(Boolean));
  return `
    <article class="jday" style="animation-delay:${Math.min(i, 6) * 60}ms">
      <header class="jday-head">
        <div class="jstamp">
          <span class="jstamp-day">${jEsc(e.dayRef || `Day ${i + 1}`)}</span>
          <span class="jstamp-date">${dm}</span>
          <span class="jstamp-wd">${wd}</span>
        </div>
        <div class="jday-main">
          ${journalRouteHtml(e.title)}
          <div class="jday-sub">${(e.bullets || []).length} moments${places.size ? ` · ${places.size} places` : ""}</div>
        </div>
        <div class="jday-actions">
          <button class="icon-btn jaddbtn" data-id="${e.id}" title="Add a bullet">${icon("plus", 15)}</button>
          <button class="icon-btn jeditbtn" data-id="${e.id}" title="Edit this day">${icon("pencil", 15)}</button>
          <button class="icon-btn jdelbtn" data-id="${e.id}" title="Delete this day">${icon("x", 15)}</button>
        </div>
      </header>
      ${e.highlight ? `<div class="jhighlight">${icon("star", 15)}<span><b>Best bit:</b> ${jEsc(e.highlight)}</span></div>` : ""}
      ${bullets.length
        ? `<ol class="jlist">${bullets.map(journalBulletHtml).join("")}</ol>`
        : `<p class="small jnone">${journalFilter ? "Nothing of this kind logged on this day." : "No bullets yet — add the first one."}</p>`}
    </article>`;
}

function renderJournal() {
  const all = JOURNAL.flatMap(e => e.bullets || []);
  $("#journalEmpty").hidden = JOURNAL.length > 0;
  $("#journalContent").hidden = JOURNAL.length === 0;
  if (!JOURNAL.length) return;

  const places = new Set(all.map(b => b.place).filter(Boolean));
  const counts = {};
  all.forEach(b => { counts[b.kind || "note"] = (counts[b.kind || "note"] || 0) + 1; });
  $("#journalStats").innerHTML = [
    [JOURNAL.length, JOURNAL.length === 1 ? "day logged" : "days logged"],
    [all.length, "moments"],
    [places.size, "places"],
    [(counts.food || 0) + (counts.coffee || 0), "food & coffee stops"],
  ].map(([n, l]) => `<div class="jstat"><span class="jstat-n">${n}</span><span class="jstat-l">${l}</span></div>`).join("");

  const kinds = Object.keys(JOURNAL_KINDS).filter(k => counts[k]);
  $("#journalFilter").innerHTML =
    `<button class="chipbtn ${journalFilter ? "" : "on"}" data-kind="">All</button>` +
    kinds.map(k => `<button class="chipbtn ${journalFilter === k ? "on" : ""}" data-kind="${k}">
      <span class="jchip-ico" style="color:${JOURNAL_KINDS[k].color}">${icon(JOURNAL_KINDS[k].icon, 13)}</span>${JOURNAL_KINDS[k].label} <span class="jchip-n">${counts[k]}</span></button>`).join("");

  // Newest day first — the day you're on is the one you'll be adding to.
  const ordered = JOURNAL.map((e, i) => [e, i]).reverse();
  $("#journalDays").innerHTML = ordered.map(([e, i]) => journalEntryHtml(e, i)).join("");
}

/* ---- Edit form: one small card per bullet ---- */
function journalRowHtml(b = {}) {
  return `
    <div class="jedit-row">
      <div class="jedit-top">
        <input type="text" data-f="time" placeholder="Time" value="${jEsc(b.time || "")}">
        <select data-f="kind">${Object.entries(JOURNAL_KINDS).map(([k, v]) =>
          `<option value="${k}" ${k === (b.kind || "note") ? "selected" : ""}>${v.label}</option>`).join("")}</select>
        <input type="text" data-f="place" placeholder="Place" value="${jEsc(b.place || "")}">
        <button type="button" class="icon-btn jrow-up" title="Move up">${icon("arrowUp", 13)}</button>
        <button type="button" class="icon-btn jrow-x" title="Remove">${icon("x", 13)}</button>
      </div>
      <input type="text" data-f="text" placeholder="What happened" value="${jEsc(b.text || "")}">
    </div>`;
}

function journalForm(entry, { focusNew = false } = {}) {
  const e = entry || {};
  const nextDay = `Day ${JOURNAL.length + 1}`;
  const rows = (e.bullets || []).map(journalRowHtml).join("") + (focusNew || !entry ? journalRowHtml() : "");
  openModal(entry ? `Edit ${e.dayRef || "journal day"}` : "Log a day", `
    <div class="grid g2">
      ${field("Date", "j_date", e.date || new Date().toISOString().slice(0, 10), "date")}
      ${field("Day label", "j_dayRef", e.dayRef || (entry ? "" : nextDay))}
    </div>
    ${field("Route / title (use → between stops)", "j_title", e.title || "")}
    ${field("Best bit (optional)", "j_highlight", e.highlight || "")}
    <div class="field"><label>Bullets</label><div id="j_rows">${rows}</div>
      <button type="button" class="btn secondary small" id="j_addrow">${icon("plus", 13)} Add bullet</button></div>
  `, async () => {
    const bullets = [...document.querySelectorAll("#j_rows .jedit-row")].map(r => {
      const get = f => r.querySelector(`[data-f="${f}"]`).value.trim();
      const b = { text: get("text"), kind: get("kind") };
      if (get("time")) b.time = get("time");
      if (get("place")) b.place = get("place");
      return b;
    }).filter(b => b.text);
    const date = $("#j_date").value;
    if (!date) throw new Error("Pick a date.");
    const body = {
      date,
      dayRef: $("#j_dayRef").value.trim() || null,
      title: $("#j_title").value.trim() || null,
      highlight: $("#j_highlight").value.trim() || null,
      bullets,
    };
    if (entry) await Api.updateJournalEntry(entry.id, body);
    else {
      Object.keys(body).forEach(k => body[k] === null && delete body[k]);
      await Api.addJournalEntry(body);
    }
    await loadJournal();
  });

  const rowsEl = $("#j_rows");
  $("#j_addrow").onclick = () => {
    rowsEl.insertAdjacentHTML("beforeend", journalRowHtml());
    rowsEl.lastElementChild.querySelector('[data-f="text"]').focus();
  };
  rowsEl.onclick = ev => {
    const row = ev.target.closest(".jedit-row");
    if (ev.target.closest(".jrow-x")) row.remove();
    else if (ev.target.closest(".jrow-up") && row.previousElementSibling) row.parentNode.insertBefore(row, row.previousElementSibling);
  };
  if (focusNew) setTimeout(() => rowsEl.lastElementChild?.querySelector('[data-f="text"]').focus(), 50);
}

function wireJournal() {
  $("#btnAddJournal").addEventListener("click", () => journalForm(null));
  $("#journalFilter").addEventListener("click", e => {
    const btn = e.target.closest("[data-kind]");
    if (!btn) return;
    journalFilter = btn.dataset.kind;
    renderJournal();
  });
  $("#journalDays").addEventListener("click", async e => {
    const btn = e.target.closest("button[data-id]");
    if (!btn) return;
    const entry = JOURNAL.find(j => j.id === btn.dataset.id);
    if (!entry) return;
    if (btn.classList.contains("jeditbtn")) journalForm(entry);
    else if (btn.classList.contains("jaddbtn")) journalForm(entry, { focusNew: true });
    else if (btn.classList.contains("jdelbtn")) {
      if (!(await confirmDialog(`Delete the journal for ${entry.dayRef || entry.date}? You can restore it from History.`))) return;
      try { await Api.deleteJournalEntry(entry.id); await loadJournal(); toast("Deleted."); }
      catch (err) { toast(err.message, true); }
    }
  });
}

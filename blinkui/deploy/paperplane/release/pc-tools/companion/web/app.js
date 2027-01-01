// BlinkUI Companion page. Talks only to the helper on this PC (same address), with the token from the URL.
const TOKEN = (location.hash.match(/t=([\w-]+)/) || [])[1] || sessionStorage.getItem("blinkui-t") || "";
sessionStorage.setItem("blinkui-t", TOKEN);
const $ = (s, el = document) => el.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const gb = n => n >= 1e9 ? (n / 1e9).toFixed(1) + " GB" : (n / 1e6).toFixed(0) + " MB";

async function api(path, body) {
  const r = await fetch(path, body === undefined ? { headers: { "X-Token": TOKEN } }
    : { method: "POST", headers: { "X-Token": TOKEN, "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const j = await r.json().catch(() => ({ error: "bad reply" }));
  if (!r.ok) throw new Error(r.status === 403 ? "This page lost its key: close it and start the Companion again." : j.error);
  return j;
}

const S = { card: null, screen: "card" };
const screens = {};

function setCard(c) {
  S.card = c;
  const p = $("#cardpill");
  p.textContent = c ? `${c.version} · ${c.path}` : "No card";
  p.classList.toggle("ok", !!c);
}

function show(name) {
  S.screen = name;
  document.querySelectorAll("#rail button").forEach(b => b.classList.toggle("on", b.dataset.screen === name));
  const m = $("#main");
  m.innerHTML = "";
  Promise.resolve(screens[name](m)).catch(e => { m.innerHTML += `<p class="err">${esc(e.message)}</p>`; });
}

// ---------- Card ----------
screens.card = m => S.card && !S.picking ? cardReport(m) : cardPicker(m);

async function cardPicker(m) {
  m.innerHTML = `<h1>Card</h1><p class="lead">Put your BlinkUI card in this PC. It shows up here as the GAMES drive.</p>
    <div id="cards" class="cardlist"><p class="muted">Looking for cards...</p></div>
    <div class="panel"><div class="row"><input type="text" id="manual" class="grow" placeholder="Or type the card's folder, e.g. E:\\ or /Volumes/GAMES">
    <button class="btn ghost" id="use">Use this folder</button><button class="btn ghost" id="again">Look again</button></div>
    <p class="err small" id="manerr"></p></div>`;
  $("#use").onclick = async () => {
    const r = await api("/api/card", { path: $("#manual").value });
    if (!r.ok) return $("#manerr").textContent = r.error;
    setCard(r.card); S.picking = false; show("card");
  };
  $("#again").onclick = () => show("card");
  const { cards } = await api("/api/cards");
  const box = $("#cards");
  if (!cards.length) { box.innerHTML = `<div class="panel muted">No card found. Check it is plugged in and opened as a drive, then press Look again.</div>`; return; }
  box.innerHTML = cards.map((c, i) => `<div class="panel" data-i="${i}"><div class="row">
      <div class="grow"><b>${esc(c.path)}</b> <span class="muted small">${esc(c.version)}</span><br>
      <span class="small muted">${gb(c.free)} free of ${gb(c.total)}</span></div>
      ${S.card && S.card.path === c.path ? '<span class="tag ok">In use</span>' : c.blinkui ? '<span class="tag">BlinkUI card</span>' : '<span class="tag warn">Not BlinkUI</span>'}
    </div></div>`).join("");
  box.querySelectorAll(".panel").forEach(el => el.onclick = async () => {
    const r = await api("/api/card", { path: cards[el.dataset.i].path });
    if (r.ok) { setCard(r.card); S.picking = false; show("card"); }
  });
}

const LEVEL = { bad: ["bad", "Fix this"], warn: ["warn", "Check"], info: ["", "Tip"] };
async function cardReport(m) {
  m.innerHTML = `<div class="row"><h1 class="grow">Card</h1><button class="btn ghost" id="pick">Change card</button><button class="btn ghost" id="recheck">Check again</button></div>
    <p class="lead">${esc(S.card.version)} on ${esc(S.card.path)} · ${gb(S.card.free)} free</p><div id="rep"><p class="muted">Checking the card...</p></div>`;
  $("#pick").onclick = () => { S.picking = true; show("card"); };
  $("#recheck").onclick = () => show("card");
  const r = await api("/api/check");
  const s = r.summary;
  const okAll = !r.problems.length;
  let h = `<div class="panel"><div class="row"><div class="grow"><b>${s.games}</b> games in <b>${s.systems}</b> systems</div>
    ${okAll ? '<span class="tag ok">All good</span>' : `${s.bad ? `<span class="tag bad">${s.bad} to fix</span>` : ""} ${s.warn ? `<span class="tag warn">${s.warn} to check</span>` : ""}`}</div></div>`;
  if (r.problems.length) {
    h += `<h2>What to do</h2>` + r.problems.map(p => `<div class="panel"><div class="row"><span class="tag ${LEVEL[p.level][0]}">${LEVEL[p.level][1]}</span>
      <div class="grow">${esc(p.text)}</div>${p.fix ? `<button class="btn" data-fix="${p.fix.id}">${esc(p.fix.label)}</button>` : ""}</div></div>`).join("");
  }
  if (r.bios.length) {
    const st = { ok: ["ok", "OK"], bad: ["bad", "Wrong file"], missing: ["bad", "Missing"], optional: ["", "Optional, not added"] };
    h += `<h2>BIOS</h2><div class="panel"><table><tr><th>System</th><th>Files (in ${"Bios"})</th><th></th></tr>` + r.bios.map(b => `<tr><td>${esc(b.name)}</td>
      <td class="small">${b.files.map(f => `${f.status === "ok" ? "✓" : f.status === "bad" ? "✗" : "·"} ${esc(f.name)}${f.optional ? ' <span class="muted">(optional)</span>' : ""}`).join("<br>")}<br><span class="muted">${esc(b.folder)}</span></td>
      <td><span class="tag ${st[b.status][0]}">${st[b.status][1]}</span></td></tr>`).join("") + `</table></div>`;
  }
  const withGames = r.systems.filter(x => x.games);
  h += `<h2>Systems</h2><div class="panel">` + (withGames.length ? `<table><tr><th>Folder</th><th>Games</th><th></th></tr>` + withGames.map(x => `<tr><td>${esc(x.folder)}</td><td>${x.games}</td>
      <td>${x.issues ? `<span class="tag warn">${x.issues} odd file(s)</span>` : ""}</td></tr>`).join("") + `</table>` : `<p class="muted">No games yet. Open the card's Roms folder and drop games into the system folders (see the Guide).</p>`)
    + `<p class="small muted">${r.systems.length - withGames.length} empty folders are hidden on the device.</p></div>`;
  $("#rep").innerHTML = h;
  m.querySelectorAll("[data-fix]").forEach(b => b.onclick = async () => {
    b.disabled = true;
    const x = await api("/api/fix", { id: b.dataset.fix });
    if (!x.ok) { b.insertAdjacentHTML("afterend", `<span class="err small">${esc(x.error)}</span>`); return; }
    show("card");
  });
}

// ---------- later steps ----------

// ---------- Sets ----------
const SETLABEL = { ok: ["ok", "right set"], renamed: ["", "good, renamed"], unknown: ["warn", "not in the list"], needs_parent: ["warn", "needs parent zip"],
  incomplete: ["bad", "files missing"], wrong_version: ["bad", "other version"], move: ["bad", "wrong folder"], bad: ["bad", "damaged"], files: ["", "files"] };
screens.sets = async m => {
  if (!S.card) { m.innerHTML = `<h1>Sets</h1><div class="panel muted">Choose a card first (Card screen).</div>`; return; }
  m.innerHTML = `<h1>Sets</h1><p class="lead">Checks that your game files are the versions BlinkUI's emulators expect (see Guide > romsets).
    Cartridge games against No-Intro, discs against Redump names, arcade zips file by file against the emulator's own list.</p>
    <div class="panel"><div class="row"><div class="grow small muted">Needs internet the first time (downloads the lists, about 25 MB). Reads every game file, so a full card takes a few minutes.</div>
    <button class="btn" id="sgo">Check my sets</button></div><div id="sjob"></div></div><div id="sres"></div>`;
  const run = async () => {
    $("#sgo").disabled = true;
    const r = await api("/api/sets/start", {});
    if (!r.ok) { $("#sjob").innerHTML = `<p class="err">${esc(r.error)}</p>`; return; }
    poll();
  };
  const poll = async () => {
    let st;
    for (;;) {
      st = await api("/api/sets/status");
      if (!$("#sjob")) return;
      $("#sjob").innerHTML = st.phase === "checking" ? `<p class="small">${esc(st.step || "Starting")}... ${st.done} of ${st.total || "?"} files</p>${bar(st.done, st.total)}` : "";
      if (st.phase !== "checking") break;
      await sleep(800);
    }
    $("#sgo").disabled = false;
    if (st.phase === "error") { $("#sjob").innerHTML = `<p class="err">${esc(st.error)}</p>`; return; }
    if (st.phase === "done") showSets(st);
  };
  $("#sgo").onclick = run;
  const st = await api("/api/sets/status");
  if (st.phase === "checking") { $("#sgo").disabled = true; poll(); } else if (st.phase === "done") showSets(st);
};

function showSets(st) {
  $("#sres").innerHTML = st.folders.length ? st.folders.map(f => `<div class="panel"><div class="row"><b class="grow">${esc(f.folder)}</b><span class="muted small">${esc(f.kind)}</span></div>
    <div class="row small" style="margin:6px 0">${Object.entries(f.counts).map(([k, v]) => `<span class="tag ${(SETLABEL[k] || [""])[0]}">${v} ${(SETLABEL[k] || [k, k])[1]}</span>`).join(" ")}</div>
    ${f.items.length ? `<details ${f.items.some(i => i.level === "bad") ? "open" : ""}><summary class="small">${f.items.length} to look at</summary><table>${f.items.map(i => `<tr><td class="small">${esc(i.file)}</td><td class="small">${esc(i.text)}</td>
      <td>${i.fix ? `<button class="btn small" data-sfix="${i.fix.id}">${esc(i.fix.label)}</button>` : ""}</td></tr>`).join("")}</table></details>` : ""}</div>`).join("")
    : `<div class="panel muted">No games to check yet.</div>`;
  document.querySelectorAll("[data-sfix]").forEach(b => b.onclick = async () => {
    b.disabled = true;
    const x = await api("/api/fix", { id: b.dataset.sfix });
    b.replaceWith(Object.assign(document.createElement("span"), { className: x.ok ? "tag ok" : "err small", textContent: x.ok ? "Moved" : x.error }));
  });
}

// ---------- Game info ----------
const sleep = ms => new Promise(r => setTimeout(r, ms));
const bar = (a, b) => `<div class="bar"><i style="width:${b ? Math.round(100 * a / b) : 0}%"></i></div>`;
screens.info = async m => {
  if (!S.card) { m.innerHTML = `<h1>Game info</h1><div class="panel muted">Choose a card first (Card screen).</div>`; return; }
  const c = await api("/api/info/coverage"), sv = c.saved;
  const rows = Object.entries(c.coverage).sort((a, b) => b[1].games - a[1].games);
  m.innerHTML = `<h1>Game info</h1><p class="lead">Fills the info screen (press SELECT on a game): box art, year, maker, genre and a description.</p>
  <div class="panel"><h3 style="margin-top:0">Where to get it</h3>
    <label class="opt"><input type="radio" name="src" value="screenscraper" ${c.ss_enabled ? "" : "disabled"}> <b>ScreenScraper</b> <span class="muted small">best: descriptions and art for every system. Free account at screenscraper.fr.${c.ss_enabled ? "" : " Coming soon."}</span></label>
    <div class="sub" data-for="screenscraper"><input type="text" id="ssu" placeholder="ScreenScraper user name" value="${esc(sv.ss_user)}"> <input type="password" id="ssp" placeholder="${sv.ss_pass ? "saved password" : "password"}"></div>
    <label class="opt"><input type="radio" name="src" value="libretro" checked> <b>libretro</b> <span class="muted small">no account: year, maker, genre, players, box art. Descriptions for PlayStation and PSP only.</span></label>
    <label class="opt"><input type="radio" name="src" value="gamelist"> <b>gamelist.xml</b> <span class="muted small">from Skraper, ES-DE, Batocera: one in each system folder on the card, or your ES-DE folder.</span></label>
    <div class="sub" data-for="gamelist"><input type="text" id="esde" class="grow" placeholder="ES-DE folder (leave empty if the gamelist.xml files are on the card)"></div>
    <label class="opt"><input type="radio" name="src" value="romm"> <b>RomM</b> <span class="muted small">your own RomM server.</span></label>
    <div class="sub" data-for="romm"><input type="text" id="rurl" placeholder="http://192.168.1.5:8080" value="${esc(sv.romm_url)}"> <input type="text" id="ruser" placeholder="user" value="${esc(sv.romm_user)}"> <input type="password" id="rpass" placeholder="${sv.romm_secret ? "saved password" : "password or API token"}"></div>
    <div class="row" style="margin-top:12px"><label class="small"><input type="checkbox" id="force"> Redo games that already have info</label>
    <label class="small"><input type="checkbox" id="remember" checked> Remember my login on this PC</label><span class="grow"></span><button class="btn" id="go">Find game info</button></div>
    <div id="job"></div></div>
  <h2>On the card now</h2><div class="panel">${rows.length ? `<table><tr><th>Folder</th><th>Games</th><th>Info</th><th>Picture</th></tr>${rows.map(([f, x]) => `<tr><td>${esc(f)}</td><td>${x.games}</td>
    <td>${x.info}/${x.games} ${bar(x.info, x.games)}</td><td>${x.art}/${x.games} ${bar(x.art, x.games)}</td></tr>`).join("")}</table>` : '<p class="muted">No games on the card yet.</p>'}</div>`;
  const sync = () => { const v = m.querySelector("[name=src]:checked").value; m.querySelectorAll(".sub").forEach(d => d.style.display = d.dataset.for === v ? "flex" : "none"); };
  m.querySelectorAll("[name=src]").forEach(r => r.onchange = sync); sync();
  $("#go").onclick = () => runInfo(m);
};

async function runInfo(m) {
  const src = m.querySelector("[name=src]:checked").value, job = $("#job"), go = $("#go");
  const rp = $("#rpass").value, opts = {
    screenscraper: { user: $("#ssu").value, password: $("#ssp").value },
    libretro: {}, gamelist: { esde: $("#esde").value },
    romm: { url: $("#rurl").value, user: $("#ruser").value, [rp.length > 40 ? "token" : "password"]: rp } }[src];
  go.disabled = true;
  const r = await api("/api/info/start", { source: src, opts, force: $("#force").checked, remember: $("#remember").checked });
  if (!r.ok) { job.innerHTML = `<p class="err">${esc(r.error)}</p>`; go.disabled = false; return; }
  let st;
  for (;;) {
    st = await api("/api/info/status");
    job.innerHTML = `<p class="small">Looking up games... ${st.done} of ${st.total || "?"}</p>${bar(st.done, st.total)}`;
    if (st.phase !== "finding") break;
    await sleep(700);
  }
  if (st.phase === "error") { job.innerHTML = `<p class="err">${esc(st.error)}</p>`; go.disabled = false; return; }
  const t = Object.values(st.stats).reduce((a, x) => ({ games: a.games + x.games, found: a.found + x.found, art: a.art + x.art, had: a.had + x.had }), { games: 0, found: 0, art: 0, had: 0 });
  const skipped = $("#force").checked ? 0 : t.had;
  job.innerHTML = `<p>Found info for <b>${t.found}</b> games (${t.art} with a picture)${skipped ? `, ${skipped} already had info and were left alone` : ""}.
    ${t.games - t.found - skipped > 0 ? `<span class="muted">${t.games - t.found - skipped} not found: usually renamed files; those keep showing "No info yet".</span>` : ""}</p>
    ${t.found ? '<button class="btn" id="write">Write to card</button>' : ""}`;
  go.disabled = false;
  if (!t.found) return;
  $("#write").onclick = async () => {
    $("#write").disabled = true; go.disabled = true;
    const w = await api("/api/info/write", {});
    if (!w.ok) { job.innerHTML += `<p class="err">${esc(w.error)}</p>`; return; }
    let done = 0, failed = 0; const todo = [...w.arts];
    const tick = () => job.innerHTML = `<p class="small">Details written. Pictures: ${done + failed} of ${w.arts.length}${failed ? ` (${failed} could not be fetched)` : ""}</p>${bar(done + failed, w.arts.length)}`;
    tick();
    const worker = async () => {
      while (todo.length) {
        const i = todo.shift();
        try {
          const res = await fetch("/api/info/art/" + i, { headers: { "X-Token": TOKEN } });
          if (!res.ok) throw new Error();
          const png = await artToPng(await res.arrayBuffer());
          const up = await fetch("/api/info/art/" + i, { method: "POST", headers: { "X-Token": TOKEN }, body: png });
          if (!up.ok) throw new Error();
          done++;
        } catch { failed++; }
        tick();
      }
    };
    await Promise.all([worker(), worker(), worker(), worker()]);
    job.innerHTML = `<p><span class="tag ok">Done</span> ${w.arts.length - failed} pictures and all details are on the card. Eject the card before taking it out.</p>`;
    setTimeout(() => show("info"), 2500);
  };
}

// ---------- Collections ----------
screens.collections = async m => {
  if (!S.card) { m.innerHTML = `<h1>Collections</h1><div class="panel muted">Choose a card first (Card screen).</div>`; return; }
  const r = await api("/api/coll/sources");
  m.innerHTML = `<h1>Collections</h1><p class="lead">Curated lists (best of, genres, series) shown under Collections on the device, made only from the games you have.</p>
    ${r.sources.map(s => `<div class="panel"><label class="row"><input type="checkbox" class="src" value="${esc(s.id)}" checked>
      <b class="grow">${esc(s.name)}</b><span class="tag">${s.kind === "yours" ? "your source" : "built in"}</span></label>
      <p class="small">${esc(s.about)}</p>
      <p class="small muted">${Object.entries(s.systems).map(([k, v]) => `${esc(k)} (${v})`).join(" · ")}<br>
      Credit: ${s.credits.map(esc).join("; ")}. ${s.url ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.url)}</a>` : ""} ${s.licence ? `· Licence: ${esc(s.licence)}` : ""}</p></div>`).join("")}
    ${r.errors.length ? `<p class="err small">Could not read: ${r.errors.map(esc).join("; ")}</p>` : ""}
    <div class="panel"><div class="row"><label class="small"><input type="checkbox" id="mature"> Include games marked Mature (arcade)</label><span class="grow"></span>
      <button class="btn" id="plan">Find my games in these lists</button></div><div id="cjob"></div></div>
    <div class="panel small"><div class="row"><div class="grow">${r.ours ? `${r.ours} lists made by the Companion are on the card now.` : "No Companion lists on the card yet."}
      Lists you made yourself are never changed.</div>${r.ours ? '<button class="btn ghost" id="rm">Remove Companion lists</button>' : ""}</div>
      <p class="muted">Add your own source: put a source file (same format as the built-in ones, see Guide > collections) in
      <code>${esc(r.user_dir)}</code> <button class="btn ghost small" id="open">Open folder</button></p></div>`;
  $("#open").onclick = () => api("/api/coll/open-folder", {});
  if ($("#rm")) $("#rm").onclick = async () => { const x = await api("/api/coll/remove", {}); alertBox(`Removed ${x.removed} lists.`); show("collections"); };
  $("#plan").onclick = async () => {
    const chosen = [...m.querySelectorAll(".src:checked")].map(x => x.value), box = $("#cjob");
    $("#plan").disabled = true;
    box.innerHTML = `<p class="small muted">Matching your games (the first time reads every file, this can take a minute)...</p>`;
    const p = await api("/api/coll/plan", { chosen, mature: $("#mature").checked });
    $("#plan").disabled = false;
    if (!p.ok) { box.innerHTML = `<p class="err">${esc(p.error)}</p>`; return; }
    if (!p.total) { box.innerHTML = `<p>None of these lists has enough of your games yet (most need 5). Add more games and try again.</p>`; return; }
    box.innerHTML = `<table><tr><th>Lists</th><th>Count</th><th>Your games in them</th></tr>${p.groups.map(g => `<tr><td>${esc(g[0])}</td><td>${g[1]}</td><td>${g[2]}</td></tr>`).join("")}</table>
      <p class="small muted">Writing replaces earlier Companion lists, so lists that no longer fit are removed.</p><button class="btn" id="cw">Write ${p.total} lists to card</button>`;
    $("#cw").onclick = async () => {
      $("#cw").disabled = true;
      const w = await api("/api/coll/write", {});
      box.innerHTML = w.ok ? `<p><span class="tag ok">Done</span> ${w.written} lists written${w.kept ? `, ${w.kept} of your own with the same name left alone` : ""}. Eject the card before taking it out.</p>` : `<p class="err">${esc(w.error)}</p>`;
    };
  };
};
function alertBox(t) { const d = document.createElement("div"); d.className = "toast"; d.textContent = t; document.body.append(d); setTimeout(() => d.remove(), 3000); }

// ---------- Update ----------
screens.update = async m => {
  if (!S.card) { m.innerHTML = `<h1>Update</h1><div class="panel muted">Choose a card first (Card screen).</div>`; return; }
  const u = await api("/api/update/info");
  const latest = u.latest ? `Newest: <b>${esc(u.latest.tag)}</b> ${u.newer ? '<span class="tag warn">update available</span>' : '<span class="tag ok">you have the newest</span>'}
      ${u.latest.url ? `<a href="${esc(u.latest.url)}" target="_blank" rel="noopener">what's new</a>` : ""}`
    : u.latest_error ? `<span class="err small">Could not check for updates: ${esc(u.latest_error)}</span>` : `<span class="muted small">Download new versions from the BlinkUI Releases page.</span>`;
  const d = u.disk;
  m.innerHTML = `<h1>Update</h1><p class="lead">Puts a new BlinkUI version on the card. Your games, saves and settings stay on the card.</p>
    <div class="panel"><div class="row"><div class="grow">On the card: <b>${esc(u.card_version)}</b></div><div>${latest}</div></div></div>
    <div class="panel"><h3 style="margin-top:0">1. Back up your saves</h3>
      <p class="small muted">Copies saves, save states, settings, your collections and BIOS files to this PC. Games are not copied (they are not touched).</p>
      <div class="row"><input type="text" id="bdest" class="grow" value="${esc(u.backup_root)}"><button class="btn" id="bgo">${u.backup ? "Back up again" : "Back up"}</button></div>
      <div id="bres" class="small">${u.backup ? `<span class="tag ok">Backed up</span> ${u.backup.files} files to ${esc(u.backup.dest)}` : ""}</div></div>
    <div class="panel"><h3 style="margin-top:0">2. The new version</h3>
      <p class="small muted">Download <code>blinkui-rg28xx-&lt;version&gt;.img.xz</code> (and its .sha256) from the Releases page${u.latest && u.latest.image ? ` (<a href="${esc(u.latest.image)}">direct link</a>)` : ""}, then type or paste where you saved it.</p>
      <input type="text" id="img" style="width:100%" placeholder="e.g. C:\\Users\\you\\Downloads\\blinkui-rg28xx-v0.2.0.img.xz"></div>
    <div class="panel"><h3 style="margin-top:0">3. Update the card</h3>
      ${d && d.system ? `<p class="err small">The card folder is on this computer's own system disk (${esc(d.name)}), not on an SD card. Update card only works on a real card.</p>` : d ? `<p class="small">The card is <b>${esc(d.name)}</b>, ${gb(d.size)} (${esc(d.device)})${d.removable ? "" : ' <span class="tag warn">not marked removable: make sure this is the SD card</span>'}.</p>
      <label class="small"><input type="checkbox" id="sure"> Yes, this is my BlinkUI card. Close any windows showing the card first.</label>
      <div class="row" style="margin-top:10px"><span class="grow small muted">Your computer will ask for an admin password or permission: that is needed to write to the card.</span>
      <button class="btn" id="ugo" disabled>Update card</button></div>` : `<p class="err small">${esc(u.disk_error || "Could not find the card's disk.")}</p>`}
      <div id="ures"></div></div>`;
  $("#bgo").onclick = async () => {
    $("#bgo").disabled = true; $("#bres").textContent = "Copying...";
    const r = await api("/api/update/backup", { dest: $("#bdest").value });
    $("#bgo").disabled = false;
    $("#bres").innerHTML = r.ok ? `<span class="tag ok">Backed up</span> ${r.files} files to ${esc(r.dest)}` : `<span class="err">${esc(r.error)}</span>`;
    u.backup = r.ok ? r : null; ready();
  };
  const ready = () => { if ($("#ugo")) $("#ugo").disabled = !($("#sure").checked && u.backup && $("#img").value.trim()); };
  if ($("#sure")) { $("#sure").onchange = ready; $("#img").oninput = ready; }
  if ($("#ugo")) $("#ugo").onclick = async () => {
    $("#ugo").disabled = true;
    const r = await api("/api/update/start", { image: $("#img").value, device: d.device });
    if (!r.ok) { $("#ures").innerHTML = `<p class="err">${esc(r.error)}</p>`; $("#ugo").disabled = false; return; }
    const words = { preparing: "Checking the image", waiting: "Waiting for you to allow it (admin prompt)", checking: "Checking the card", writing: "Writing", verifying: "Checking what was written" };
    for (;;) {
      const st = await api("/api/update/status");
      if (!$("#ures")) return;
      if (st.phase === "done") { $("#ures").innerHTML = `<p><span class="tag ok">Updated</span> Eject the card, put it in the device and turn it on. Your games are all still there.</p>`; return; }
      if (st.phase === "error") { $("#ures").innerHTML = `<p class="err">${esc(st.error)}</p><p class="small muted">Nothing on the card's GAMES part was touched. Your backup is on this PC.</p>`; $("#ugo").disabled = false; return; }
      $("#ures").innerHTML = `<p class="small">${esc(st.note || words[st.phase] || st.phase)}...</p>${st.total ? bar(st.done, st.total) : ""}`;
      await sleep(1000);
    }
  };
};

// ---------- Guide (renders the release docs) ----------
function md(text) {
  const inline = s => esc(s).replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>")
    .replace(/\[([^\]]+)\]\(([^)]+)\)/g, (_, t, h) => /^[\w-]+\.md$/.test(h) ? `<a href="#" data-doc="${h.slice(0, -3)}">${t}</a>` : `<a href="${h}" target="_blank" rel="noopener">${t}</a>`);
  const out = []; let list = null, table = null;
  const flush = () => { if (list) { out.push(`</${list}>`); list = null; } if (table) { out.push("</table>"); table = null; } };
  for (const line of text.split("\n")) {
    let mm;
    if ((mm = line.match(/^(#{1,3}) (.*)/))) { flush(); out.push(`<h${mm[1].length}>${inline(mm[2])}</h${mm[1].length}>`); }
    else if (/^\|/.test(line)) {
      const cells = line.replace(/^\||\|$/g, "").split("|").map(c => c.trim());
      if (cells.every(c => /^:?-+:?$/.test(c))) continue;
      if (!table) { flush(); out.push("<table>"); table = "th"; } else table = "td";
      out.push("<tr>" + cells.map(c => `<${table}>${inline(c)}</${table}>`).join("") + "</tr>");
    }
    else if ((mm = line.match(/^\s*(?:(-)|\d+\.) (.*)/))) { const t = mm[1] ? "ul" : "ol"; if (list !== t) { flush(); out.push(`<${t}>`); list = t; } out.push(`<li>${inline(mm[2])}</li>`); }
    else if (/^\s+\S/.test(line) && list) { out[out.length - 1] = out[out.length - 1].replace(/<\/li>$/, " " + inline(line.trim()) + "</li>"); }
    else if (!line.trim()) flush();
    else { if (list || table) flush(); out.push(`<p>${inline(line)}</p>`); }
  }
  flush();
  return out.join("\n").replace(/<\/p>\n<p>/g, " ");
}

screens.guide = async (m, name = "guide") => {
  const { docs } = await api("/api/docs");
  const d = await api("/api/doc/" + name);
  m.innerHTML = `<div class="doctabs">${docs.map(n => `<button class="btn ghost small" data-doc="${n}">${n.replace(/-/g, " ")}</button>`).join("")}</div><div class="doc">${md(d.text)}</div>`;
  m.querySelectorAll("[data-doc]").forEach(el => el.onclick = e => { e.preventDefault(); m.innerHTML = ""; screens.guide(m, el.dataset.doc); });
};

// ---------- start ----------
document.querySelectorAll("#rail button").forEach(b => b.onclick = () => show(b.dataset.screen));
api("/api/hello").then(h => { $("#ver").textContent = "v" + h.version; setCard(h.card); show(h.card ? "card" : "card"); })
  .catch(e => { $("#main").innerHTML = `<p class="err">${esc(e.message)}</p>`; });

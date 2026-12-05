// Shared helpers: nav, server status, lightbox, toast, CLI command builder.
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

function header(active) {
  const pages = [["index.html", "Generate"], ["examples.html", "Examples"], ["setup.html", "Setup"], ["help.html", "Help"]];
  document.body.insertAdjacentHTML("afterbegin", `
    <header class="top">
      <a class="brand" href="index.html" aria-label="MintUI home">
        <img src="brand/mark.svg" alt=""><span class="wm">Mint<b>UI</b></span><span class="tagline">local image generation</span></a>
      <nav>${pages.map(([h, t]) => `<a href="${h}" class="${h === active ? "on" : ""}">${t}</a>`).join("")}</nav>
      <button class="status" id="status" title="sd-server connection, click to change">
        <span class="dot" id="dot"></span><span id="statusText">checking…</span></button>
    </header>
    <dialog id="cfgDlg"><form method="dialog">
      <h1 style="font-size:18px">sd-server connection</h1>
      <p class="sub" style="margin:0 0 8px">Where stable-diffusion.cpp's <code>sd-server</code> runs. Applies until the web UI restarts (use <code>--sd-host</code> to make it stick).</p>
      <div class="row"><div><label class="f">Host</label><input type="text" id="cfgHost"></div>
      <div><label class="f">Port</label><input type="number" id="cfgPort"></div></div>
      <div class="inline" style="justify-content:flex-end;margin-top:16px">
        <button class="btn" value="cancel">Cancel</button><button class="btn primary" id="cfgSave" value="ok">Save</button></div>
    </form></dialog>
    <div class="lb" id="lb"><button class="close" id="lbClose" aria-label="Close">×</button>
      <div class="imgwrap"><img id="lbImg" alt=""></div><aside id="lbInfo"></aside></div>
    <div class="toast" id="toast"></div>`);
  document.body.insertAdjacentHTML("beforeend", `<footer class="foot">
      <img src="brand/mark.svg" alt=""><span><b>MintUI</b> · runs on this machine with stable-diffusion.cpp</span>
      <span class="sp"></span><a href="help.html">Help</a><a href="setup.html">Setup</a><a href="examples.html">Examples</a>
      <span class="ext" aria-label="HaveMint website">${[["havemint.com/mintui/", "MintUI site"], ["havemint.com/mintui/benchmarks/", "Benchmarks"],
        ["havemint.com/mintui/cloud/", "Cloud"], ["havemint.com/blog/", "Blog"], ["github.com/havemint/MintUI", "GitHub"]]
        .map(([u, t]) => `<a href="https://${u}" target="_blank" rel="noopener noreferrer">${t} ↗</a>`).join("")}</span>
      <span class="copy">© ${new Date().getFullYear()} <a href="https://havemint.com" target="_blank" rel="noopener noreferrer">HaveMint</a></span></footer>`);
  $("#status").onclick = () => { $("#cfgDlg").showModal(); };
  $("#cfgSave").onclick = async () => {
    await api("/api/config", { sd_host: $("#cfgHost").value, sd_port: +$("#cfgPort").value });
    pollStatus();
  };
  $("#lbClose").onclick = closeLightbox;
  $("#lb").onclick = e => { if (e.target.id === "lb" || e.target.classList.contains("imgwrap")) closeLightbox(); };
  document.addEventListener("keydown", e => { if (e.key === "Escape") closeLightbox(); });
  pollStatus(); setInterval(pollStatus, 5000);
}

let lastStatus = {};
async function pollStatus() {
  try {
    const s = await (await fetch("/api/status")).json();
    lastStatus = s;
    $("#dot").className = "dot " + (s.busy ? "busy" : s.online ? "ok" : "bad");
    $("#statusText").textContent = s.busy ? `generating… ${Math.round(Date.now() / 1000 - s.started)}s`
      : s.online ? `${s.sd_host}:${s.sd_port}` : `offline · ${s.sd_host}:${s.sd_port}`;
    if (!$("#cfgDlg").open) { $("#cfgHost").value = s.sd_host; $("#cfgPort").value = s.sd_port; }
  } catch { $("#dot").className = "dot bad"; $("#statusText").textContent = "web UI server stopped"; }
}

async function api(url, body) {
  const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const j = await r.json().catch(() => ({ error: `HTTP ${r.status}` }));
  if (!r.ok) throw Object.assign(new Error(j.error || `HTTP ${r.status}`), { status: r.status });
  return j;
}

function toast(msg) { const t = $("#toast"); t.textContent = msg; t.classList.add("show"); clearTimeout(t._t); t._t = setTimeout(() => t.classList.remove("show"), 1800); }
async function copy(text, msg = "Copied") { await navigator.clipboard.writeText(text); toast(msg); }

// Model facts for CLI lines: the page that knows them sets window.SD_MODELS (from /api/models).
const modelInfo = id => (window.SD_MODELS || []).find(m => m.id === id);
function modelFlags(o) {
  const m = modelInfo(o.model);
  let c = o.model && !(m && m.default) ? ` -m ${o.model}` : "";
  if (o.steps && +o.steps !== (m ? m.steps : 4)) c += ` -s ${o.steps}`;
  if (o.cfg !== undefined && o.cfg !== null && +o.cfg !== (m ? m.cfg : 1)) c += ` -c ${o.cfg}`;
  return c;
}
function shq(s) { return "'" + String(s).replace(/'/g, `'\\''`) + "'"; }
function cliCommand(o) {
  if (o.kind === "animation") return animCli(o);
  const name = (o.file || "out.png").split("/").pop();
  let c = `mint-gen ${shq(o.prompt)} ${name}`;
  if (o.input) c += ` -i ${String(o.input).split("/").pop()}`;
  if (o.size && o.size !== "768x768") c += ` -r ${o.size}`;
  c += modelFlags(o);
  if (o.seed !== undefined) c += ` -S ${o.seed}`;
  const host = lastStatus.sd_host || "127.0.0.1";
  return host === "127.0.0.1" ? c : c + ` -H ${host}`;   // mint-gen defaults to 127.0.0.1
}

// Animation -> the mint-gen + ffmpeg commands that make the same GIF from a terminal.
function animCli(o) {
  const spec = o.spec?.frames || o.frames || [];
  const names = o.frame_files || spec.map((_, k) => `frame-${String(k).padStart(2, "0")}.png`);
  const host = lastStatus.sd_host || "127.0.0.1";
  const opt = `${modelFlags(o)}${o.size && o.size !== "768x768" ? ` -r ${o.size}` : ""}${o.seed !== undefined && o.seed !== null ? ` -S ${o.seed}` : ""}${host === "127.0.0.1" ? "" : ` -H ${host}`}`;
  const lines = spec.map((f, k) => {
    const inp = f.mode === "prev" && k ? names[k - 1] : f.mode === "first" && k ? names[0] : f.mode === "input" ? "input.png" : null;
    return `mint-gen ${shq(f.prompt)} ${names[k]}${inp ? ` -i ${inp}` : ""}${opt}`;
  });
  const gif = (o.file || "anim.gif").split("/").pop();
  if (o.ffmpeg) lines.push(o.ffmpeg);
  else {
    const list = o.pingpong ? [...names, ...names.slice(1, -1).reverse()] : names;
    const scale = o.width ? `scale=${o.width}:-2:flags=lanczos,` : "";
    lines.push(`# frames in order: ${list.join(" ")}`,
      `ffmpeg -framerate ${o.fps} -i frame-%02d.png -vf "${scale}split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse" -loop 0 ${gif}`);
  }
  return lines.join("\n");
}

function lightbox(src, html) {
  $("#lbImg").src = src; $("#lbInfo").innerHTML = html; $("#lb").classList.add("show");
}
function closeLightbox() { $("#lb").classList.remove("show"); }

function metaHTML(o) {
  if (o.kind === "animation") {
    const spec = o.spec?.frames || o.frames || [], imgs = o.frame_images || (typeof o.frames?.[0] === "string" ? o.frames : []);
    const how = { new: "new image", prev: "edit of previous", first: "edit of frame 1", input: "edit of input" };
    return `<p style="margin:0 0 8px"><b>${esc(o.title || o.file.split("/").pop())}</b></p>
      <p class="chips" style="margin:0 0 10px"><span class="tag">GIF</span><span class="tag">${spec.length || imgs.length} frames</span>
        <span class="tag">${o.fps} fps</span>${o.pingpong ? `<span class="tag">ping-pong</span>` : ""}<span class="tag">${esc(o.size || "")}</span>
        <span class="tag">seed ${o.seed}</span>${o.kb ? `<span class="tag">${o.kb} KB</span>` : ""}</p>
      <ol class="flist">${spec.map((f, k) => `<li>${imgs[k] ? `<img src="/${esc(imgs[k])}" alt="">` : ""}<div>
        <span class="tag">${how[f.mode] || f.mode}</span><div>${esc(f.prompt)}</div></div></li>`).join("")}</ol>
      <label class="f">CLI</label><pre>${esc(cliCommand(o))}</pre>`;
  }
  return `<p style="margin:0 0 8px"><b>${esc(o.title || o.file.split("/").pop())}</b></p>
    <pre>${esc(o.prompt)}</pre>
    <p class="chips" style="margin:10px 0">
      ${o.model ? `<span class="tag">${esc((modelInfo(o.model)?.title || o.model).split(",")[0])}</span>` : ""}<span class="tag">${esc(o.size)}</span><span class="tag">steps ${o.steps}</span><span class="tag">cfg ${o.cfg}</span>
      <span class="tag">seed ${o.seed}</span>${o.seconds ? `<span class="tag">${o.seconds}s</span>` : ""}
      ${o.input ? `<span class="tag">edit of ${esc(String(o.input).split("/").pop())}</span>` : ""}</p>
    <p class="hint">${esc(o.file || "")}</p>
    <label class="f">CLI</label><pre>${esc(cliCommand(o))}</pre>`;
}

// Hand a prompt + settings over to the Generate page.
function openInGenerator(o) {
  sessionStorage.setItem("sdgen-prefill", JSON.stringify(o));
  location.href = "index.html";
}

// Shared pager: renders "‹ 1 2 … 7 ›" plus a range label into `el`.
function renderPager(el, { total, page, per, onPage, perOptions, onPer }) {
  const pages = Math.max(1, Math.ceil(total / per));
  page = Math.min(Math.max(1, page), pages);
  if (total <= (perOptions ? Math.min(...perOptions) : per)) { el.innerHTML = ""; el.hidden = true; return page; }
  el.hidden = false;
  const nums = [];
  for (let p = 1; p <= pages; p++) {
    if (p === 1 || p === pages || Math.abs(p - page) <= 1) nums.push(p);
    else if (nums[nums.length - 1] !== "…") nums.push("…");
  }
  const from = (page - 1) * per + 1, to = Math.min(total, page * per);
  el.innerHTML = `
    <span class="prange">${from}-${to} of ${total}</span>
    <span class="pnums">
      <button type="button" class="pbtn" data-p="${page - 1}" ${page === 1 ? "disabled" : ""} aria-label="Previous page">‹</button>
      ${nums.map(n => n === "…" ? `<span class="pgap">…</span>`
        : `<button type="button" class="pbtn ${n === page ? "on" : ""}" data-p="${n}" ${n === page ? 'aria-current="page"' : ""}>${n}</button>`).join("")}
      <button type="button" class="pbtn" data-p="${page + 1}" ${page === pages ? "disabled" : ""} aria-label="Next page">›</button>
    </span>
    ${perOptions ? `<select class="pper" aria-label="Per page">${perOptions.map(o => `<option value="${o}" ${o === per ? "selected" : ""}>${o} / page</option>`).join("")}</select>` : ""}`;
  el.onclick = e => { const b = e.target.closest(".pbtn"); if (b && !b.disabled) onPage(+b.dataset.p); };
  const sel = el.querySelector(".pper"); if (sel) sel.onchange = () => onPer(+sel.value);
  return page;
}

// Settings carried inside a PNG: MintUI's "mintui" text chunk (JSON), else sd.cpp's "parameters" text.
// Returns { prompt, model, modelFile, size, seed, steps, cfg } with what was found, or null.
function readPngSettings(buf) {
  const b = new Uint8Array(buf), v = new DataView(buf), texts = {};
  if (b.length < 8 || b[0] !== 0x89 || b[1] !== 0x50) return null;
  const dec = (s, e, utf8) => new TextDecoder(utf8 ? "utf-8" : "latin1").decode(b.subarray(s, e));
  for (let i = 8; i + 12 <= b.length;) {
    const n = v.getUint32(i), kind = dec(i + 4, i + 8), s = i + 8, e = s + n;
    if (kind === "IDAT" || kind === "IEND") break;
    if (kind === "tEXt" || kind === "iTXt") {
      const z = b.indexOf(0, s), key = dec(s, z);
      if (kind === "tEXt") texts[key] = dec(z + 1, e);
      else if (b[z + 1] === 0) {   // uncompressed iTXt: flag, method, language\0, translated keyword\0, text
        const l = b.indexOf(0, z + 3), t = b.indexOf(0, l + 1);
        texts[key] = dec(t + 1, e, true);
      }
    }
    i = e + 4;
  }
  if (texts.mintui) {
    try {
      const m = JSON.parse(texts.mintui);
      return { prompt: m.prompt || "", model: m.model, seed: m.seed, steps: m.steps, cfg: m.cfg, size: m.w && m.h ? `${m.w}x${m.h}` : undefined };
    } catch { /* fall through to parameters */ }
  }
  const p = texts.parameters; if (!p) return null;
  const [prompt, ...rest] = p.split("\n"), line = rest.find(l => /Steps:|Seed:/.test(l)) || "";
  const get = k => line.match(new RegExp(`(?:^|, )${k}: ([^,]+)`))?.[1]?.trim();
  return { prompt: prompt.trim(), modelFile: get("Model"), seed: +get("Seed") || undefined, steps: +get("Steps") || undefined,
           cfg: get("CFG scale") !== undefined ? +get("CFG scale") : undefined, size: get("Size") };
}

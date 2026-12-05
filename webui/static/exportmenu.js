// Export ▾: download an image in another format or size, copy it, or share it (phones). The files are made by
// POST /api/export (webui/export.py). ExportMenu.open(button, rec) shows the menu under the button;
// ExportMenu.download(files, format, preset) is also used by History's multi-select and the compare grid.
"use strict";
const ExportMenu = (() => {
  const KEEP_KEY = "mintui.exportDetails";
  const keep = () => localStorage.getItem(KEEP_KEY) !== "remove";
  let menu = null, anchor = null;

  async function fetchExport(files, format, preset) {
    const r = await fetch("/api/export", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ files, format, preset, details: keep() ? "keep" : "remove" }) });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || `HTTP ${r.status}`);
    const name = (r.headers.get("Content-Disposition") || "").match(/filename="([^"]+)"/)?.[1] || `mintui.${format}`;
    return { blob: await r.blob(), name };
  }
  function save(blob, name) {
    const a = document.createElement("a"), url = URL.createObjectURL(blob);
    a.href = url; a.download = name; document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  }
  async function download(files, format = "png", preset = "original") {
    toast(files.length > 1 || preset === "favicon" ? "Preparing the ZIP…" : "Preparing…");
    try { const { blob, name } = await fetchExport(files, format, preset); save(blob, name); toast(`Saved ${name}`); }
    catch (err) { toast(err.message); }
  }
  async function copyImage(file) {
    if (!navigator.clipboard?.write || typeof ClipboardItem === "undefined") return toast("This browser can't copy images here: use Download");
    try {
      // the Promise keeps the click's permission while the PNG is being made
      await navigator.clipboard.write([new ClipboardItem({ "image/png": fetchExport([file], "png", "original").then(x => x.blob) })]);
      toast("Image copied: paste it anywhere");
    } catch (err) { toast("Could not copy: " + err.message); }
  }
  async function share(file, format) {
    try {
      const { blob, name } = await fetchExport([file], format, format === "png" ? "original" : "web");
      const f = new File([blob], name, { type: blob.type });
      if (!navigator.canShare?.({ files: [f] })) return toast("This browser can't share files: use Download");
      await navigator.share({ files: [f] });
    } catch (err) { if (err.name !== "AbortError") toast(err.message); }
  }

  function items(rec) {
    const gif = rec.kind === "animation" || /\.gif$/i.test(rec.file);
    const [w, h] = String(rec.size || "").split("x").map(Number), square = w && w === h;
    const list = gif ? [
      ["GIF", "original file", () => { const a = document.createElement("a"); a.href = "/" + rec.file; a.download = rec.file.split("/").pop(); a.click(); }],
      ["MP4 video", "smaller; plays on social sites", () => download([rec.file], "mp4")],
      ["WebM video", "smallest; for websites", () => download([rec.file], "webm")],
      ["First frame", "PNG", () => download([rec.file], "png")],
    ] : [
      ["PNG", "full quality" + (keep() ? ", with its settings" : ""), () => download([rec.file], "png")],
      ["Small for the web", "WebP, about a tenth of the size", () => download([rec.file], "webp", "web")],
      ["JPG", "for apps that need it", () => download([rec.file], "jpg")],
      ["Copy image", "paste into chat, docs or design apps", () => copyImage(rec.file)],
      null,
      ["Link preview", "1200×630 for Open Graph, cropped", () => download([rec.file], "jpg", "og")],
      ["Instagram 4:5", "1080×1350, cropped", () => download([rec.file], "jpg", "instagram")],
      ...(square ? [["Favicon set", "ZIP: .ico, PNGs and the HTML", () => download([rec.file], "png", "favicon")]] : []),
    ];
    if (navigator.canShare && navigator.share) list.push(null, ["Share…", "your device's share menu", () => share(rec.file, gif ? "mp4" : "png")]);
    return list;
  }

  function close() {
    if (!menu) return;
    menu.remove(); menu = null;
    document.removeEventListener("pointerdown", outside, true); document.removeEventListener("keydown", keys, true);
    anchor?.setAttribute("aria-expanded", "false"); anchor?.focus(); anchor = null;
  }
  const outside = e => { if (menu && !menu.contains(e.target) && e.target !== anchor) close(); };
  function keys(e) {
    if (!menu) return;
    const btns = [...menu.querySelectorAll("button")], i = btns.indexOf(document.activeElement);
    if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); }
    else if (e.key === "ArrowDown") { e.preventDefault(); btns[(i + 1) % btns.length].focus(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); btns[(i - 1 + btns.length) % btns.length].focus(); }
  }

  function open(btn, rec) {
    if (menu) { const same = anchor === btn; close(); if (same) return; }
    anchor = btn; btn.setAttribute("aria-expanded", "true");
    const list = items(rec);
    menu = document.createElement("div");
    menu.className = "xmenu"; menu.setAttribute("role", "menu");
    menu.innerHTML = list.map((it, k) => it ? `<button type="button" role="menuitem" data-k="${k}"><b>${esc(it[0])}</b><small>${esc(it[1])}</small></button>`
      : `<hr>`).join("") + (/\.gif$/i.test(rec.file) ? "" : `<label class="xkeep"><input type="checkbox"${keep() ? " checked" : ""}> Keep prompt and settings in PNG files</label>`);
    document.body.append(menu);
    const r = btn.getBoundingClientRect(), mw = menu.offsetWidth, mh = menu.offsetHeight;
    const top = r.bottom + 6 + mh > innerHeight && r.top - 6 - mh > 0 ? r.top - 6 - mh : r.bottom + 6;
    Object.assign(menu.style, { top: top + scrollY + "px", left: Math.max(8, Math.min(r.left + scrollX, scrollX + innerWidth - mw - 8)) + "px" });
    menu.onclick = e => { const b = e.target.closest("button[data-k]"); if (!b) return; const fn = list[+b.dataset.k][2]; close(); fn(); };
    menu.querySelector(".xkeep input")?.addEventListener("change", e => localStorage.setItem(KEEP_KEY, e.target.checked ? "keep" : "remove"));
    document.addEventListener("pointerdown", outside, true); document.addEventListener("keydown", keys, true);
    menu.querySelector("button")?.focus();
  }
  return { open, close, download, fetchExport };
})();

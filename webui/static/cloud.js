// MintUI Cloud inside the free app: connect an API key, see the credits, switch between this computer and the Cloud.
// The key is kept by the local server (state/cloud.json); this page only ever sends it once and never gets it back.
// Uses index.html's globals: $, api, toast, MODELS, model, switchModel, loadModels.
"use strict";
const Cloud = (() => {
  let st = { connected: false }, open = false, lastCloud = null;
  const bar = () => document.getElementById("cloudBar");
  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
  const link = (href, text) => { const a = el("a", null, text); a.href = href; a.target = "_blank"; a.rel = "noopener"; return a; };
  const credits = () => (st.balance == null ? "credits unavailable" : `${st.balance.toLocaleString()} credit${st.balance === 1 ? "" : "s"}`);
  const cloudNow = () => typeof model !== "undefined" && model && model.cloud;

  function render() {
    const b = bar(); if (!b) return;
    b.replaceChildren();
    const row = el("div", "cloudrow");
    if (!st.connected) {
      const open_ = el("button", "btn sm", open ? "Close" : "☁ Use MintUI Cloud"); open_.type = "button";
      open_.addEventListener("click", () => { open = !open; render(); });
      row.append(open_, el("span", "hint", "No GPU, or want more speed? Pay-as-you-go image generation, no subscription."));
      b.append(row);
      if (open) b.append(connectForm());
      return;
    }
    const use = el("button", "btn sm" + (cloudNow() ? " on" : ""), cloudNow() ? "☁ Using the Cloud: switch to this computer" : "☁ Use the Cloud for the next images");
    use.type = "button"; use.addEventListener("click", toggle);
    const info = el("span", "hint", st.bad_key ? "The Cloud no longer accepts this key. " : `${credits()} · `);
    info.append(link(`${st.url}/#credits`, "Buy credits"), " · ");
    const off = el("button", "linkbtn", "Disconnect"); off.type = "button"; off.addEventListener("click", disconnect);
    info.append(off);
    row.append(use, info);
    b.append(row);
    if (st.error) b.append(el("div", "hint", st.error));
    if (cloudNow()) b.append(el("div", "hint", "Your prompt and input image go to MintUI Cloud for this one. Each image costs credits, shown on the Generate button."));
  }

  function connectForm() {
    const f = el("form", "cloudform"); f.autocomplete = "off";
    const p = el("p", "hint");
    p.append("Make an API key on your ", link(`${st.url}/#account`, "Cloud Account page"), " (new accounts get free credits), paste it here once. ",
      "It stays on this computer, and prompts are sent to the Cloud only when you pick a Cloud model.");
    const inp = el("input"); inp.type = "password"; inp.placeholder = "mint_…"; inp.setAttribute("aria-label", "MintUI Cloud API key");
    inp.spellcheck = false; inp.autocomplete = "off"; inp.required = true;
    const go = el("button", "btn sm primary", "Connect"); go.type = "submit";
    const msg = el("div", "hint"); msg.setAttribute("role", "status");
    f.append(p, inp, go, msg);
    f.addEventListener("submit", async (e) => {
      e.preventDefault(); go.disabled = true; msg.textContent = "Checking the key…";
      try {
        st = await api("/api/cloud/connect", { key: inp.value.trim() });
        inp.value = ""; open = false; await loadModels(); render();
        toast("Cloud connected. Use the button to switch to it.");
      } catch (err) { msg.textContent = err.message; } finally { go.disabled = false; }
    });
    return f;
  }

  async function toggle() {
    if (cloudNow()) {
      lastCloud = model.id;
      const local = MODELS.find((m) => !m.cloud);
      if (!local) return toast("No model is installed on this computer");
      await switchModel(local.id, { why: `${local.title.split(",")[0]} selected: this computer` });
    } else {
      const c = MODELS.find((m) => m.id === lastCloud) || MODELS.find((m) => m.cloud);
      if (!c) return toast("No Cloud models available right now");
      await switchModel(c.id, { why: `${c.title}: ${c.credits.generate} credits per image` });
    }
    render();
  }

  async function disconnect() {
    if (!confirm("Disconnect from MintUI Cloud? Your key is removed from this computer. The key itself still works until you delete it on the Cloud's Account page.")) return;
    st = await api("/api/cloud/disconnect", {});
    open = false; await loadModels(); render();
  }

  async function refresh() {
    try { st = await (await fetch("/api/cloud")).json(); } catch (_) { st = { connected: false }; }
    render();
  }
  function setBalance(n) { if (st.connected && n != null) { st.balance = n; st.error = null; render(); } }
  const cost = (m, edit) => (m && m.cloud ? (edit && m.credits.edit) || m.credits.generate : null);

  // the Generate button names the total, so a count of 6 never spends 12 credits by surprise
  const relabel = () => { if (typeof running !== "undefined" && !running && cloudNow()) document.getElementById("go").textContent = goLabel(); };
  document.addEventListener("click", (e) => { if (e.target.closest("#countDown, #countUp")) setTimeout(relabel, 0); });
  document.addEventListener("input", (e) => { if (e.target.id === "count") relabel(); });
  document.addEventListener("DOMContentLoaded", refresh);
  return { refresh, render, setBalance, cost };
})();

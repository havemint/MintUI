// Offline prompt assistant: autocomplete, phrase chips, templates, checks,
// similar examples and random ideas. Everything runs in the browser from
// examples.json, prompt-kit.json and your own history, with no network calls beyond this server.
const Assist = (() => {
  const STOP = new Set(("a an the and or of on in at to with for from by into onto over under is are this that it its "
    + "same keep everything else identical change nothing photo photograph image style no").split(" "));
  let kit = { chips: {}, templates: [], ideas: {} }, examples = [], phrases = new Map(), co = new Map(), near = new Map(), curated = new Set();

  const norm = s => s.toLowerCase().replace(/\s+/g, " ").trim();
  const splitPhrases = p => p.split(/[,.\n]|(?:\s[–—-]\s)|:\s/).map(s => s.replace(/\s+/g, " ").trim().replace(/^and\s+/i, ""))
    .filter(s => s.length >= 3 && s.length <= 90 && !/[<>\[\]]/.test(s));
  const words = s => norm(s).replace(/[^\p{L}\p{N}\s-]/gu, " ").split(" ").filter(w => w.length > 2 && !STOP.has(w));

  function addPrompt(prompt, weight = 1) {
    const ps = [...new Set(splitPhrases(prompt))], ws = new Set(words(prompt));
    for (const p of ps) {
      const k = norm(p), e = phrases.get(k);
      if (e) e.n += weight; else phrases.set(k, { text: p, n: weight });
      if (!near.has(k)) near.set(k, new Set());   // words that appear alongside this phrase
      for (const w of ws) near.get(k).add(w);
    }
    for (const a of ps) for (const b of ps) if (a !== b) {
      const ka = norm(a), kb = norm(b);
      if (!co.has(ka)) co.set(ka, new Map());
      co.get(ka).set(kb, (co.get(ka).get(kb) || 0) + weight);
    }
  }

  async function load() {
    const [ex, k, hist] = await Promise.all([
      fetch("examples.json").then(r => r.json()).catch(() => []),
      fetch("prompt-kit.json").then(r => r.json()).catch(() => kit),
      fetch("/api/history").then(r => r.json()).catch(() => []),
    ]);
    kit = k;
    examples = ex.filter(e => e.image).map(e => ({ ...e, _w: new Set(words(e.prompt)) }));
    ex.forEach(e => e.kind === "animation" ? e.frames.forEach(f => addPrompt(f.prompt)) : addPrompt(e.prompt));
    hist.forEach(h => {
      if (h.kind === "animation") (h.spec?.frames || []).forEach(f => addPrompt(f.prompt, 2));
      else addPrompt(h.prompt, 2);  // your own wording ranks a little higher
      examples.push({ ...h, title: "From your history", image: h.file, _w: new Set(words(h.prompt || "")) });
    });
    Object.values(kit.chips).flat().forEach(p => { curated.add(norm(p)); if (!phrases.has(norm(p))) phrases.set(norm(p), { text: p, n: 1 }); });
  }

  // ---------- autocomplete ----------
  function fragmentAt(ta) {
    const pos = ta.selectionStart, before = ta.value.slice(0, pos);
    const start = Math.max(before.lastIndexOf(","), before.lastIndexOf("."), before.lastIndexOf("\n")) + 1;
    const lead = before.slice(start).match(/^\s*/)[0].length;
    return { start: start + lead, end: pos, text: before.slice(start + lead) };
  }
  function suggest(ta) {
    const after = ta.value.slice(ta.selectionStart);
    if (after && !/^[\s,.]/.test(after)) return { items: [] };   // caret inside a word
    const f = fragmentAt(ta), q = norm(f.text), have = new Set(splitPhrases(ta.value).map(norm));
    // Context: words already in the prompt. Phrases from prompts on the same topic rank higher,
    // and log-damped counts stop a looped STYLE string from dominating.
    const ctxWords = new Set(words(ta.value.slice(0, f.start)));
    const rel = k => { const nb = near.get(k); if (!nb || !ctxWords.size) return 0; let c = 0; for (const w of ctxWords) if (nb.has(w)) c++; return c / ctxWords.size; };
    const pop = n => Math.log2(1 + n);
    // "a macro product photo of a gold ring" describes someone else's subject; style phrases are what help
    const isSubject = k => !curated.has(k) && (/^(a|an|the|two|three|exactly)\s/.test(k) || /\bof (a|an|the|abstract)\b/.test(k) || k.split(" ").length > 6);
    const cur = k => curated.has(k) ? 1.5 : 0;   // hand-picked phrases from prompt-kit.json
    if (q.length >= 2) {
      const out = [];
      for (const [k, e] of phrases) {
        if (k === q || have.has(k)) continue;
        const i = k.indexOf(q);
        if (i < 0 || (i > 0 && k[i - 1] !== " ")) continue;
        const subjPenalty = isSubject(k) && !/^(a|an|the)\s/.test(q) ? 4 : 0;
        out.push({ text: e.text, score: (i === 0 ? 2 : 1) * (1 + pop(e.n)) + 6 * rel(k) + cur(k) - k.length / 120 - subjPenalty });
      }
      return { frag: f, q, title: null, items: out.sort((a, b) => b.score - a.score).slice(0, 6) };
    }
    if (!q && ta.value.trim() && /,\s*$/.test(ta.value.slice(0, f.start))) {
      const score = new Map();
      for (const p of have) for (const [k, n] of co.get(p) || []) if (!have.has(k) && !isSubject(k)) score.set(k, (score.get(k) || 0) + pop(n));
      for (const [k, v] of score) score.set(k, v + 4 * rel(k) + cur(k));
      if (!score.size) for (const [k, e] of phrases) if (!have.has(k) && !isSubject(k) && rel(k) > .3) score.set(k, 4 * rel(k) + pop(e.n) / 4);
      const items = [...score].sort((a, b) => b[1] - a[1]).slice(0, 6).map(([k]) => ({ text: phrases.get(k)?.text || k }));
      return { frag: f, q, title: "Often used together", items };
    }
    return { items: [] };
  }

  function autocomplete(ta) {
    if (ta._ac) return;
    const box = document.createElement("div");
    box.className = "ac"; box.hidden = true; box.setAttribute("role", "listbox");
    ta.insertAdjacentElement("afterend", box);
    let state = { items: [] }, sel = 0, navigated = false;
    const close = () => { box.hidden = true; state = { items: [] }; };
    const render = () => {
      if (!state.items.length) return close();
      const hl = t => state.q ? esc(t).replace(new RegExp(`(${state.q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")})`, "i"), "<b>$1</b>") : esc(t);
      box.innerHTML = (state.title ? `<div class="ach">${state.title}</div>` : "") + state.items.map((it, i) =>
        `<div class="aci ${i === sel ? "on" : ""}" role="option" data-i="${i}">${hl(it.text)}</div>`).join("")
        + `<div class="acf">Tab to add · ↑↓ to choose · Esc to close</div>`;
      box.hidden = false;
    };
    const refresh = () => {
      if (ta._quiet) { ta._quiet = false; return close(); }   // programmatic change (chip, template, idea)
      state = suggest(ta); sel = 0; navigated = false; render();
    };
    const accept = i => {
      const it = state.items[i]; if (!it) return;
      const { start, end } = state.frag, v = ta.value;
      const rest = v.slice(end), tail = rest.trim() ? "" : ", ";
      ta.value = v.slice(0, start) + it.text + tail + rest.replace(/^\s+/, rest.trim() ? " " : "");
      const caret = start + it.text.length + tail.length;
      ta.setSelectionRange(caret, caret);
      ta.dispatchEvent(new Event("input", { bubbles: true }));
    };
    ta.addEventListener("input", refresh);
    ta.addEventListener("click", () => {   // a click inside a [placeholder] selects all of it, so typing replaces it
      close();
      if (ta.selectionStart !== ta.selectionEnd) return;
      const m = slotAt(ta);
      if (m && ta.selectionStart > m.index && ta.selectionStart < m.index + m[0].length) ta.setSelectionRange(m.index, m.index + m[0].length);
    });
    ta.addEventListener("blur", () => setTimeout(close, 120));
    ta.addEventListener("keydown", e => {
      if (e.key === " " && e.ctrlKey) { e.preventDefault(); refresh(); return; }
      if (box.hidden) {
        if (e.key === "Tab" && !e.shiftKey && selectNextSlot(ta)) e.preventDefault();
        return;
      }
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault(); navigated = true;
        sel = (sel + (e.key === "ArrowDown" ? 1 : -1) + state.items.length) % state.items.length; render();
      } else if (e.key === "Tab" || (e.key === "Enter" && navigated && !e.ctrlKey && !e.metaKey)) {
        e.preventDefault(); accept(sel);
      } else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); }
    });
    box.addEventListener("mousedown", e => { e.preventDefault(); const it = e.target.closest(".aci"); if (it) accept(+it.dataset.i); });
    ta._ac = true;
  }

  // ---------- [slot] placeholders ----------
  function selectNextSlot(ta, fromStart = false) {
    const re = /\[[^\]\n]{1,60}\]/g, from = fromStart ? 0 : ta.selectionEnd;
    re.lastIndex = from;
    let m = re.exec(ta.value);
    if (!m && !fromStart) { re.lastIndex = 0; m = re.exec(ta.value); }
    if (!m) return false;
    ta.focus(); ta.setSelectionRange(m.index, m.index + m[0].length);
    return true;
  }
  const hasSlots = s => /\[[^\]\n]{1,60}\]/.test(s);
  // the [slot] that holds the caret or the selection, or null
  function slotAt(ta) {
    const re = /\[[^\]\n]{1,60}\]/g, a = ta.selectionStart, b = ta.selectionEnd; let m;
    while ((m = re.exec(ta.value))) {
      const s = m.index, e = s + m[0].length;
      if (a === b ? a > s && a < e : a >= s && b <= e) return m;   // a caret must be strictly inside; a selection within it
    }
    return null;
  }

  // ---------- chips ----------
  const escRe = s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const phraseRe = p => new RegExp(`(^|[^\\p{L}\\p{N}])${escRe(norm(p))}(?=$|[^\\p{L}\\p{N}])`, "iu");
  function hasPhrase(text, p) { return phraseRe(p).test(norm(text)); }   // whole words: "photograph" ≠ "photography"
  function togglePhrase(ta, p) {
    let v = ta.value;
    const slot = slotAt(ta);
    if (slot) {   // fill the selected [placeholder], then move on to the next one
      const end = slot.index + p.length;
      ta.value = v.slice(0, slot.index) + p + v.slice(slot.index + slot[0].length);
      ta._quiet = true; ta.dispatchEvent(new Event("input", { bubbles: true }));
      ta.focus(); ta.setSelectionRange(end, end);
      selectNextSlot(ta);
      if (!slotAt(ta)) ta.setSelectionRange(end, end);
      return;
    }
    if (hasPhrase(v, p)) {
      const re = new RegExp(`\\s*,?\\s*${escRe(p).replace(/ /g, "\\s+")}(?=$|[^\\p{L}\\p{N}])`, "iu");
      v = v.replace(re, "").replace(/^\s*,\s*/, "");
    } else {
      v = v.replace(/[\s,]+$/, "");
      v = !v ? p : /[.!?:]$/.test(v) ? `${v} ${p}` : `${v}, ${p}`;   // after a full sentence, no comma
    }
    ta.value = v; ta._quiet = true; ta.dispatchEvent(new Event("input", { bubbles: true }));
  }

  // ---------- checks (from the setup doc's prompting notes) ----------
  function lint(text, ctx) {
    const out = [], t = text.trim(), lower = t.toLowerCase();
    if (!t) return out;
    const nWords = t.split(/\s+/).length;
    if (hasSlots(t)) out.push({ level: "todo", msg: "Fill in the [placeholders]. Press Tab to jump to the next one.", fix: { label: "Next", run: ta => selectNextSlot(ta, true) } });
    if (/[Ѐ-ӿ]/.test(t)) out.push({ level: "info", msg: "Cyrillic lettering is untested with these models and likely unreliable. Try a fixed seed and a few variations." });
    if (ctx.cfg <= 1 && /\b(no|without|not)\s+\w+/i.test(t) && !ctx.edit)
      out.push({ level: "info", msg: "“no …” phrases are weak at CFG 1. Describe what you want instead (e.g. “plain white background”)." });
    if (ctx.edit && !/\b(keep|same|unchanged|change nothing|identical)\b/i.test(t))
      out.push({ level: "warn", msg: "Edit prompts work best when they say what must stay the same.", fix: { label: "Add “keep everything else identical”", run: ta => togglePhrase(ta, "keep everything else identical") } });
    if (!ctx.edit && /\b(same|keep everything|change nothing)\b/i.test(t) && ctx.isMain)
      out.push({ level: "info", msg: "This reads like an edit prompt. Add an input image to change an existing picture." });
    const [w, h] = (ctx.size || "768x768").split("x").map(Number);
    const want = /\b(poster|flyer|menu cover|book cover|portrait orientation)\b/.test(lower) ? ["768x1088", w < h]
      : /\b(banner|hero|header|strip)\b/.test(lower) ? ["1536x512", w / h >= 2]
      : /\b(turnaround|sprite sheet|expression sheet|panorama|wide)\b/.test(lower) ? ["1344x768", w > h]
      : /\bicon\b/.test(lower) && !/\bsheet|set of\b/.test(lower) ? ["512x512", w === h] : null;
    if (want && !want[1]) out.push({ level: "info", msg: `This kind of image usually suits ${want[0].replace("x", "×")}.`, fix: { label: `Use ${want[0].replace("x", "×")}`, run: () => ctx.setSize(want[0]) } });
    if (/\b(exactly|precisely)\s+(two|three|four|five|six|seven|eight|nine|ten|\d+)\b/i.test(t))
      out.push({ level: "info", msg: "Exact counts are hit-or-miss. Generate 4 variations and pick the best.", fix: ctx.variations && { label: "4 variations", run: () => ctx.variations() } });
    if (ctx.isMain && !ctx.edit && nWords < 5)
      out.push({ level: "tip", msg: "Short prompt. Add a style, lighting or camera phrase from the helper below for more control." });
    if (nWords > 110) out.push({ level: "info", msg: "Very long prompt. Details near the end tend to get dropped, so put the most important ones first." });
    return out;
  }

  // ---------- text inside the image ----------
  // Rules that help these models render lettering cleanly (written for FLUX.2 klein, also hold for Z-Image):
  // 1 text element, ≤4 words · exact string in straight quotes + "reads exactly" · large, centered,
  // high contrast, plain surface · uppercase sans-serif · 1024 px or more.
  const CURLY = /[“”„‟«»]/g;
  const QUOTED = /"([^"\n]{1,80})"/g;
  const BAD_FONT = /\b(?:in\s+(?:an?\s+)?)?(?:(?:classic|elegant|ornate|fancy|vintage|decorative|flowing|thin|delicate)\s+)*(?:(?<!sans[- ])serif|script|cursive|calligraph(?:y|ic)|handwritten|hand-written|hand-lettered|brush(?:-pen| pen)?(?: lettering)?|gothic|blackletter|decorative|ornate|art deco lettering|copperplate)(?:\s+(?:font|lettering|letters|type|typeface|style))?\b/gi;
  const SMALL_CURVED = /\b(small|tiny|fine print|little|subtle|curved|arched|circular|around the|wrapped around|on a (?:bottle|mug|can|cup|ball|globe)|menu listing|paragraph|labels?\b|caption)\b/i;
  const TEXT_INTENT = /\b(says|saying|reads|reading|headline|tagline|slogan|caption|lettering|inscription|written|spelled|title text|the words?|logo with the word)\b/i;
  const NEGATED_TEXT = /\b(no|without)\s+(text|letters|lettering|words|numbers)\b/i;

  function quotedStrings(t) { return [...t.replace(CURLY, '"').matchAll(QUOTED)].map(m => m[1]); }
  function textSafeSize(size) {
    let [w, h] = size.split("x").map(Number);
    if (Math.min(w, h) >= 1024) return null;
    const f = Math.min(1024 / Math.min(w, h), 1536 / Math.max(w, h), Math.sqrt(1024 * 1024 / (w * h)));   // stay within 1 megapixel
    const r16 = v => Math.max(256, Math.round(v * f / 16) * 16);
    const s = `${r16(w)}x${r16(h)}`;
    return s === size ? null : s;
  }
  const fixes = {
    straight: t => t.replace(CURLY, '"').replace(/‘([^’\n]{1,80})’/g, '"$1"'),
    readsExactly: t => {
      t = fixes.straight(t);
      for (const m of [...t.matchAll(QUOTED)].reverse()) {
        const before = t.slice(0, m.index);
        if (/reads?\s+exactly\s*$|reading\s+exactly\s*$/i.test(before)) continue;
        const verb = before.match(/\b(that\s+says|which\s+says|says|saying|that\s+reads|reads|reading)\s*:?\s*$/i);
        if (verb) t = before.slice(0, verb.index) + (/reading|saying/i.test(verb[1]) ? "reading exactly " : "that reads exactly ") + t.slice(m.index);
        else if (/\bwith\s*$/i.test(before)) t = before + "text that reads exactly " + t.slice(m.index);        // a sign with "OPEN"
        else t = before + "that reads exactly " + t.slice(m.index);
      }
      return t.replace(/\s{2,}/g, " ");
    },
    upper: t => fixes.straight(t).replace(QUOTED, (_, q) => `"${q.toUpperCase()}"`),
    font: t => t.replace(BAD_FONT, m => /^in\s/i.test(m) ? "in uppercase sans-serif letters" : "uppercase sans-serif letters")
               .replace(/(uppercase sans-serif letters)(?:[,\s]+(?:in\s+)?\1)+/gi, "$1"),
    // Describe the lettering right after the quoted string, so the plain surface applies to the text, not the whole scene.
    look: t => {
      t = fixes.straight(t);
      const m = QUOTED.exec(t); QUOTED.lastIndex = 0;
      if (!m) return t;
      let pos = m.index + m[0].length;
      const trail = t.slice(pos).match(/^\s+in\s+[^,.;]{0,50}?\b(?:letters|lettering|font|type|typeface)\b/i);
      if (trail) pos += trail[0].length;
      const has = re => re.test(t);
      const adj = [!has(/\b(large|big|huge|giant|bold)\b/i) && "large", !has(/\b(centered|centred|center|centre|middle)\b/i) && "centered"].filter(Boolean);
      const parts = [];
      if (!has(/\bsans[- ]serif\b/i)) parts.push(trail ? `${adj.length ? adj.join(" ") + " " : ""}uppercase sans-serif`   // "in carved letters, large uppercase sans-serif"
                                                         : `in ${adj.length ? adj.join(" ") + " " : ""}uppercase sans-serif letters`);
      else if (adj.length) parts.push(adj.join(" and "));
      if (!has(/\bhigh[- ]contrast\b/i)) parts.push("high contrast");
      if (!has(/\b(plain|solid|blank|clean|empty|uncluttered)\b[^,]{0,20}\b(background|surface|wall|backdrop|panel|board)\b/i)) parts.push("on a plain flat surface");
      if (!parts.length) return t;
      const ins = parts.map((p, i) => (i === 0 && p.startsWith("in ") && !trail ? " " : ", ") + p).join("");
      return t.slice(0, pos) + ins + t.slice(pos);
    },
  };

  function textCheck(text, ctx) {
    const t = text.trim();
    if (!t) return null;
    const qs = quotedStrings(t);
    if (!qs.length) {
      if (TEXT_INTENT.test(t) && !NEGATED_TEXT.test(t))
        return { items: [{ ok: false, label: "Put the exact words in straight quotes", detail: 'e.g. a sign that reads exactly "OPEN". Without quotes, the model invents its own lettering.' }], fixAll: null, strings: [] };
      return null;
    }
    const words = qs.map(q => q.trim().split(/\s+/).length), longest = Math.max(...words);
    const curly = CURLY.test(t); CURLY.lastIndex = 0;
    const exact = !curly && [...t.matchAll(QUOTED)].every(m => /reads?\s+exactly\s*$|reading\s+exactly\s*$/i.test(t.slice(0, m.index)));
    const upper = qs.every(q => q === q.toUpperCase());
    const badFont = (t.match(BAD_FONT) || []).filter(Boolean);
    const sans = /\bsans[- ]serif\b/i.test(t);
    const lookFixed = fixes.look(t) === t.replace(/[\s,]+$/, "") || fixes.look(t) === t;
    const smallCurved = t.match(SMALL_CURVED);
    const bigger = textSafeSize(ctx.size || "768x768");
    const items = [
      { ok: qs.length === 1, label: qs.length === 1 ? "One text element" : `${qs.length} text elements: use one per image`,
        detail: qs.length > 1 ? "Keep the most important one. Add the others later with an edit (Fix text), one per pass, or in HTML/Figma." : "" },
      { ok: longest <= 4, label: longest <= 4 ? `Short: ${longest} word${longest > 1 ? "s" : ""}` : `Too long: ${longest} words (aim for 4 or fewer)`,
        detail: longest > 4 ? "Shorten it. Long strings and small print come out garbled." : "" },
      { ok: exact, label: exact ? 'Straight quotes + "reads exactly"' : 'Use straight quotes and say "reads exactly"',
        fix: exact ? null : { label: "Fix", run: fixes.readsExactly } },
      { ok: upper && !badFont.length && sans, label: upper && !badFont.length && sans ? "Uppercase sans-serif" : badFont.length ? `Avoid “${badFont[0].trim()}”: use uppercase sans-serif` : !upper ? "Use UPPERCASE letters" : "Ask for sans-serif lettering",
        detail: badFont.length ? "Cursive, script, serif and decorative lettering fail most often." : "",
        fix: upper && !badFont.length && sans ? null : { label: "Fix", run: s => { s = fixes.upper(s); s = fixes.font(s); return /\bsans[- ]serif\b/i.test(s) ? s : fixes.look(s); } } },
      { ok: lookFixed, label: lookFixed ? "Large, centered, high contrast, plain surface" : "Make it large, centered, high-contrast, on a plain surface",
        fix: lookFixed ? null : { label: "Add", run: fixes.look } },
      { ok: !smallCurved, label: smallCurved ? `“${smallCurved[0]}”: small or curved text fails first` : "No small or curved text",
        detail: smallCurved ? "Put the words flat and big: a sign, a poster, a wall, a box face." : "" },
      { ok: !bigger, label: bigger ? `Generate at 1024+ (now ${ctx.size.replace("x", "×")})` : "1024 px or more",
        fix: bigger && ctx.setSize ? { label: `Use ${bigger.replace("x", "×")}`, size: bigger } : null },
    ];
    const fixAll = items.some(i => !i.ok && i.fix) ? s => {
      let out = s;
      for (const i of items) if (!i.ok && i.fix?.run) out = i.fix.run(out);
      return out;
    } : null;
    return { items, fixAll, sizeFix: bigger, strings: qs };
  }

  // ---------- similar examples ----------
  function similar(text, n = 3) {
    const q = new Set(words(text)); if (q.size < 2) return [];
    return examples.map(e => {
      let hit = 0; for (const w of q) if (e._w.has(w)) hit++;
      return { e, s: hit / Math.sqrt(q.size * Math.max(e._w.size, 1)) };
    }).filter(x => x.s >= .22 && norm(x.e.prompt || "") !== norm(text))
      .sort((a, b) => b.s - a.s).slice(0, n).map(x => x.e);
  }

  // ---------- ideas ----------
  const pick = a => a[Math.floor(Math.random() * a.length)];
  function idea() {
    const i = kit.ideas;
    return `${pick(i.subjects)} ${pick(i.settings)}, ${pick(i.styles)}, ${pick(i.lighting)}`;
  }

  return { load, autocomplete, textCheck, textFixes: fixes, quotedStrings, textSafeSize, selectNextSlot, hasSlots, slotAt, togglePhrase, hasPhrase, lint, similar, idea,
           get kit() { return kit; } };
})();

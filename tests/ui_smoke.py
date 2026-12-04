#!/usr/bin/env python3
"""Browser smoke test of the web UI through WebDriver (geckodriver + headless Firefox). No engine needed.

usage: python3 tests/ui_smoke.py [--webdriver http://127.0.0.1:4444] [--ui http://127.0.0.1:7860] [--shots DIR]
Start the web UI and geckodriver first. Screenshots of failures go to --shots (default: ui-shots/).
Uses only the standard library (plain WebDriver HTTP calls).
"""
import argparse
import base64
import json
import pathlib
import sys
import time
import urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--webdriver", default="http://127.0.0.1:4444")
ap.add_argument("--ui", default="http://127.0.0.1:7860")
ap.add_argument("--shots", default="ui-shots")
A = ap.parse_args()


def call(method, path, body=None):
    r = urllib.request.Request(A.webdriver + path, method=method, data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=120) as resp:
        return json.load(resp)["value"]


S = None


def js(code):
    """Run async JS in the page; helpers q (querySelector), sl (sleep) and vis (is shown) are defined."""
    pre = ("const q=s=>document.querySelector(s), qa=s=>[...document.querySelectorAll(s)], sl=ms=>new Promise(r=>setTimeout(r,ms)),"
           "vis=s=>{const e=typeof s==='string'?q(s):s; return !!e && e.offsetParent!==null && getComputedStyle(e).display!=='none';};")
    return call("POST", f"{S}/execute/async", {"script": "const done=arguments[arguments.length-1];(async()=>{" + pre + code +
                                                "})().then(done,e=>done({jsError:String(e)}));", "args": []})


def load(page):
    call("POST", f"{S}/url", {"url": A.ui + "/" + page})
    for _ in range(50):
        if js("return document.readyState==='complete' && !!q('.top .wm')"): break
        time.sleep(0.1)
    time.sleep(0.8)


results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(f"{'PASS' if cond else 'FAIL'}  {name}{'' if cond else f'  ({detail})'}", flush=True)
    if not cond:
        d = pathlib.Path(A.shots); d.mkdir(exist_ok=True)
        (d / (name.replace(" ", "_").replace("/", "-") + ".png")).write_bytes(base64.b64decode(call("GET", f"{S}/screenshot")))


S = "/session/" + call("POST", "/session", {"capabilities": {"alwaysMatch": {"browserName": "firefox",
    "moz:firefoxOptions": {"args": ["-headless"], "prefs": {"ui.prefersReducedMotion": 1}}}}})["sessionId"]
try:
    call("POST", f"{S}/window/rect", {"width": 1366, "height": 1000})

    load("index.html")
    r = js("return {wm: q('.top .wm')?.textContent, level: q('#levelSeg .on')?.dataset.l, model: vis('#modelBox'), adv: vis('#adv'), more: vis('#sizes .more')}")
    check("page renders with the MintUI header", r.get("wm") == "MintUI", r)
    check("Basic is the default level", r.get("level") == "basic" and not r.get("model") and not r.get("adv"), r)
    check("Basic hides More sizes", not r.get("more"), r)

    r = js("q('#levelSeg [data-l=adv]').click(); await sl(200); return {adv: vis('#adv'), phrases: vis('#helperBtn'), style: vis('#style'), more: vis('#sizes .more')}")
    check("Advanced shows all options", all(r.values()), r)
    load("index.html")
    check("the level is remembered after a reload", js("return q('#levelSeg .on')?.dataset.l") == "adv")

    r = js("""q('#sizes .more').click(); await sl(150); q('#sizes [data-s="1536x512"]').click(); await sl(150);
              q('#levelSeg [data-l=basic]').click(); await sl(200); return {hero: vis('#sizes [data-s="1536x512"]'), size: q('#sizeVal').textContent}""")
    check("a hidden size stays visible while in use (Basic)", r.get("hero") and "1536" in r.get("size", ""), r)
    js("q('#sizes [data-s=\"768x768\"]').click(); return 1")

    r = js("""q('#modeSeg [data-m=anim]').click(); await sl(300); const g = qa('#frames .frame').filter(vis).length;
              q('#modeSeg [data-m=image]').click(); await sl(300); return {gif: g, image: qa('#frames .frame').filter(vis).length}""")
    check("GIF frames show in GIF mode", r.get("gif", 0) >= 2, r)
    check("GIF frames are hidden in Image mode", r.get("image") == 0, r)

    r = js("""q('#levelSeg [data-l=adv]').click(); q('#tplBtn').click(); await sl(400);
              const card = qa('#tplList .tplcard').find(c => c.querySelector('b').textContent === 'Time of day');
              if (!card) return {error: 'no Time of day template'};
              card.click(); await sl(400); const ta = q('#prompt');
              const first = ta.value.slice(ta.selectionStart, ta.selectionEnd);
              q('#helperBtn').click(); await sl(200);
              qa('#helperTabs button').find(b => b.dataset.t === 'Lighting').click(); await sl(150);
              ta.focus(); const chip = q('#helperChips [data-p]'); chip.dispatchEvent(new MouseEvent('mousedown', {bubbles: true})); chip.click(); await sl(250);
              return {first, chip: chip.dataset.p, text: ta.value, next: ta.value.slice(ta.selectionStart, ta.selectionEnd)}""")
    check("a template selects its first placeholder", r.get("first") == "[time of day]", r)
    check("a phrase chip fills the selected placeholder", r.get("chip") and r.get("chip") in r.get("text", "") and "[time of day]" not in r.get("text", ""), r)
    check("the next placeholder is selected after a chip", r.get("next") == "[lighting]", r)

    load("examples.html")
    r = js("for (let i = 0; i < 30 && qa('#grid .card').length === 0; i++) await sl(200); return {cards: qa('#grid .card').length, count: q('#count').textContent}")
    check("Examples page lists the examples (first page of 25)", r.get("cards") == 25 and int(r.get("count", "0").split()[0]) > 100, r)

    load("help.html")
    r = js("""await sl(500); const imgs = qa('.help img'); for (const i of imgs) { i.loading = 'eager'; i.scrollIntoView(); await sl(30); }
              await sl(800); return {pins: qa('.pin').length, images: imgs.length, broken: imgs.filter(i => i.complete && i.naturalWidth === 0).map(i => i.src)}""")
    check("Help shows the 11 overview pins", r.get("pins") == 11, r)
    check("Help screenshots load", r.get("images", 0) >= 10 and not r.get("broken"), r)

    r = js("return [...document.querySelectorAll('.foot a')].map(a => a.getAttribute('href'))")
    check("footer links to GitHub and havemint.com", "https://github.com/havemint/MintUI" in r and "https://havemint.com" in r, r)
finally:
    call("DELETE", S)

failed = [n for n, ok in results if not ok]
print(f"\n{len(results) - len(failed)}/{len(results)} passed")
sys.exit(1 if failed else 0)

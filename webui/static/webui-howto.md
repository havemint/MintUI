# Web UI how-to

A browser front end for the same `sd-server` that the `sd-gen` command talks to. Both use the server's native job API and name the model in every request, so a prompt, model and seed give the same image here as on the command line.

## Quick start

You need only Python 3. No packages, no build step. On this machine the UI already runs as a service
(`sd-webui`, see [Running as a service](#running-as-a-service)), so just open http://127.0.0.1:7860.

To run it by hand instead:

```bash
cd sd-studio/webui
python3 server.py --port 7861
```

The pill in the top-right corner shows whether `sd-server` answers. Green means ready, red means it can't connect (see [Server setup](setup.html?doc=setup)).

### Options

| Flag | Default | Meaning |
|---|---|---|
| `--sd-host` | `127.0.0.1` | Machine running `sd-server`. Must be a loopback address unless `--allow-remote-sd` is given |
| `--sd-port` | `8080` | `sd-server` port |
| `--port` | `7860` | Port of this web UI |
| `--bind` | `127.0.0.1` | Address the UI listens on. The UI has no login: keep it on 127.0.0.1 |
| `--allow-remote-sd` | off | Allow a non-loopback `--sd-host` (only for an `sd-server` you trust) |

You can also change the port, or the host within the same rule, in the browser: click the status pill. That change lasts until the web UI restarts.

## Choosing a model

The **Model** box lists the installed models from `models.json`. The choice is saved (`state/webui.json`) and sent with every request; `sd-server` loads a model the first time it is used, so the first image after a switch takes longer.

| Model | Steps / CFG | Edits images | Measured here (768² / 1024²) | Good at |
|---|---|---|---|---|
| FLUX.2 klein 4B | 4 / 1 | yes | ~7 s / ~13 s | Fast drafts, editing, GIFs |
| Z-Image Turbo | 8 / 1 | no | ~17 s / ~32 s | Photos, lettering (best of the three in our tests) |
| Qwen Image | 20 / 3 | no | ~2 min at 768² (first run, incl. loading) | Complex scenes; slow |

Choosing a model sets its recommended steps and CFG. Editing needs FLUX.2 klein: adding an input image, **Edit this**, **Fix text** or an editing GIF frame switches to it for you (with a note). Times in the subtitle and the loader come from `models.json` and then from your own history with that model.

## Generating an image

1. Write a prompt. Ctrl/⌘ + Enter starts generation.
2. Optional: pick a **Style suffix**. It appends one of the shared `STYLE` strings from the prompts file (risograph, product render, flat web illustration, line icon) so a set of images matches.
3. Pick a **Size** preset or type a width and height. Both must be multiples of 16.
4. Leave **Steps / CFG** at the values the model set (under **Advanced**).
5. **Seed** `-1` gives a new random image each time. A fixed seed (🎲 picks one) repeats the result, which helps when you change only the prompt.
6. **Count** runs several images in a row. With a fixed seed, each image gets seed + 1, + 2, …

Images are saved to `gen/web-ui/`. Their settings go to `gen/web-ui/history.jsonl`, and they appear under **History** with *Reuse*, *Edit* and *CLI* buttons.

### Size presets

| Preset | Size | Typical use |
|---|---|---|
| Square S | 768×768 | Fast drafts |
| Square | 1024×1024 | Default quality |
| Wide 16:9 | 1344×768 | Scenes, sheets, architecture |
| Hero | 1536×864 | Website hero sections |
| Banner 3:1 | 1536×512 | E-commerce strips, section backgrounds |
| OG image | 1216×640 | Social share images |
| Poster | 768×1088 | Flyers, posters, menu covers |
| Social 4:5 | 864×1088 | Instagram posts |
| Icon | 512×512 | Single icons |

Sizes from 256 up to 2048×2048 are accepted (2048 tested with FLUX.2 klein). Larger sizes take much longer, roughly in proportion to the pixel count.

## Prompt help (offline)

Everything below runs in your browser from `examples.json`, `prompt-kit.json` and your own history. No AI model or outside service is involved.

| Tool | How to use it |
|---|---|
| **Autocomplete** | Start typing a phrase and suggestions appear from your prompts file and history. **Tab** adds the top one, **↑↓** choose, **Esc** closes, **Ctrl+Space** opens the list on demand. After a comma, it suggests phrases that often go together with what you've written. Phrases from prompts on the same topic rank first. |
| **Templates** | Ready-made prompts for photo, illustration, 3D, design, game art, image edits and animated GIFs. Many also set the right size. Fill the **[placeholders]**: Tab jumps from one to the next, and Generate waits until none are left. |
| **🎲 Idea** | Random subject + setting + style + lighting, for when you need a starting point. |
| **Phrases** | Chips for Style, Lighting, Camera, Composition, Palette, Detail and Edit. Click to add, click again to remove. They go into whichever prompt box you used last (frame prompts too). |
| **Checks** | Notes below the prompt based on these models' habits: long quoted text, “no …” phrases at CFG 1, edit prompts that don't say what to keep, sizes that don't fit a poster or banner, exact counts, unfilled placeholders. Some have a one-click fix. |
| **Similar examples** | Up to three examples and past images that match what you're typing. Tap one to compare it or load it. |
| **Variations** | On a history card, loads the prompt and sets up 4 runs with consecutive seeds. Pick the best one. |

To add your own templates, chips or idea words, edit `webui/static/prompt-kit.json` and reload the page.

## Text inside images

Lettering is where these models fail most (in a 5-sign test, Z-Image Turbo got 4 right, FLUX.2 klein 4B got 3). When a prompt contains quoted text, or mentions a sign, headline or caption, a **Text in image** checklist appears under the prompt. It scores the prompt against these rules:

1. One text element per image, under about four words.
2. The exact string in straight quotes, with "reads exactly".
3. Large, centered, high-contrast, on a plain surface. Small and curved text fails first.
4. Uppercase sans-serif. Cursive, script, serif and decorative fonts fail.
5. Generate at 1024 px or more.

Each failing rule has a **Fix** button, and **Fix all** applies every fix at once. The fixes straighten quotes, add "reads exactly", uppercase the string, swap script or serif fonts for sans-serif, describe the lettering right after the quoted text, and raise the size to 1024+. Rules 1 and 2's "too many" and "too long" can't be fixed automatically: shorten the text yourself, or put the other strings in a later edit pass.

Example, same seed:

```
before (768×768):  a vintage enamel sign on a brick wall that reads "OPEN 24 HOURS", warm street light, shallow depth of field
after (1024×1024): a vintage enamel sign on a brick wall that reads exactly "OPEN 24 HOURS" in large centered uppercase
                   sans-serif letters, high contrast, on a plain flat surface, warm street light, shallow depth of field
```

The "after" version gives crisp, correctly spelled lettering, but "centered on a plain flat surface" also makes the shot more frontal and flat. For atmospheric scenes, keep the other fixes and leave out "on a plain flat surface".

**Other text tools:**

- **Text & lettering templates:** sign, storefront, word mark, book cover, T-shirt print, plus two edit templates.
- **Fix text:** on a result or history card whose prompt has quoted text. It uses that image as the input and asks the model to correct the lettering to the exact string. Strings are fixed one per pass, so run it again for a second string.
- **Try 4 seeds:** lettering is partly luck, so a few seeds usually give one clean result.

## Edit mode (image-to-image)

Add an input image and it is sent as the reference image, the same as `sd-gen -i`. Only FLUX.2 klein 4B can edit; the UI switches to it when you add an image:

- Drop a file onto the box, click it to choose a file, or paste an image from the clipboard.
- Or click **Edit this** on a result, or **Edit** on a history card, to use that image.

Edit prompts work best as instructions that say what to keep: *"Same building and camera angle, now at dusk with warm interior lights on. Change nothing else."* Use the **Edit mode only** filter on the Examples page for more.

## Animated GIFs

Switch the form to **Animated GIF** to make a short loop, the same way as the campfire and blink recipes in the prompts file: each frame is an image, and `ffmpeg` joins them into a GIF.

Frames that edit (↳ Previous, ⤒ Frame 1, or an input image) need FLUX.2 klein, so the UI switches to it before such a GIF starts. With only ✦ New frames any model works.

1. **Frame 1 (Base image)** describes the starting picture. If you add an input image, frame 1 edits that image instead.
2. Use **+ Add frame** for each extra frame. Frames form a numbered timeline; each has ↑ ↓ to reorder, ⧉ to duplicate and ✕ to remove. Pick its source with one tap:

| Frame source | What it does | Good for |
|---|---|---|
| ↳ Previous | Edits the frame before it (`sd-gen -i previous.png`) | Flicker, motion, a scene changing step by step |
| ⤒ Frame 1 | Edits frame 1 each time, so frames don't drift | Variations around one base image |
| ✦ New | Generates from text again with the shared seed | Small state changes, like eyes open → closed |

3. In the **GIF** section, pick **Speed** (fps: 2 for a blink, 6 for a flicker; type any value in the box), **Width** (512 px keeps files around 0.5 MB) and **Loop**. **Ping-pong** plays forward and then back, which smooths motion that doesn't loop on its own. The line below shows how long one loop lasts, and the Generate bar estimates the total generation time.
4. Click **Generate GIF**. The loader shows "Frame 2 of 4", the strip under the image fills in as frames finish, and **Stop after this one** builds the GIF from the frames done so far.

Every frame uses the same seed (-1 picks one random seed for the whole animation). Keep each step small and say what stays the same: *"same campfire, flames leaning left, keep everything else identical"*.

Frames and the GIF are saved to `gen/web-ui/<name>/` (`frame-00.png`, `frame-01.png`, …, `<name>.gif`). History lists only the GIF, and its frames sit in the strip below it. After a run, **Rebuild GIF** changes the FPS, ping-pong or width by re-assembling the same frames in a second or two, with no regeneration. **Copy CLI** gives the full `sd-gen` + `ffmpeg` command list.

The server builds GIFs with `ffmpeg` (palettegen/paletteuse for clean colors), or with ImageMagick if `ffmpeg` isn't installed.

## Examples page

The Examples page lists every command in `docs/SD-GEN-PROMPTS.md` with the image it produced in `gen/`, grouped by the numbered folders. On each card:

- **Use** loads the prompt, size, seed, steps and input image (for edit examples) into the generator.
- **Copy prompt** / **Copy CLI** copy the plain prompt or a ready-to-run `sd-gen …` command.
- Click an image to see it full size with its full prompt.

The example images in `gen/` were made earlier with FLUX.2 klein 9B, whose licence does not allow commercial use. They stay on this machine (`gen/` is not in git). The prompts work with the models installed here, but the results will look different.

### Updating the examples

After you add prompts to `docs/SD-GEN-PROMPTS.md` or generate new images into `gen/`, rebuild the list:

```bash
cd sd-studio/webui
python3 build_examples.py
```

The script runs each section of the prompts file through a restricted bash (`bash -r`) where `sd-gen` and `ffmpeg` are stubs that only print their arguments, and any command given by path (such as `~/sd-cpp/build/bin/sd-cli`) is refused. Loops and `$STYLE` variables expand exactly as they would for real, and nothing is generated. Each output name is then matched to the image in `gen/` (any subfolder). A `# comment` line just above a command becomes that example's title, and a section separated by `---` stays together.

- An `ffmpeg … -i f%02d.png … out.gif` line becomes an **animation** example made of that section's matching frames. **Use these frames** loads it into Animated GIF mode.
- If two sections use the same filename (`s1.png`), the first one gets the image in `gen/`.
- A prompt with no file in `gen/` uses the newest image made with the exact same prompt in the web UI, if there is one.

## Command-line equivalent

Every image has a **CLI** button. For example, this card:

```bash
sd-gen 'a vintage enamel sign on a brick wall that reads "OPEN 24 HOURS", warm street light, shallow depth of field' t1.png -S 42
```

is the same request the web UI sends with prompt, 768×768, the default model (FLUX.2 klein 4B, steps 4, CFG 1), seed 42. For another model the line gets `-m z-image-turbo` or `-m qwen-image`.

## Running as a service

On this machine `scripts/install-services.sh` set up two system services that start at boot:

| Service | What | Address |
|---|---|---|
| `sd-server` | stable-diffusion.cpp server, starts with FLUX.2 klein loaded | 127.0.0.1:8080 |
| `sd-webui` | this web UI | 127.0.0.1:7860 |

```bash
systemctl status sd-server sd-webui
journalctl -u sd-webui -f
sudo systemctl restart sd-webui     # after editing server.py
```

## HTTP API

Use these endpoints to script the web UI server directly:

| Method | Path | Body / result |
|---|---|---|
| `POST` | `/api/generate` | `{prompt, size, steps, cfg, seed, model?, filename?, folder?, input_path? \| input_b64?}` → saved record |
| `GET` | `/api/models` | Models from `models.json` with `installed`, `edit`, steps/CFG and measured timings, plus `selected` |
| `POST` | `/api/model` | `{id}` saves the UI's model choice |
| `POST` | `/api/cancel` | Cancels the running job |
| `GET` | `/api/history` | Everything generated through the UI, newest first |
| `GET` | `/api/status` | `{online, sd_host, sd_port, busy, started, selected, gpu}` |
| `POST` | `/api/gif` | `{frames: [paths], fps, pingpong?, width?, name?, folder?, out?}` → builds a GIF (`out` overwrites an earlier GIF of the web UI) |
| `POST` | `/api/config` | `{sd_host, sd_port}` changes the target server (loopback only by default) |

POST bodies must be JSON (`Content-Type: application/json`). Browsers must also send an `Origin` of this UI, and the `Host` header must be one the UI listens on. That blocks other web pages from driving the UI (CSRF, DNS rebinding). `curl` without an `Origin` header works.

```bash
curl -s localhost:7860/api/generate -H 'Content-Type: application/json' \
  -d '{"prompt":"a red fox in fresh snow","size":"1024x1024","seed":42,"model":"z-image-turbo","steps":8}'
```

## Troubleshooting

| Symptom | Fix |
|---|---|
| Status pill is red, "offline" | `sd-server` isn't reachable. Check `systemctl status sd-server` and the host/port in the pill. |
| "Another image is being generated" | `sd-server` runs one job at a time. Wait for the running job, which might come from another tab. |
| Takes 100+ s per image | Qwen Image is selected (about 2 minutes per image), or steps are high. The first image after a model switch also includes loading it. |
| Everything is very slow and the GPU is idle | `sd-server` can't open the GPU and fell back to the CPU. `journalctl -u sd-server \| grep ggml_vulkan` must show `Radeon`, not `No devices found`. |
| Error at large sizes | Stay at or below 2048 px per side. |
| Example card says "Not generated yet" | Its input (`my-sketch.png`) doesn't exist yet. Upload your sketch in the generator and use the example's prompt. |
| Pill says "web UI server stopped" | The `server.py` process ended. Start it again. |

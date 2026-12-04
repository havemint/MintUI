# MintUI

Your own private image generation server, set up with one script. It wraps
[stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp); it does not include an inference engine of its own.

**Status: v0.5-alpha.** Linux only. Tested on exactly one machine (see below). Everything else is untested.

## What it does today

- Builds stable-diffusion.cpp at a pinned, tested commit (Vulkan, or CPU if no GPU is found).
- Downloads the models, each pinned to a repo commit and checked by sha256. The default, FLUX.2 klein 9B, has a
  non-commercial model licence (its images may be used freely); the others are Apache 2.0. See [Models](#models).
- Runs a smoke test that must produce an image **on the GPU**.
- One server for all installed models: each request names its model and the server loads it on demand, so switching needs no restart.
- The MintUI web UI (`webui/`), for generating, editing and making GIFs, with a model picker, prompt helpers, history
  and about 150 worked examples (rendered with the installed models; `scripts/render_examples.py` re-renders them).
- `app/mintui.py`: the desktop app. The web UI in its own window with the MintUI icon in your applications menu (pywebview on WebKitGTK).
- `cli/mint.sh`: shell commands for the terminal. `mint-gen` makes and edits images, `mint-anim` makes animated GIFs; both give the same images as the web UI. `mint-bench` times a fixed set of images and writes a shareable JSON.
- Optional systemd services that start both at boot, on 127.0.0.1 only.

No model weights are included in this repository. They are downloaded to your machine by the installer.

## Install

```bash
git clone https://github.com/havemint/MintUI.git mintui && cd mintui
./install.sh --dry-run     # see what it will do, changes nothing
./install.sh --services    # uses sudo to install packages, add you to the GPU groups and install the services
./install.sh --desktop     # optional: MintUI in your applications menu (adds python3-webview)
```

Options: `--profile lite|standard|extra|apache|auto`, `--backend vulkan|cpu|auto`, `--services`, `--desktop`, `--skip-deps`, `--skip-build`,
`--skip-models`, `--skip-smoke`. Re-running is safe: finished steps are verified and skipped.

Profiles (from `models.json`):

| Profile | Models | Download |
|---|---|---|
| lite | FLUX.2 klein 9B | ~11 GB |
| standard | klein 9B + Qwen Image Q8 | ~40 GB |
| extra (opt-in) | standard + Z-Image Turbo Q8 | ~50 GB |
| apache (opt-in) | Z-Image Turbo + Qwen Image: Apache 2.0 only, no image editing | ~39 GB |

`auto` never picks `extra` or `apache`. It picks `standard` when RAM + dedicated VRAM is at least 48 GiB. That threshold is a guess that has not been tested below 62 GiB.

## Use

With `--services`, open http://127.0.0.1:7860 (the web UI). Both services start at boot:

```bash
systemctl status sd-server mintui-webui      # sd-server on 127.0.0.1:8080, web UI on 127.0.0.1:7860
scripts/install-services.sh --dry-run    # show the unit files it writes
```

From a terminal:

```bash
source cli/mint.sh
mint-gen "a serene mountain lake at sunrise" lake.png -r 1024x1024
mint-gen "make it night time, keep the composition" night.png -i lake.png -r 1024x1024
mint-gen 'a shop sign that reads exactly "OPEN"' sign.png -m z-image-turbo -r 1024x1024
mint-anim "a cat on a windowsill, eyes open, photo" "Close its eyes. Change nothing else." -o blink.gif --fps 2
mint-bench                     # benchmark: prints a table, saves gen/bench/bench-<date>.json (no personal data)
mint-gen --help; mint-anim --help; mint-bench --help
```

`-m` picks a model from `models.json` (default `flux2-klein-9b`) and sets its steps and CFG. Only klein can edit (`-i`).
The first image after a switch also loads the model (a few seconds for Z-Image here; Qwen Image is slow either way).

Without the services, start the server by hand (localhost only):

```bash
M=models
engine/stable-diffusion.cpp/build/bin/sd-server --listen-ip 127.0.0.1 --listen-port 8080 --model-dir $M \
  --diffusion-model $M/diffusion_models/flux-2-klein-9b-Q4_K_M.gguf --llm $M/text_encoders/Qwen3-8B-Q4_K_M.gguf \
  --vae $M/vae/flux2-vae.safetensors
python3 webui/server.py      # optional, http://127.0.0.1:7860
```

Run only one sd-server at a time. Neither the server nor the web UI has a login: keep both on 127.0.0.1. To reach the
server from another machine, use `--api-key-file <file>` (clients then send `Authorization: Bearer <key>`); the web UI
is meant for this machine only.

## Models

| Model | Licence | Steps / CFG | Edits images | Use it for |
|---|---|---|---|---|
| FLUX.2 klein 9B, Q4_K_M (default) | FLUX Non-Commercial License v2.1 | 4 / 1 | yes | Almost everything, editing, GIFs |
| Z-Image Turbo, Q8 | Apache 2.0 | 8 / 1 | no | Photos, short lettering |
| Qwen Image, Q8 | Apache 2.0 | 20 / 3 | no | Long layout instructions; slow |

**klein 9B licence, in short** (read the full text on the model page): the model may only be used for non-commercial
purposes. The images it makes may be used for any purpose, including commercial, except to train a competing model;
review them before you publish them and mark them as AI-generated. For an install with Apache 2.0 models only, use
`--profile apache` (no image editing then). MintUI downloads the model from its Hugging Face page on your machine and
does not redistribute it.

## Measured results

One machine: GMKtec EVO-X2, Ryzen AI Max+ 395, Radeon 8060S, 30 GiB RAM + 32 GiB VRAM, Ubuntu 26.04, Vulkan (RADV, Mesa 26.0.8), sd.cpp 95bb623.

`mint-bench --suite full` (2026-12-04, median of 2 runs, through the server, all three models already loaded):

| Model | Settings | Size | Time |
|---|---|---|---|
| klein 9B Q4_K_M | 4 steps, CFG 1 | 768x768 | 11.9 s |
| klein 9B Q4_K_M | 4 steps, CFG 1 | 1024x1024 | 21.4 s |
| klein 9B Q4_K_M | edit, 768x768 input | 768x768 | 23.7 s |
| klein 9B Q4_K_M | edit, 1024x1024 input | 1024x1024 | 45.1 s |
| Z-Image Turbo Q8 | 8 steps, CFG 1 | 1024x1024 | 29.8 s |
| Qwen Image Q8 | 20 steps, CFG 3 | 1024x640 | 138.6 s |

Every case gave a pixel-identical image on each run. Measured by hand earlier:

| Model | Settings | Size | Time |
|---|---|---|---|
| Z-Image Turbo Q8 | 8 steps, CFG 1 | 1024x640 | ~21 s |
| switch to Z-Image | first Z-Image image, 768x768 | | ~18 s (then ~17 s) |
| switch to Qwen Image | first Qwen image, 768x768 | | ~131 s, about 14 GiB spills to system RAM |

Models stay loaded after use, so switching back is immediate. With all three loaded: 29.6 GiB VRAM + 13.8 GiB GTT, about 6 GiB of RAM left. (Switch times were measured with the earlier klein 4B as the starting model.)

Text in images, klein 9B vs Z-Image Turbo, the same prompt at seeds 1–4:
- Jazz flyer with one headline and "no other text": klein 4 of 4 clean; Z-Image 0 of 4 (it invents dates and venue lines).
- Type sheet "ABCDEF": klein 4 of 4 right; Z-Image 0 of 4 (the F is missing).
- Bakery sign plus a three-item chalkboard menu: Z-Image 3 of 4 right; klein 0 of 4 (always "Croisant").

So neither is better at lettering overall: klein follows "no other text" better, Z-Image spells small lists better.

Earlier single-seed tests:
- Z-Image Turbo: 4 of 5 (only the long sentence had a typo). Landing-page mockup: all requested words right, no extra text.
- Qwen Image: landing-page mockup had all requested words right but also an extra button and text nobody asked for.

Short, large text works. Text the prompt does not spell out (dates, venues, labels, packaging) is invented, and usually comes out as gibberish with every model.
For real designs, generate the layout without text and add the text in HTML/CSS.

Sizes above 1024 work with all three models (run by the owner, klein 9B up to 2048x2048); times above 1024 are not measured.
Not yet tested: NVIDIA, Intel, macOS, Windows, other AMD GPUs, machines with less memory.
No video support for now.

## Tests

GitHub Actions runs two workflows on hosted runners. Neither has a GPU or models:

- **checks**, on every push and pull request:
  - shellcheck and Python compile checks;
  - web UI server tests (`tests/test_server.py`): pages, assets, every example image, the Host, Origin and JSON rules, paths outside the static folder;
  - a headless Firefox smoke test of the UI (`tests/ui_smoke.py`);
  - an installer dry run;
  - the desktop app install and uninstall.

  Runs on Ubuntu 26.04 and 24.04.
- **engine build**: builds stable-diffusion.cpp at the pinned commit with `install.sh` (Vulkan and CPU, Ubuntu 26.04 and 24.04). Runs when `models.json` or `install.sh` changes, weekly, or by hand.

Image generation needs a GPU and models, so it is measured locally with `mint-bench` (see Measured results).

```bash
python3 -m unittest discover -s tests -v                       # server tests, no engine needed
python3 webui/server.py --port 7861 --sd-port 9 & geckodriver --port 4444 &
python3 tests/ui_smoke.py --ui http://127.0.0.1:7861            # browser test
```

## Known issues

- `sd-server` embeds the absolute model path (which shows your username) in a PNG chunk. `mint-gen` and the web UI
  remove that chunk before saving; images fetched from the server directly still have it.
- After the installer adds you to the `render` group, log out and back in before using the GPU without sudo.

## Usage policy

Do not use this to impersonate real people, to create images of real people without their consent, or to imitate
trademarks and brands. Use original characters. You are responsible for what you generate and for following the licence
of each model you download.

## Licence

MintUI is made by [Havemint](https://havemint.com). © 2026 Havemint and MintUI contributors.

Code: MIT (see `LICENSE`). Third-party components and model licences: see `NOTICE`.

# Setup

MintUI runs image generation entirely on your own machine: one `sd-server` process
([stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp)) on the GPU, this web UI in
front of it, and the `mint-gen` command for the terminal. Nothing is sent anywhere else.

## What you get

- **A web UI** at http://127.0.0.1:7860 to generate, edit and animate images, with prompt help and history
- **A desktop app**: the same UI in its own window, with MintUI in your applications menu
- **Three models**: FLUX.2 klein 9B (default, can edit), Z-Image Turbo and Qwen Image, switchable per image
- **About 150 examples** with working prompts, each with the image it made on this setup
- **A terminal command**, `mint-gen`, that makes exactly the same images as the web UI
- **Services** that start at boot and listen on this machine only
- **Private**: once installed, nothing leaves the machine. No accounts, no telemetry, no cloud service

**Status: v0.6.1-alpha.** Measured on Ubuntu 26.04 with an AMD Radeon 8060S (Ryzen AI Max+ 395), on Ubuntu 24.04 with
NVIDIA cards from the RTX 3070 (8 GB) to the RTX 4090 (Vulkan), and on CPU-only machines. Everything else is untested.

## Requirements

| | |
|---|---|
| System | Linux with systemd (tested: Ubuntu 26.04) |
| GPU | Vulkan-capable (tested: AMD Radeon 8060S). Without one it falls back to the CPU, which is very slow |
| Memory | The default model uses about 9.4 GiB of VRAM. With all three models loaded: 29.6 GiB VRAM + 13.8 GiB of system RAM (measured on a 32 GiB VRAM + 30 GiB RAM machine) |
| Disk | 11 GB for the default model, about 50 GB for all three, plus about 2 GB for the engine build |
| Software | Python 3 and `sudo`; the installer adds the rest (compiler, Vulkan headers, ffmpeg) |

## Install

```bash
git clone https://github.com/havemint/MintUI.git mintui && cd mintui
./install.sh --dry-run                     # shows what it would do, changes nothing
./install.sh --services                    # picks a profile for your memory, starts everything at boot
./install.sh --profile extra --services    # or: all three models
```

The installer:

1. installs system packages (`apt`) and adds you to the `render` and `video` groups for GPU access,
2. builds stable-diffusion.cpp at a tested commit,
3. downloads the models of the chosen profile, each pinned to a fixed version and checked by sha256,
4. runs a smoke test that must produce an image **on the GPU**,
5. with `--services`, installs and starts two system services (below).

Running it again is safe: finished steps are checked and skipped.

| Profile | Models | Download |
|---|---|---|
| `lite` | FLUX.2 klein 9B | 11 GB |
| `standard` | klein 9B + Qwen Image | 40 GB |
| `extra` | klein 9B + Qwen Image + Z-Image Turbo | 50 GB |
| `apache` | Z-Image Turbo + Qwen Image (Apache 2.0 only, no image editing) | 39 GB |

`auto` (the default) picks `standard` when RAM + VRAM is at least 48 GiB, otherwise `lite`.
After the installer adds you to the `render` group, log out and back in once.

**First steps:** open http://127.0.0.1:7860, then the **Examples** page, and press **Use** on any
example to load it into the generator. [Help](help.html) explains every part of the web UI.

## Models

The web UI lists only the models that are installed. Pick one in the **Model** box; it is loaded on
first use and then stays in memory, so switching back is instant.

| Model | Steps / CFG | Can edit | Time here, 768² / 1024² | Best for |
|---|---|---|---|---|
| FLUX.2 klein 9B (default) | 4 / 1 | yes | ~12 s / ~21 s | Most things, editing, GIFs |
| Z-Image Turbo | 8 / 1 | no | ~17 s / ~32 s | Photos and short lettering |
| Qwen Image | 20 / 3 | no | ~2 min (768², first run) | Long layout instructions; slow |

The first image after switching to a model also loads it. Measured here that added a few seconds
for Z-Image; for Qwen Image the 2 minutes above include loading (after a reboot, when the files must
be read from disk again, the first load is slower).

**Licences.** Z-Image Turbo and Qwen Image are Apache 2.0. FLUX.2 klein 9B has the FLUX Non-Commercial
License v2.1: the model itself is for non-commercial use, while the images it makes may be used for any
purpose, including commercial, except training a competing model. Review images before you publish
them and mark them as AI-generated. Need Apache 2.0 only? Install with `--profile apache` (no editing).
Details in `NOTICE`.

## Services

`--services` (or `scripts/install-services.sh` on its own) installs two systemd services. Both
start at boot, restart after a crash and listen on **127.0.0.1 only**:

| Service | What it is | Address |
|---|---|---|
| `sd-server` | the image engine, starts with the default model loaded | http://127.0.0.1:8080 |
| `mintui-webui` | this web UI | http://127.0.0.1:7860 |

```bash
systemctl status sd-server mintui-webui            # are they running?
journalctl -u sd-server -f                     # engine log (loading, speed per step)
sudo systemctl restart mintui-webui                # after changing web UI files
sudo systemctl stop sd-server mintui-webui         # stop both (they start again at boot)
scripts/install-services.sh --dry-run          # show the unit files it writes
```

Neither service has a login, so keep them on 127.0.0.1. To use the UI from another computer, use an
SSH tunnel instead of opening a port: `ssh -L 7860:127.0.0.1:7860 <this-machine>`, then open
http://127.0.0.1:7860 there.

To keep your own images and history on the other computer, run the web UI there and use only the
engine on this machine. Clone the repository on the other computer (no models or engine needed), then:

```bash
ssh -N -L 8080:127.0.0.1:8080 <this-machine>          # the engine, through SSH
python3 webui/server.py                                # this web UI, on the other computer
source cli/mint.sh                                   # mint-gen and mint-anim use the same tunnel
```

The web UI asks the engine which models it has, so the model list matches this machine. Open
http://127.0.0.1:7860 on the other computer. If port 8080 is taken there, forward another port, for
example `-L 18080:127.0.0.1:8080`, and use `--sd-port 18080` and `export SD_PORT=18080`.

## From the terminal

```bash
source cli/mint.sh                                    # add to ~/.bashrc to keep it
mint-gen "a calm mountain lake at golden hour" lake.png -r 1024x1024
mint-gen "same scene in winter, keep the composition" winter.png -i lake.png
mint-gen 'a sign that reads exactly "OPEN"' sign.png -m z-image-turbo
mint-anim "a cat on a windowsill, eyes open, photo" "Close its eyes. Change nothing else." -o blink.gif --fps 2
mint-bench                                                # time a fixed set of images (see below)
mint-gen --help; mint-anim --help; mint-bench --help
```

`mint-gen` and the web UI send the same request, so the same prompt, model, size and seed give the
same image. `mint-anim` works like **Animated GIF** in the web UI: each extra frame edits frame 1
(`--from first`, the default), the frame before (`--from prev`), or is drawn again (`--from new`). Every image in the UI has a **Copy CLI** button with its command.

`mint-bench` makes the same fixed images every time (one prompt, seed 42, each model's own steps and CFG) and
times them: text to image and edit with FLUX.2 klein 9B at 768×768 and 1024×1024, and with `--suite full`
also Z-Image Turbo and Qwen Image if installed. Run it on the machine with `sd-server` while nothing else is
generating. It prints a table and saves `gen/bench/bench-<date>.json` with the OS, CPU, RAM, GPU, engine
version and times. The file has no hostname, username, paths or IP addresses, so it can be shared as is.

## Desktop app

The same web UI in its own window, with the MintUI icon in your applications menu. It uses the system's
WebKitGTK through pywebview (`python3-webview`), with no browser and no extra runtime.

```bash
./install.sh --desktop                                  # or: scripts/install-desktop.sh
scripts/install-desktop.sh --user NAME                  # for another user, e.g. your desktop login (uses sudo)
scripts/install-desktop.sh --uninstall                  # remove it again
```

Open **MintUI** from the applications menu, or run `~/.local/bin/mintui`. It uses the running `mintui-webui`
service. Without the service it starts the web UI itself while the window is open, if it can read the MintUI
folder. Links to other sites open in your browser. The installer only writes into your home folder
(`~/.local/share/mintui/`, `~/.local/share/applications/mintui.desktop`, the icons and `~/.local/bin/mintui`).

## Where things are

| Path | What |
|---|---|
| `gen/web-ui/` | Everything you make in the web UI; `history.jsonl` lists it. Delete with ✕ or **Clear history** in the UI, or remove files here |
| `state/webui.json` | The model selected in the web UI |
| `models/` | Model files, sorted into `diffusion_models/`, `text_encoders/` and `vae/` |
| `docs/PROMPTS.md` | The prompt library behind the Examples page (also a runnable script) |
| `webui/static/examples/` | The example images |
| `engine/` | The stable-diffusion.cpp build |
| `app/mintui.py` | The desktop app (installed copy: `~/.local/share/mintui/`) |

## Troubleshooting

| Problem | What to do |
|---|---|
| Status pill is red | `systemctl status sd-server`; if it is stopped, `sudo systemctl start sd-server` |
| `systemctl status` says *start condition unmet* | The services point at a MintUI folder that was moved or deleted. From the folder you use now: `./install.sh --services` (add `--sd-port 18080` if 8080 is taken) |
| `systemctl status` says *start-limit-hit* | The engine failed 10 times in a row, often because its port is taken. `journalctl -u sd-server -n 30` shows why; fix it, then `sudo systemctl reset-failed sd-server && sudo systemctl start sd-server` |
| Very slow, GPU idle | The engine started without GPU access and runs on the CPU. `journalctl -u sd-server \| grep ggml_vulkan` must show your GPU, not `No devices found`. Check that the service user is in the `render` group, then restart the service |
| First image after a model switch is slow | Expected: the model is being loaded. Later images are faster |
| Out of memory with all three models | Restart `sd-server` to unload them; it starts with the default model only |
| "Another image is being generated" | One job runs at a time; yours starts when it finishes |
| GIF fails | `ffmpeg -version` must work (`sudo apt install ffmpeg`) |

## Uninstall

```bash
scripts/install-services.sh --uninstall   # stops and removes both services
scripts/install-desktop.sh --uninstall   # if you added the desktop app (before removing the folder)
rm -rf mintui               # the folder, including models and your images in gen/
```

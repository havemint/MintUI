# sd-studio

Your own private image generation server, set up with one script. It wraps
[stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp); it does not include an inference engine of its own.

**Status: v0.1, early.** Linux only. Tested on exactly one machine (see below). Everything else is untested.

## What it does today

- Builds stable-diffusion.cpp at a pinned, tested commit (Vulkan, or CPU if no GPU is found).
- Downloads permissively licensed models (Apache 2.0), each pinned to a repo commit and checked by sha256.
- Runs a smoke test that must produce an image **on the GPU**.
- `cli/sd-gen.sh`: a shell client for text-to-image and image editing against the server.

No model weights are included in this repository. They are downloaded to your machine by the installer.

## Install

```bash
git clone <this repo> sd-studio && cd sd-studio
./install.sh --dry-run     # see what it will do, changes nothing
./install.sh               # uses sudo only to install packages and add you to the GPU groups
```

Options: `--profile lite|standard|auto`, `--backend vulkan|cpu|auto`, `--skip-deps`, `--skip-build`,
`--skip-models`, `--skip-smoke`. Re-running is safe: finished steps are verified and skipped.

Profiles (from `models.json`):

| Profile | Models | Download |
|---|---|---|
| lite | FLUX.2 klein 4B | ~8.6 GB |
| standard | klein 4B + Qwen Image Q8 | ~37 GB |
| extra (opt-in) | standard + Z-Image Turbo Q8 | ~48 GB |

`auto` never picks `extra`. It picks `standard` when RAM + dedicated VRAM is at least 48 GiB. That threshold is a guess that has not been tested below 62 GiB.

## Use

Start the server (localhost only):

```bash
M=models/flux2-klein-4b
engine/stable-diffusion.cpp/build/bin/sd-server --listen-ip 127.0.0.1 --listen-port 8080 \
  --diffusion-model $M/flux-2-klein-4b-Q8_0.gguf --llm $M/Qwen3-4B-Q8_0.gguf --vae $M/flux2-vae.safetensors
```

Then, in another terminal:

```bash
source cli/sd-gen.sh
sd-gen "a serene mountain lake at sunrise" lake.png -r 1024x1024
sd-gen "make it night time, keep the composition" night.png -i lake.png -r 1024x1024
```

Run only one server process at a time. To reach it from another machine, keep it off `0.0.0.0` unless you add
`--api-key-file <file>` (clients then send `Authorization: Bearer <key>`).

## Measured results

One machine: GMKtec EVO-X2, Ryzen AI Max+ 395, Radeon 8060S, 30 GiB RAM + 32 GiB VRAM, Ubuntu 26.04, Vulkan (RADV, Mesa 26.0.8), sd.cpp 95bb623.

| Model | Settings | Size | Time |
|---|---|---|---|
| klein 4B Q8 | 4 steps, CFG 1 | 1024x1024 | ~12 s through the server |
| klein 4B Q8 | edit mode | 1024x1024 | ~25 s |
| Qwen Image Q8 | 20 steps, CFG 3 | 1024x640 | ~156 s (6.7 s/it) |
| Z-Image Turbo Q8 | 8 steps, CFG 1 | 1024x1024 | ~32 s |
| Z-Image Turbo Q8 | 8 steps, CFG 1 | 1024x640 | ~21 s |

Text in images (one seed per test, so indicative only):
- klein 4B: 3 of 5 test signs exactly right (short words fine, long sentences misspelled).
- Z-Image Turbo: 4 of 5 (only the long sentence had a typo). Landing-page mockup: all requested words right, no extra text.
- Qwen Image: landing-page mockup had all requested words right but also an extra button and text nobody asked for.

For real designs, generate the layout without text and add the text in HTML/CSS.

Not yet tested: NVIDIA, Intel, macOS, Windows, other AMD GPUs, machines with less memory, sizes above 1024 with these models.
No video support for now.

## Known issues

- Generated PNGs embed generation metadata, **including the absolute path of the model file** (which shows your
  username). Strip metadata before sharing, or run with `--disable-image-metadata`.
- After the installer adds you to the `render` group, log out and back in before using the GPU without sudo.

## Usage policy

Do not use this to impersonate real people, to create images of real people without their consent, or to imitate
trademarks and brands. Use original characters. You are responsible for what you generate and for following the licence
of each model you download.

## Licence

Code: MIT (see `LICENSE`). Third-party components and model licences: see `NOTICE`.

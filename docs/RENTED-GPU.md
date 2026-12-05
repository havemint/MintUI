# Benchmarking on rented GPUs

How HaveMint fills the gaps friends' machines leave (mostly NVIDIA cards of different sizes) with hourly GPU
rentals, for about $15-20 in total. One script does the work: `scripts/remote-bench.sh`.

## What to rent, in order

The point is minimum requirements and a realistic range of speeds, so rent **consumer** cards. Datacenter
cards (A100, H100, L4) say little about what users own.

| # | GPU | VRAM | Profile | Answers | Est. cost per run |
|---|---|---|---|---|---|
| 1 | RTX 3060 (not on Runpod; use Vast.ai) | 12 GB | `extra` | the likely "minimum recommended" card; first NVIDIA result at all | ~$0.15 |
| 2 | RTX 4060 or 3060 Ti / 3070 | 8 GB | `lite` | does klein 9B run on 8 GB, and how much spills into RAM? | ~$0.15 |
| 3 | RTX 4060 Ti | 16 GB | `extra` | common mid-range card | ~$0.25 |
| 4 | RTX 3090 | 24 GB | `extra` | fast card many enthusiasts own | ~$0.35 |
| 5 | RTX 4090 | 24 GB | `extra` | the top consumer speed | ~$0.60 |
| 6 | RTX 5060 Ti 16 GB or RTX 5070 | 12-16 GB | `extra` | what people buy new today (Blackwell drivers) | ~$0.30 |
| 7 | No GPU, 32 GB RAM, 8+ cores | - | `lite`, `--backend cpu --suite quick` | the "CPU only" line | ~$0.20 |

Costs are estimates: about 1-1.5 hours per machine at typical marketplace prices from memory, not quotes. Check
the hourly price when renting; it changes daily. Most of the time is the engine build and model download, not the
benchmark. The whole table is likely a few dollars, so the $15-20 budget leaves room for failed instances,
repeats, and extra cards (an RTX 5090, or an AMD card if one is ever offered). Skip any row a friend's report
already covers.

## One-time setup

1. **Account:** [Vast.ai](https://vast.ai) is the cheapest for consumer cards and also offers VM instances;
   [RunPod](https://www.runpod.io) is the alternative. Add $15-20 of credit; do not enable auto top-up.
2. **SSH key just for rentals:**
   ```bash
   ssh-keygen -t ed25519 -f ~/.ssh/mintui_rent -C mintui-rent
   cat ~/.ssh/mintui_rent.pub        # paste into the provider's SSH keys page
   ```

## For each machine

### 1. Rent it

- **Filter:** the GPU from the table, 1 GPU, **disk ≥ 80 GB** (`extra`) or ≥ 30 GB (`lite`), RAM ≥ 32 GB,
  reliability ≥ 98%, download speed ≥ 500 Mbps.
- **Type:** a **VM** instance if the offer has one (Vast.ai: VM filter). It behaves like a real Linux machine
  (systemd, normal drivers). A container works too, but see the next point.
- **Image:** Ubuntu 22.04 or 24.04 (for example `nvidia/cuda:12.6.3-base-ubuntu24.04` or the provider's Ubuntu
  template).
- **Environment variable (containers):** `NVIDIA_DRIVER_CAPABILITIES=all`. Without it, NVIDIA containers get only
  CUDA, not Vulkan, and MintUI would fall back to the CPU. (Vast.ai: add `-e NVIDIA_DRIVER_CAPABILITIES=all` to
  the Docker options; RunPod: add it under Environment Variables.)

The provider shows an SSH command like `ssh -p 41234 root@ssh5.vast.ai`. You need the port and `user@host`.

### 2. Check it (1 minute, before anything else)

```bash
scripts/remote-bench.sh -i ~/.ssh/mintui_rent -p 41234 --check root@ssh5.vast.ai
```

It installs a few small tools and prints the OS, CPU, RAM, free disk, GPU and what Vulkan sees.
It must end with **"Good: Vulkan sees the GPU."** If not, see [If Vulkan sees no GPU](#if-vulkan-sees-no-gpu).
Destroying a bad instance after the check costs a few cents.

### 3. Run it

```bash
scripts/remote-bench.sh -i ~/.ssh/mintui_rent -p 41234 \
  --profile extra --note "vast.ai, RTX 3060 12 GB, container" root@ssh5.vast.ai
```

For large images (2048 px; the 1024 cases run again so the numbers compare on the same machine) add
`--suite large`. 2K needs more GPU memory and can take minutes per image: a case that fails or takes over 15 minutes
is recorded as failed and the rest go on. Rent the fastest cards first and stop going down the list once 2K no
longer works. There is no native 4K case: at 4096 px these models lose the composition (a tiny subject in an empty
frame), so 4K is made by upscaling a 2K image.

For the 8 GB card use `--profile lite`. For the CPU-only machine use
`--profile lite --backend cpu --suite quick`.

The engine listens on port 8080 on the machine. If something else already uses it (the check says so; Docker often does), add `--sd-port 18080` or another free port.

It checks the machine again, copies this checkout (the committed state, so unpushed commits are tested too), runs `install.sh`, starts `sd-server`, runs `mint-bench`, bundles the report and copies it back to
`gen/bench/rented/`. Progress lines appear every 30 seconds. Expect 45-90 minutes.

The remote job runs under `nohup`: if your laptop sleeps or the connection drops, it keeps going. Collect it later:

```bash
scripts/remote-bench.sh -i ~/.ssh/mintui_rent -p 41234 --fetch root@ssh5.vast.ai
```

### 4. Destroy the instance

**Right away, in the provider's console.** "Stop" may still bill for storage; **destroy / terminate** it.
Check the billing page at the end of the day.

## If Vulkan sees no GPU

`--check` already repairs the two common container problems: the NVIDIA Vulkan library is present but its ICD
file is missing, or the ICD loads NVIDIA's GLX entry point, which fails without a display
(`ERROR_INCOMPATIBLE_DRIVER`); it then adds an ICD for the EGL entry point, which works headless. If it still says Vulkan sees no GPU:

1. A container without `NVIDIA_DRIVER_CAPABILITIES=all`: destroy it, rent again with the variable set.
2. Still nothing: destroy it and rent a **VM** instance or another host. Some hosts' drivers lack Vulkan support.
3. Do not benchmark it anyway: a CPU fallback on a GPU machine gives misleading numbers.

## The CPU-only machine

Any cloud VM without a GPU, with 32 GB RAM and 8 or more dedicated cores, running Ubuntu (hourly billing at
Hetzner Cloud, DigitalOcean and others). Use `--backend cpu --profile lite --suite quick`. Do not use the
havemint.com VPS: it hosts other sites, and a CPU benchmark would slow them all down for an hour.

## Afterwards

```bash
scripts/bench_table.py gen/bench/rented/ reports-from-friends/     # one table, fastest first
```

That table goes into the README's Measured results and the Performance section on havemint.com/mintui. Keep in
mind when writing it up:

- Rented machines have fast datacenter downloads; home installs take longer (11-50 GB).
- Container and VM drivers can differ slightly from desktop drivers; label rows as "rented" vs "friend's PC".
- Use the peak RAM of the 8 GB card and the CPU run to write the minimum requirements.

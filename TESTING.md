# Testing MintUI on your machine

Thank you for helping. MintUI has been measured on one AMD desktop and on rented NVIDIA cards (see Measured
results in the README). Every other machine tells us something new, especially AMD and Intel GPUs, 8 GB cards and laptops: whether it installs, whether it uses the GPU, how long an image takes and
how much memory it needs. A failed install is a useful report too.

**Time:** about 15 minutes of your attention, plus downloads (11 GB to 50 GB) and a few minutes of building.
**Your data:** MintUI sends nothing anywhere. The report you share holds your hardware, timings and logs, with your
username, home folder and hostname replaced. You look through it before you send it.

## Can my machine test?

| Machine | Can test? |
|---|---|
| Linux with an AMD, NVIDIA or Intel GPU (Debian, Ubuntu or a derivative) | Yes |
| Linux without a usable GPU | Yes, on the CPU (`--backend cpu`): slow, but we want that number too |
| Two or more GPUs | Yes; see [Two GPUs](#two-gpus) |
| Other Linux distributions (Fedora, Arch, …) | Not yet: the installer uses `apt` |
| macOS | Not yet. Tell us your Mac model anyway: it helps us decide on a Mac version |
| Windows | Not yet. WSL2 with an NVIDIA GPU is untested; try it only if you are comfortable debugging |

You need `sudo`, free disk space (see the profiles below) and a working GPU driver. Check that Vulkan sees your
GPU: `vulkaninfo --summary` (package `vulkan-tools`) should list it, not only `llvmpipe`.
NVIDIA: use the proprietary driver (for example `nvidia-driver-570`), which includes Vulkan.

## Steps

```bash
# 1. Get the code: the archive HaveMint emailed you (ask hello@havemint.com), or a clone if you have access
tar -xzf mintui-*.tar.gz && cd mintui        # or: git clone https://github.com/havemint/MintUI.git mintui && cd mintui

# 2. See what the installer will do; this changes nothing
./install.sh --dry-run

# 3. Install, keeping a log (pick a profile below; auto chooses from your memory)
./install.sh --services 2>&1 | tee install.log
```

If the installer says so, log out and back in (it adds you to the `render` and `video` groups).

| Profile | Models | Download | Benchmark covers |
|---|---|---|---|
| `lite` | FLUX.2 klein 9B | ~11 GB | klein generate and edit |
| `standard` | + Qwen Image | ~40 GB | + Qwen Image |
| `extra` | + Z-Image Turbo | ~50 GB | everything (best, if you have the space) |

```bash
# 4. Try it: open http://127.0.0.1:7860, make an image, then edit it (upload a photo and describe a change)

# 5. Benchmark. Close games, browsers with video and other GPU programs; plug laptops in.
source cli/mint.sh
mint-bench --suite full --note "desktop, RTX 3060, stock clocks"

# 6. Bundle the report
scripts/tester-report.sh install.log
```

`mint-bench --suite full` takes 5 to 30 minutes, longer on small GPUs or the CPU. It skips models you did not
install. If it seems stuck on a "first image", that is the model loading; give it 10 minutes.

**7. Send it.** Email the `mintui-report-….tar.gz` from step 6 to hello@havemint.com, with a line about what you
saw. (Testers with repository access can also open a [Test report](https://github.com/havemint/MintUI/issues/new/choose) issue.)

## If something fails

Stop where it failed, run `scripts/tester-report.sh install.log` anyway and send the report with what you saw.
Please do not spend long fixing it yourself; the failure is what we need to know about.

## Two GPUs

sd-server runs on one GPU: the first Vulkan device. One benchmark per card is the most useful:

```bash
vulkaninfo --summary | grep -E '^GPU|deviceName'    # the Vulkan order: GPU0, GPU1, …
sudo systemctl edit sd-server                        # add these two lines, save, close:
#   [Service]
#   Environment=GGML_VK_VISIBLE_DEVICES=1
sudo systemctl restart sd-server
mint-bench --suite full --note "second GPU only (Vulkan 1)"
```

Repeat with `0` for the first card. Afterwards `sudo systemctl revert sd-server` undoes the change. Run
`scripts/tester-report.sh` once per benchmark, or attach each `gen/bench/bench-*.json`.

## Remove MintUI afterwards

```bash
sudo systemctl disable --now sd-server mintui-webui
sudo rm /etc/systemd/system/sd-server.service /etc/systemd/system/mintui-webui.service && sudo systemctl daemon-reload
scripts/install-desktop.sh --uninstall               # only if you used --desktop
cd .. && rm -rf mintui                               # the code, engine, models and your images
```

The installer also added build packages (`cmake`, `libvulkan-dev`, …) and your user to the `render` and `video`
groups; those are harmless to keep.

## For HaveMint: collecting results

Rented-GPU runs: [docs/RENTED-GPU.md](docs/RENTED-GPU.md).

While the repository is private, testers get the code by email: `scripts/tester-archive.sh` makes
`gen/mintui-<commit>.tar.gz` (the committed state, unpacking to `mintui/`). Reports come back by email; save them in
one folder and build the table:


```bash
scripts/bench_table.py reports/            # Markdown table of every report, fastest first
scripts/bench_table.py reports/ --csv      # the same as CSV
```

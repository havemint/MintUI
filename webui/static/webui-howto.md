# Web UI reference

Details for running, scripting and extending the web UI. For using it, see [Help](help.html).

## Running it

On a machine set up with `./install.sh --services` the UI runs as the `sd-webui` service at
http://127.0.0.1:7860. To run a second copy by hand, for example while changing its files:

```bash
cd sd-studio/webui
python3 server.py --port 7861
```

It needs only Python 3: no packages, no build step.

| Flag | Default | Meaning |
|---|---|---|
| `--port` | `7860` | Port of the web UI |
| `--bind` | `127.0.0.1` | Address it listens on. It has no login: keep 127.0.0.1 |
| `--sd-host` | `127.0.0.1` | Where `sd-server` runs. Must be a loopback address unless `--allow-remote-sd` is given |
| `--sd-port` | `8080` | `sd-server` port |
| `--allow-remote-sd` | off | Allow a non-loopback `--sd-host` (only for an `sd-server` you trust) |

Clicking the status pill changes the server port (and host, within the same rule) until the UI restarts.

## Security

The UI is meant for the machine it runs on.

- It listens on 127.0.0.1 and only talks to a loopback `sd-server`.
- POST requests must be JSON. A browser request must come from the UI's own origin, and the `Host`
  header must be one the UI listens on. This stops other web pages you visit from using it
  (cross-site requests and DNS rebinding). `curl` without an `Origin` header works.
- Pages are sent with a strict Content-Security-Policy and may not be framed.
- Saved PNGs do not contain your folder paths (the engine's chunk with absolute model paths is removed).

## HTTP API

| Method | Path | Body / result |
|---|---|---|
| `POST` | `/api/generate` | `{prompt, size, steps, cfg, seed, model?, filename?, folder?, input_path? \| input_b64?}` → saved record |
| `GET` | `/api/history` | Everything made in the UI, newest first |
| `GET` | `/api/models` | Models from `models.json`: installed, can edit, steps/CFG, measured times; plus `selected` |
| `POST` | `/api/model` | `{id}` saves the selected model |
| `POST` | `/api/cancel` | Cancels the running job |
| `POST` | `/api/delete` | `{file}` deletes one History item (a GIF with its frames) from disk |
| `POST` | `/api/clear` | Deletes every file History lists and empties it; other files stay |
| `GET` | `/api/status` | `{online, sd_host, sd_port, busy, started, selected, gpu}` |
| `POST` | `/api/gif` | `{frames: [paths], fps, pingpong?, width?, name?, folder?, out?}` → builds a GIF |
| `POST` | `/api/config` | `{sd_host, sd_port}` changes the target server (loopback only by default) |

```bash
curl -s localhost:7860/api/generate -H 'Content-Type: application/json' \
  -d '{"prompt":"a red fox in fresh snow","size":"1024x1024","seed":42,"model":"z-image-turbo","steps":8}'
```

`input_path` accepts an image under `gen/` or one of the shipped examples (`examples/...`).
Without `model`, the model selected in the UI is used.

## The Examples page

Examples come from `docs/SD-GEN-PROMPTS.md`, a runnable shell script in Markdown: `---` separates
blocks, `## Name` starts a category, and a `# comment` directly above a command becomes the example's
title. Only examples that have an image are shown.

After adding prompts:

```bash
python3 webui/build_examples.py          # re-read the prompts file into static/examples.json
python3 scripts/render_examples.py       # render the images that are missing (needs sd-server)
```

`build_examples.py` runs each block in a restricted bash where `sd-gen` and `ffmpeg` only print their
arguments, so loops and `$STYLE` variables expand exactly as for real, but nothing is generated.
`render_examples.py` re-reads the prompts the same way, then renders the missing images in file order (so an edit's input exists first),
keeps full-size PNGs in `gen/examples-src/` and saves compressed WebP files (GIFs for animations) to
`webui/static/examples/<category>/`. `--only name.png`, `--category 01-basics` and `--redo` narrow or
repeat a run.

## Files

| Path | What |
|---|---|
| `webui/server.py` | The server: API, static files, security checks |
| `webui/static/` | Pages, scripts, `prompt-kit.json` (templates, phrase chips, idea words: edit and reload) |
| `gen/web-ui/` | Images made in the UI and `history.jsonl` |
| `state/webui.json` | The selected model |

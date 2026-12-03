# sd-studio web UI

```bash
python3 server.py            # http://127.0.0.1:7860, talks to sd-server on 127.0.0.1:8080
python3 build_examples.py    # rebuild static/examples.json after editing ../docs/SD-GEN-PROMPTS.md
```

- `index.html`: pick a model, generate and edit images, make GIFs. Results are saved to `../gen/web-ui/`.
- `examples.html`: every prompt from `../docs/SD-GEN-PROMPTS.md` with its image from `../gen/` (local only, not in git).
- `setup.html`: the web UI guide, the project README and the raw prompts file.

Security: listens on 127.0.0.1 only, has no login, accepts JSON POSTs from its own origin only and
only talks to a loopback `sd-server` unless started with `--allow-remote-sd`.

Full guide: the **Setup** page, or `static/webui-howto.md`.

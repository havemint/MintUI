# sdstudio web UI

```bash
python3 server.py            # http://127.0.0.1:7860, talks to sd-server on 127.0.0.1:8080
python3 build_examples.py    # rebuild static/examples.json after editing ../docs/SD-GEN-PROMPTS.md
python3 ../scripts/render_examples.py   # render missing example images (needs sd-server)
```

- `index.html`: pick a model, generate and edit images, make GIFs. Results are saved to `../gen/web-ui/`.
- `examples.html`: the prompt library `../docs/SD-GEN-PROMPTS.md`, each example with its image from `static/examples/`.
- `setup.html`: setup (`static/setup.md`), the web UI reference (`static/webui-howto.md`) and the prompt library.
- `help.html`: how to use the UI.

Security: listens on 127.0.0.1 only, has no login, accepts JSON POSTs from its own origin only and
only talks to a loopback `sd-server` unless started with `--allow-remote-sd`.

Full guides: the **Help** and **Setup** pages.

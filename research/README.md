# M1 research infrastructure

Run these commands on the M1 from the repository root. The 3.11 environment and Guild runs live under `.storage/`; data and models stay in M1 DVC. The project interpreter is the separate Python 3.14 environment.

```sh
uv python install 3.11
uv venv --python 3.11 .storage/research-venv
uv pip install --python .storage/research-venv/bin/python -r research/requirements-locked.txt
mkdir -p .storage/research-guild
.storage/research-venv/bin/python -V
.storage/research-venv/bin/guild --version
.storage/research-venv/bin/tensorboard --version
```

A standalone Guild smoke check is:

```sh
cd research
GUILD_HOME=../.storage/research-guild ../.storage/research-venv/bin/guild run infrastructure:smoke seed=3 scale=4 -y --no-gpus
```

The M1 publisher receives typed research requests on its private socket. Each accepted job gets a separate user systemd unit and durable JSON ID in `.storage/research/jobs/`. The browser can reconnect and query the ID. Currently only the bounded smoke operation is callable in ChessVision. Step 8.4 will add training recipes and optional private Guild View and TensorBoard viewers.

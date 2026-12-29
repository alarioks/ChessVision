"""Small deterministic Guild smoke job. No data or model weights."""
import argparse
import json
import os
import sys

parser = argparse.ArgumentParser()
parser.add_argument("--seed", type=int, default=1)
parser.add_argument("--scale", type=int, default=1)
args = parser.parse_args()
metric = args.seed * args.scale
print(json.dumps(dict(metric=metric, python=sys.executable,
                      guild_run=os.getenv("GUILD_RUN_ID"))), flush=True)
print(f"metric: {metric}", flush=True)

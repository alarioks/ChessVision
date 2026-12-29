"""Immutable research records, links, reports and reproduction plans on M1."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from secrets import token_hex
import subprocess
import sys

import numpy as np

from chessvision.metrics import balanced_accuracy, confusion, recall_per_class


ROOT = Path("results/step-7-baselines/trace")
ID = re.compile(r"cv-(?:exp|run|sweep|eval|model|report|deploy)-[0-9a-f]{16}")
EXTERNAL = re.compile(r"(?:game-\d{8}-\d{6}-[0-9a-f]{8}|lab-\d{8}-\d{6}-[0-9a-f]{8}|arc-[0-9a-f]{24})")
RELEASE = re.compile(r"[a-z0-9][a-z0-9_-]{0,79}")
KINDS = {"experiment": "exp", "training": "run", "sweep": "sweep",
         "evaluation": "eval", "model": "model", "report": "report", "deployment": "deploy"}
SCHEMA = 1


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def revision():
    return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()


def path_for(key):
    if not isinstance(key, str) or not ID.fullmatch(key):
        raise ValueError("Invalid research record ID")
    return ROOT / "records" / (key + ".json")


def read(key):
    path = path_for(key)
    if not path.is_file() or path.is_symlink():
        raise ValueError("Unknown research record")
    record = json.loads(path.read_text())
    if record.get("id") != key or record.get("schema_version") != SCHEMA:
        raise ValueError("Research record version or ID mismatch")
    return record


def _text(value, name, limit=500, *, multiline=False):
    printable = isinstance(value, str) and (value.isprintable() or multiline and all(
        character.isprintable() or character in "\n\t" for character in value))
    if not printable or not 1 <= len(value.strip()) <= limit:
        raise ValueError("Invalid " + name)
    return value.strip()


def _id_list(values):
    if not isinstance(values, list) or len(values) != len(set(values)) or any(
            not isinstance(x, str) or not (ID.fullmatch(x) or EXTERNAL.fullmatch(x) or
                                           x.startswith("release:") and RELEASE.fullmatch(x[8:])) for x in values):
        raise ValueError("Invalid related record IDs")
    return values


def create(kind, fields, *, links=None, parent=None, status="complete", record_id=None):
    """Write a new versioned record; an existing ID is never overwritten."""
    if kind not in KINDS or not isinstance(fields, dict) or status not in (
            "planned", "queued", "running", "complete", "failed", "cancelled", "interrupted"):
        raise ValueError("Invalid research record")
    links = _id_list(links or [])
    if parent is not None:
        read(parent)
        links = _id_list([*links, parent])
    key = record_id or "cv-" + KINDS[kind] + "-" + token_hex(8)
    if not ID.fullmatch(key) or not key.startswith("cv-" + KINDS[kind] + "-"):
        raise ValueError("Invalid record ID for kind")
    record = dict(schema_version=SCHEMA, id=key, kind=kind, created_at=datetime.now(timezone.utc).isoformat(),
                  code_revision=revision(), status=status, parent=parent, links=links, fields=fields)
    path = path_for(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(record, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    return record


def experiment(request):
    fields = {name: _text(request.get(name), name) for name in
              ("hypothesis", "baseline", "changed_variable", "budget", "selection_metric")}
    recordings = _id_list(request.get("recording_ids", []))
    if any(ID.fullmatch(value) or value.startswith("release:") for value in recordings):
        raise ValueError("Recording links must use existing recording IDs")
    fields["recording_ids"] = recordings
    return create("experiment", fields, links=recordings)


def release_ref(name):
    if not isinstance(name, str) or not RELEASE.fullmatch(name):
        raise ValueError("Invalid dataset release ID")
    pointer = Path("data/releases") / (name + ".dvc")
    folder = Path("data/releases") / name
    if not pointer.is_file() or pointer.is_symlink() or not (folder / "release.json").is_file():
        raise ValueError("Dataset release unavailable on M1")
    info = json.loads((folder / "release.json").read_text())
    source_ids = [s["id"] for s in info.get("sources", [])]
    if not source_ids and (folder / "sources.json").is_file():
        source_ids = sorted(json.loads((folder / "sources.json").read_text()))
    return dict(id=name, pointer_sha256=file_hash(pointer),
                manifest_sha256=file_hash(folder / "manifest.csv"),
                split_sha256=file_hash(folder / "split.json"), source_ids=source_ids)


def register_run(experiment_id, release, command, *, launcher, seed, config,
                 dependency_locks=None, starting_weights=None, guild_id=None,
                 deterministic=None, tolerances=None, status="complete", parent=None,
                 producer_revision=None, output_paths=None):
    if read(experiment_id)["kind"] != "experiment":
        raise ValueError("Expected an experiment ID")
    if (launcher not in ("standalone", "guild", "workspace") or type(seed) is not int or
            not isinstance(command, list) or not command or any(not isinstance(arg, str) for arg in command) or
            not isinstance(config, dict)):
        raise ValueError("Invalid run settings")
    if command[:3] not in (["python", "-m", "tools.eval_baselines"], ["python", "-m", "tools.train"]):
        raise ValueError("Unrecognized run command")
    locks = []
    for name in dependency_locks or []:
        path = Path(name)
        if path.is_absolute() or ".." in path.parts or not path.is_file() or path.is_symlink():
            raise ValueError("Missing dependency lock")
        locks.append(dict(path=name, sha256=file_hash(path)))
    weights = None
    if starting_weights:
        path = Path(starting_weights)
        if (path.is_absolute() or ".." in path.parts or not path.parts or path.parts[0] not in ("runs", "data") or
                not path.is_file() or path.is_symlink()):
            raise ValueError("Missing starting weights")
        weights = dict(path=starting_weights, sha256=file_hash(path))
    outputs = []
    for name in output_paths or []:
        path = Path(name)
        if (path.is_absolute() or ".." in path.parts or not path.parts or path.parts[0] not in ("runs", "results") or
                not path.is_file() or path.is_symlink()):
            raise ValueError("Missing run output")
        outputs.append(dict(path=name, sha256=file_hash(path)))
    fields = dict(experiment_id=experiment_id, release=release_ref(release), launcher=launcher,
                  command=command, seed=seed, config=config, dependency_locks=locks,
                  starting_weights=weights, guild_id=guild_id,
                  outputs=outputs,
                  environment=dict(python=sys.version.split()[0], executable=sys.executable),
                  producer_revision=producer_revision or revision(),
                  deterministic=deterministic or {}, tolerances=tolerances or {})
    return create("training", fields, links=[experiment_id, "release:" + release], parent=parent, status=status)


def register_evaluation(run_id, matrix, sample_ids, *, label_names, board_score=None,
                        selection_set="val", parent=None, checkpoint=None):
    if (read(run_id)["kind"] != "training" or not isinstance(sample_ids, list) or not sample_ids or
            any(not isinstance(value, str) or not value for value in sample_ids)):
        raise ValueError("Expected a run and sample IDs")
    if not isinstance(label_names, list) or not label_names:
        raise ValueError("Expected class names")
    counts = np.asarray(matrix)
    if counts.shape != (len(label_names), len(label_names)) or counts.dtype.kind not in "iu" or np.any(counts < 0):
        raise ValueError("Invalid confusion matrix")
    score = balanced_accuracy(counts)
    weights = None
    if checkpoint is not None:
        path = Path(checkpoint)
        if (path.is_absolute() or ".." in path.parts or not path.parts or path.parts[0] not in ("runs", "data") or
                not path.is_file() or path.is_symlink()):
            raise ValueError("Missing frozen checkpoint")
        weights = dict(path=checkpoint, sha256=file_hash(path))
    fields = dict(run_id=run_id, release=read(run_id)["fields"]["release"],
                  selection_set=selection_set, sample_count=len(sample_ids), sample_ids=sample_ids,
                  sample_ids_sha256=digest(sample_ids),
                  checkpoint=weights,
                  labels=label_names, confusion=counts.tolist(), recall=recall_per_class(counts).tolist(),
                  balanced_accuracy=score, board_accuracy=board_score)
    # JSON does not accept NaN: represent an absent-class recall explicitly.
    fields["recall"] = [None if np.isnan(x) else float(x) for x in fields["recall"]]
    return create("evaluation", fields, links=[run_id], parent=parent)


def register_sweep(experiment_id, trial_ids, *, search_space, budget, status="complete"):
    if read(experiment_id)["kind"] != "experiment":
        raise ValueError("Expected an experiment ID")
    trials = _id_list(trial_ids)
    if any(read(key)["kind"] != "training" for key in trials) or not isinstance(search_space, dict):
        raise ValueError("Expected run IDs and a search space")
    return create("sweep", dict(experiment_id=experiment_id, trials=trials,
                                search_space=search_space, budget=_text(budget, "budget")),
                  links=[experiment_id, *trials], status=status)


def register_model(run_id, checkpoint, *, evaluation_ids, class_order, parent=None):
    if read(run_id)["kind"] != "training":
        raise ValueError("Expected a training run")
    evaluations = _id_list(evaluation_ids)
    if any(read(key)["kind"] != "evaluation" for key in evaluations):
        raise ValueError("Expected evaluation IDs")
    path = Path(checkpoint)
    if (path.is_absolute() or ".." in path.parts or not path.parts or path.parts[0] not in ("runs", "data") or
            not path.is_file() or path.is_symlink() or not isinstance(class_order, list) or not class_order):
        raise ValueError("Missing model checkpoint or class order")
    fields = dict(run_id=run_id, checkpoint=dict(path=checkpoint, sha256=file_hash(path)),
                  evaluations=evaluations, class_order=class_order)
    return create("model", fields, links=[run_id, *evaluations], parent=parent)


def register_deployment(model_id, *, bundle, device, verification_id, parent=None):
    if read(model_id)["kind"] != "model" or not isinstance(verification_id, str):
        raise ValueError("Expected a model and verification ID")
    path = Path(bundle)
    if (path.is_absolute() or ".." in path.parts or not path.parts or path.parts[0] not in ("runs", "data") or
            not path.is_file() or path.is_symlink()):
        raise ValueError("Missing deployment bundle")
    fields = dict(model_id=model_id, bundle=dict(path=bundle, sha256=file_hash(path)),
                  device=_text(device, "device"), verification_id=verification_id)
    return create("deployment", fields, links=[model_id], parent=parent)


def report(evaluation_ids, conclusion, *, parent=None):
    ids = _id_list(evaluation_ids)
    if not ids:
        raise ValueError("Select an evaluation")
    evaluations = [read(key) for key in ids]
    if any(item["kind"] != "evaluation" for item in evaluations):
        raise ValueError("Reports require evaluation IDs")
    conclusion = _text(conclusion, "operator conclusion", 2000, multiline=True)
    sources = [{"id": r["id"], "sha256": file_hash(path_for(r["id"]))} for r in evaluations]
    if parent:
        previous = read(parent)
        if previous["kind"] != "report" or previous["fields"]["evaluations"] != sources:
            raise ValueError("Report sources changed; inspect before regenerating")
    key = "cv-report-" + token_hex(8)
    generator = revision()
    lines = ["# Research comparison " + key, "",
             "Generator revision: `" + generator + "`", "",
             "## Saved evaluations", ""]
    for item, source in zip(evaluations, sources):
        value = item["fields"]
        lines += ["### " + item["id"], "", "Source record SHA-256: `" + source["sha256"] + "`", "",
                  "Release: `" + value["release"]["id"] + "`; sample IDs SHA-256: `" + value["sample_ids_sha256"] + "`", "",
                  "Samples: " + str(value["sample_count"]), "",
                  "Confusion (true rows, predicted columns): `" + json.dumps(value["confusion"]) + "`", "",
                  "Balanced accuracy: " + format(value["balanced_accuracy"], ".8f"), ""]
    lines += ["## Operator conclusion", "", conclusion, ""]
    content = "\n".join(lines)
    output_sha = hashlib.sha256(content.encode()).hexdigest()
    fields = dict(evaluations=sources, conclusion=conclusion, generator_revision=generator,
                  outputs={"report.md": output_sha})
    folder = ROOT / "reports" / key
    folder.mkdir(parents=True)
    output = folder / "report.md"
    output.write_text(content)
    (folder / "output.json").write_text(json.dumps(dict(report_id=key,
                  output_sha256=output_sha, source_ids=ids, generator_revision=generator),
                  indent=2, sort_keys=True) + "\n")
    record = create("report", fields, links=ids, parent=parent, record_id=key)
    return dict(record=record, output=str(output), output_sha256=output_sha)


def catalog():
    records = []
    for path in sorted((ROOT / "records").glob("cv-*.json")):
        try:
            records.append(read(path.stem))
        except (OSError, ValueError, KeyError):
            continue
    ids = {item["id"] for item in records}
    backlinks = {key: [] for key in ids}
    for item in records:
        missing = []
        for link in item["links"]:
            if link in ids:
                continue
            if link.startswith("release:"):
                if not Path("data/releases", link[8:] + ".dvc").is_file():
                    missing.append(link)
            elif link.startswith("game-"):
                if not Path("data/sessions", link + ".dvc").is_file():
                    missing.append(link)
            elif link.startswith("lab-"):
                if not Path("data/experiments", link + ".dvc").is_file():
                    missing.append(link)
            elif link.startswith("arc-"):
                from tools.lab import catalog as old_catalog
                try:
                    old_catalog.lookup(link)
                except (OSError, ValueError, KeyError):
                    missing.append(link)
            else:
                missing.append(link)
        item["missing_links"] = missing
        for link in item["links"]:
            if link in backlinks:
                backlinks[link].append(item["id"])
    for item in records:
        item["backlinks"] = backlinks[item["id"]]
    return dict(records=records, existing_step5_report="report-change")


def reproduce(key):
    item = read(key)
    if item["kind"] == "report":
        missing = []
        for source in item["fields"]["evaluations"]:
            try:
                if file_hash(path_for(source["id"])) != source["sha256"]:
                    missing.append("Changed evaluation " + source["id"])
            except OSError:
                missing.append("Missing evaluation " + source["id"])
        output = ROOT / "reports" / key / "report.md"
        if not output.is_file() or file_hash(output) != item["fields"]["outputs"]["report.md"]:
            missing.append("Report output " + key)
        return dict(id=key, mode="regenerate_report", missing=missing, source_ids=item["links"],
                    generator_revision=item["fields"]["generator_revision"])
    if item["kind"] == "evaluation":
        fields = item["fields"]
        missing = [] if digest(fields["sample_ids"]) == fields["sample_ids_sha256"] else ["Sample IDs changed"]
        weights = fields.get("checkpoint")
        if weights and (not Path(weights["path"]).is_file() or file_hash(Path(weights["path"])) != weights["sha256"]):
            missing.append("Frozen checkpoint " + weights["path"])
        if weights and not Path("tools/evaluate.py").is_file():
            missing.append("Step 8 frozen-weight evaluator")
        return dict(id=key, mode="reevaluate_frozen_weights" if weights else "recompute_saved_confusion", missing=missing,
                    source_ids=item["links"], metrics=fields["balanced_accuracy"],
                    checkpoint=weights)
    if item["kind"] != "training":
        return dict(id=key, mode="record_only", missing=["No executable recipe for this record"])
    fields = item["fields"]
    missing = []
    try:
        subprocess.run(["git", "cat-file", "-e", fields.get("producer_revision", item["code_revision"]) + "^{commit}"], check=True,
                       capture_output=True, timeout=10)
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        missing.append("Git snapshot " + fields.get("producer_revision", item["code_revision"]))
    for lock in fields["dependency_locks"]:
        path = Path(lock["path"])
        if not path.is_file() or path.is_symlink() or file_hash(path) != lock["sha256"]:
            missing.append("Dependency lock " + lock["path"])
    release = fields["release"]
    try:
        fresh = release_ref(release["id"])
        if fresh != release:
            missing.append("Dataset release hashes " + release["id"])
    except (OSError, ValueError):
        missing.append("Dataset release " + release["id"])
    weights = fields["starting_weights"]
    if weights and (not Path(weights["path"]).is_file() or file_hash(Path(weights["path"])) != weights["sha256"]):
        missing.append("Starting weights " + weights["path"])
    if fields["command"][:3] == ["python", "-m", "tools.train"] and not Path("tools/train.py").is_file():
        missing.append("Step 8 trainer")
    return dict(id=key, mode="retrain" if fields["command"][:3] == ["python", "-m", "tools.train"] else "recompute_baseline",
                source_id=item["parent"], git_revision=fields.get("producer_revision", item["code_revision"]),
                dependency_locks=fields["dependency_locks"], release=release,
                launcher=fields["launcher"], guild_id=fields["guild_id"], config=fields["config"],
                outputs=fields["outputs"],
                starting_weights=weights, command=fields["command"], seed=fields["seed"],
                deterministic=fields["deterministic"], tolerances=fields["tolerances"], missing=missing)


def run(request):
    action = request.get("action")
    if action == "catalog":
        return catalog()
    if action == "detail":
        item = read(request.get("id"))
        return dict(record=item, reproduction=reproduce(item["id"]),
                    related=[r for r in catalog()["records"] if r["id"] == item["id"]])
    if action == "experiment":
        return experiment(request)
    if action == "report":
        return report(request.get("evaluations"), request.get("conclusion"))
    if action == "reproduce":
        return reproduce(request.get("id"))
    if action == "report-content":
        source = read(request.get("id"))
        if source["kind"] != "report":
            raise ValueError("Expected a report ID")
        path = ROOT / "reports" / source["id"] / "report.md"
        if not path.is_file() or file_hash(path) != source["fields"]["outputs"]["report.md"]:
            raise ValueError("Report output missing or changed")
        return dict(id=source["id"], markdown=path.read_text(), sha256=file_hash(path))
    if action == "rerun-report":
        source = read(request.get("id"))
        if source["kind"] != "report":
            raise ValueError("Only reports can be regenerated in Step 7")
        if reproduce(source["id"])["missing"]:
            raise ValueError("Report inputs are missing or changed")
        return report([x["id"] for x in source["fields"]["evaluations"]],
                      source["fields"]["conclusion"], parent=source["id"])
    if action == "rerun-evaluation":
        source = read(request.get("id"))
        if source["kind"] != "evaluation" or reproduce(source["id"])["missing"]:
            raise ValueError("Evaluation inputs are missing or changed")
        value = source["fields"]
        if value.get("checkpoint"):
            raise ValueError("Frozen-weight inference must run through the Step 8 evaluator")
        return register_evaluation(value["run_id"], value["confusion"], value["sample_ids"],
                                   label_names=value["labels"], board_score=value["board_accuracy"],
                                   selection_set=value["selection_set"], parent=source["id"],
                                   checkpoint=value.get("checkpoint", {}).get("path") if value.get("checkpoint") else None)
    raise ValueError("Unknown research record action")


if __name__ == "__main__":
    import sys
    try:
        print(json.dumps(run(json.load(sys.stdin)), allow_nan=False))
    except Exception as exc:
        print(json.dumps({"error": str(exc)[:350]}))
        sys.exit(1)

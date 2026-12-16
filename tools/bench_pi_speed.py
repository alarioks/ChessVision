import argparse
import csv
import math
import os
from pathlib import Path
import resource
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import warnings

import numpy as np
import onnxruntime as ort
import torch
from torchvision import models


CSV_FIELDS = [
    "engine", "model", "width", "height", "batch", "threads", "runs",
    "median_ms", "p95_ms", "max_ms", "ms_per_square", "params", "file_mb",
    "peak_mem_mb",
]


def parse_args():
    """Read the benchmark settings from the command line."""
    parser = argparse.ArgumentParser(description="Measure model inference speed.")
    parser.add_argument(
        "--models",
        nargs="+",
        choices=["convnext_tiny", "resnet18", "mobilenet_v3_small", "mobilenet_v3_large"],
        default=["convnext_tiny", "resnet18", "mobilenet_v3_small", "mobilenet_v3_large"],
    )
    parser.add_argument(
        "--sizes", nargs="+", default=["96x96", "96x128"],
        help="Image sizes as width x height, for example 96x96 96x128.",
    )
    parser.add_argument("--batches", nargs="+", type=int, default=[1, 4, 64])
    parser.add_argument("--threads", nargs="+", type=int, default=[1, 2, 4])
    parser.add_argument(
        "--engines", nargs="+", choices=["torch", "onnx"], default=["torch", "onnx"],
    )
    parser.add_argument("--seconds", type=float, default=30, help="Seconds per setting.")
    parser.add_argument("--out", default="results/pi_speed.csv", help="Output CSV path.")
    parser.add_argument("--soak", type=float, default=0, help="Heat-test duration in seconds; 0 disables it.")
    parser.add_argument(
        "--check-only", action="store_true",
        help="Compare PyTorch and ONNX outputs for the selected models, sizes and batches.",
    )
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    return parser.parse_args()


def build_model(name):
    """Return an untrained, 13-class model in evaluation mode."""
    model_constructor = getattr(models, name)
    model = model_constructor(weights=None, num_classes=13)
    return model.eval()


def time_torch(model, x, seconds):
    """Return CPU inference times in milliseconds, excluding ten warm-up runs.

    Set torch.set_num_threads(...) before calling this function.
    """
    if seconds <= 0:
        raise ValueError("seconds must be greater than zero")

    run_times_ms = []
    with torch.inference_mode():
        for _ in range(10):
            model(x)

        deadline = time.perf_counter() + seconds
        while time.perf_counter() < deadline:
            start = time.perf_counter()
            model(x)
            elapsed_ms = (time.perf_counter() - start) * 1000
            run_times_ms.append(elapsed_ms)

    return run_times_ms


def export_onnx(model, x, path):
    """Save the model with a variable batch size and fixed image dimensions."""
    model.eval()
    with torch.inference_mode():
        torch.onnx.export(
            model,
            (x,),
            path,
            input_names=["images"],
            output_names=["scores"],
            # The legacy exporter supports dynamic_axes without onnxscript.
            dynamo=False,
            dynamic_axes={"images": {0: "batch"}, "scores": {0: "batch"}},
            opset_version=17,
            external_data=False,
        )


def time_onnx(path, x, threads, seconds):
    """Return CPU inference times in ms, excluding setup and ten warm-up runs.

    x is a PyTorch tensor. Its conversion to NumPy is outside the timed calls.
    """
    if seconds <= 0:
        raise ValueError("seconds must be greater than zero")
    if threads <= 0:
        raise ValueError("threads must be greater than zero")

    options = ort.SessionOptions()
    options.intra_op_num_threads = threads
    session = ort.InferenceSession(
        str(path), sess_options=options, providers=["CPUExecutionProvider"]
    )
    input_name = session.get_inputs()[0].name
    inputs = {input_name: x.detach().cpu().numpy()}

    for _ in range(10):
        session.run(None, inputs)

    run_times_ms = []
    deadline = time.perf_counter() + seconds
    while time.perf_counter() < deadline:
        start = time.perf_counter()
        session.run(None, inputs)
        elapsed_ms = (time.perf_counter() - start) * 1000
        run_times_ms.append(elapsed_ms)

    return run_times_ms


def summarize_times(run_times_ms, batch):
    """Summarize batch inference durations, supplied in milliseconds."""
    if len(run_times_ms) == 0:
        raise ValueError("At least one inference duration is required")
    if batch <= 0:
        raise ValueError("batch must be greater than zero")

    median_ms = float(np.median(run_times_ms))
    return {
        "median_ms": median_ms,
        "p95_ms": float(np.percentile(run_times_ms, 95)),
        "max_ms": float(max(run_times_ms)),
        "runs": len(run_times_ms),
        "ms_per_square": median_ms / batch,
    }


def measure_model_resources(model):
    """Count parameters and measure the PyTorch weight file in decimal MB.

    Call outside inference timing. The temporary weight file is removed afterward.
    """
    params = sum(parameter.numel() for parameter in model.parameters())
    with TemporaryDirectory(prefix="chessvision-weights-") as folder:
        path = Path(folder) / "weights.pt"
        torch.save(model.state_dict(), path)
        file_mb = path.stat().st_size / 1_000_000
    return {"params": params, "file_mb": file_mb}


def peak_process_memory_mb():
    """Return lifetime peak process RAM in decimal MB, including libraries.

    Linux reports ru_maxrss in KiB; macOS reports bytes. Read after inference.
    A separate process per model is needed to avoid carrying over earlier peaks.
    """
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak_bytes = peak if sys.platform == "darwin" else peak * 1024
    return peak_bytes / 1_000_000


def check_outputs(model, session, x, atol=1e-3, rtol=1e-5):
    """Compare both engines on the same input; return agreement and max error."""
    with torch.inference_mode():
        expected = model(x).detach().cpu().numpy()
    input_name = session.get_inputs()[0].name
    actual = session.run(None, {input_name: x.detach().cpu().numpy()})[0]

    if actual.shape != expected.shape:
        warnings.warn(
            f"Output shape mismatch: PyTorch {expected.shape}, ONNX {actual.shape}",
            stacklevel=2,
        )
        return False, float("inf")

    max_error = float(np.max(np.abs(expected - actual)))
    matches = bool(np.allclose(expected, actual, atol=atol, rtol=rtol, equal_nan=False))
    if not matches:
        warnings.warn(f"Outputs differ: maximum absolute error {max_error:.6g}", stacklevel=2)
    return matches, max_error


def run_output_checks(args):
    """Check each model/size/batch combination without retaining exported files."""
    if any(batch <= 0 for batch in args.batches) or args.threads[0] <= 0:
        raise ValueError("Batch sizes and thread count must be positive")
    sizes = []
    for size in args.sizes:
        width, height = map(int, size.split("x"))
        if width <= 0 or height <= 0:
            raise ValueError("Image dimensions must be positive")
        sizes.append((width, height))

    # Correctness checks use the first selected thread count, outside timing.
    threads = args.threads[0]
    torch.set_num_threads(threads)
    passed = 0
    total = 0
    for name in args.models:
        torch.manual_seed(0)
        model = build_model(name)
        with TemporaryDirectory(prefix="chessvision-onnx-check-") as folder:
            path = Path(folder) / "model.onnx"
            for width, height in sizes:
                example = torch.rand(1, 3, height, width)
                export_onnx(model, example, path)
                options = ort.SessionOptions()
                options.intra_op_num_threads = threads
                session = ort.InferenceSession(
                    str(path), sess_options=options, providers=["CPUExecutionProvider"]
                )
                for batch in args.batches:
                    x = torch.rand(batch, 3, height, width)
                    matches, max_error = check_outputs(model, session, x)
                    total += 1
                    passed += int(matches)
                    status = "PASS" if matches else "FAIL"
                    print(
                        f"{status} {name} {width}x{height} batch={batch} "
                        f"max_abs_error={max_error:.6g}", flush=True,
                    )
                del session
        del model
    print(f"{passed}/{total} output comparisons passed.", flush=True)
    return passed == total


def append_csv_row(path, row):
    """Append one setting, writing a header only for a new or empty file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    has_header = path.exists() and path.stat().st_size > 0
    if has_header:
        with path.open(newline="") as file:
            if next(csv.reader(file)) != CSV_FIELDS:
                raise ValueError(f"CSV header does not match benchmark columns: {path}")
    with path.open("a", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_FIELDS)
        if not has_header:
            writer.writeheader()
        writer.writerow(row)


def benchmark_model(args):
    """Benchmark one model in its worker process and append setting results.

    Peak memory is cumulative within this process, including export/setup.
    file_mb always refers to the PyTorch weight file, for both engines.
    """
    if len(args.models) != 1:
        raise ValueError("A worker must receive exactly one model")
    name = args.models[0]
    print(f"Starting {name} in process {os.getpid()}", flush=True)
    torch.manual_seed(0)
    torch.set_num_threads(args.threads[0])
    model = build_model(name)
    model_resources = measure_model_resources(model)

    with TemporaryDirectory(prefix="chessvision-benchmark-") as folder:
        path = Path(folder) / "model.onnx"
        for size in args.sizes:
            width, height = map(int, size.split("x"))
            if "onnx" in args.engines:
                export_onnx(model, torch.rand(1, 3, height, width), path)
                options = ort.SessionOptions()
                options.intra_op_num_threads = args.threads[0]
                session = ort.InferenceSession(
                    str(path), sess_options=options, providers=["CPUExecutionProvider"]
                )
                for batch in args.batches:
                    x = torch.rand(batch, 3, height, width)
                    matches, _ = check_outputs(model, session, x)
                    if not matches:
                        raise ValueError(f"Output check failed for {name}, {size}, batch {batch}")
                del session

            for batch in args.batches:
                x = torch.rand(batch, 3, height, width)
                for threads in args.threads:
                    torch.set_num_threads(threads)
                    for engine in args.engines:
                        if engine == "torch":
                            times = time_torch(model, x, args.seconds)
                        else:
                            times = time_onnx(path, x, threads, args.seconds)
                        row = {
                            "engine": engine, "model": name,
                            "width": width, "height": height,
                            "batch": batch, "threads": threads,
                            **summarize_times(times, batch),
                            **model_resources,
                            "peak_mem_mb": peak_process_memory_mb(),
                        }
                        append_csv_row(args.out, row)
                        print(
                            f"{name} {size} batch={batch} threads={threads} {engine} "
                            f"median={row['median_ms']:.2f} ms p95={row['p95_ms']:.2f} ms",
                            flush=True,
                        )


def run_benchmarks(args):
    """Launch model workers sequentially so each has a fresh memory counter."""
    if not math.isfinite(args.seconds) or args.seconds <= 0:
        raise ValueError("seconds must be finite and greater than zero")
    if any(value <= 0 for value in args.batches + args.threads):
        raise ValueError("Batch sizes and thread counts must be positive")
    for size in args.sizes:
        width, height = map(int, size.split("x"))
        if width <= 0 or height <= 0:
            raise ValueError("Image dimensions must be positive")
    if args.soak != 0:
        raise ValueError("Heat-test mode is not implemented yet (Step 3.6)")

    if args.worker:
        benchmark_model(args)
        return
    for name in args.models:
        command = [
            sys.executable, "-m", "tools.bench_pi_speed", "--worker",
            "--models", name,
            "--sizes", *args.sizes,
            "--batches", *map(str, args.batches),
            "--threads", *map(str, args.threads),
            "--engines", *args.engines,
            "--seconds", str(args.seconds),
            "--out", str(args.out),
        ]
        subprocess.run(command, check=True)


if __name__ == "__main__":
    args = parse_args()
    if args.check_only:
        raise SystemExit(0 if run_output_checks(args) else 1)
    else:
        run_benchmarks(args)

# Raspberry Pi 5 inference benchmark

## Decision summary

The CSV contains all 144 expected settings: four untrained models, two input sizes, three batch sizes, three thread counts, and two inference engines. For each model, input size, and engine, the thread count below is the one with the lowest measured p95 latency at batch 4. All 16 such configurations meet the plan's **300 ms p95 budget for processing 2–4 changed squares**. Therefore, none is classified as "fits only with ONNX Runtime" or "too slow" for that workload.

Keep all four models for Step 8 training and accuracy evaluation. Step 3 measures speed only, so it cannot identify the most accurate model. Use PyTorch for training and exporting; use ONNX Runtime with four threads as the initial Pi inference setup. It has the lowest batch-4 p95 for every model and crop size in this benchmark. Recheck the chosen model and engine after Step 8, since these measurements used untrained models.

For a full 64-square check, the batch-64 **p95** with ONNX Runtime is about 106 ms for MobileNetV3 Small at 96×96 crops or 141 ms at 96×128. MobileNetV3 Large takes about 261 ms or 342 ms; ResNet18 about 805 ms or 958 ms; and ConvNeXt Tiny about 2.08 s or 2.68 s. If MobileNetV3 Small is accurate enough, Step 9 can start by running a full check after every move; its model-inference cost is about 141 ms even at the larger crop size. For a slower selected model, schedule full checks less often and use its measured batch-64 cost when designing recovery. These are inference times only, so Step 9 must include the rest of the pipeline in its timing.

The 96×128 crops are affordable for the changed-square workload for all four models in this benchmark. They increase full-board latency, particularly for ConvNeXt Tiny. Keep both crop sizes in Step 8 and compare recognition accuracy before choosing the deployment size. Keep the 300 ms p95 changed-square budget; no candidate requires changing it based on these timings.

## Best thread count by move workload

Each timing cell is **median / p95 milliseconds per batch**, rounded to one decimal. Thread count was selected using the lowest batch-4 p95, then held fixed for batch 1, 4, and 64 in that row.

| Model | Crop | Engine | Threads | Batch 1 | Batch 4 | Batch 64 | 2–4-square budget |
|---|---:|---|---:|---:|---:|---:|---|
| ConvNeXt Tiny | 96×96 | PyTorch | 4 | 84.7 / 85.7 | 144.9 / 146.3 | 1,647.6 / 1,683.0 | Fits |
| ConvNeXt Tiny | 96×96 | ONNX Runtime | 4 | 34.9 / 35.2 | 118.6 / 119.3 | 2,016.5 / 2,079.1 | Fits |
| ConvNeXt Tiny | 96×128 | PyTorch | 4 | 93.5 / 94.6 | 173.7 / 175.1 | 2,238.1 / 2,271.6 | Fits |
| ConvNeXt Tiny | 96×128 | ONNX Runtime | 4 | 43.3 / 43.6 | 155.9 / 157.1 | 2,669.8 / 2,678.4 | Fits |
| MobileNetV3 Large | 96×96 | PyTorch | 1 | 17.6 / 17.9 | 38.9 / 39.4 | 495.0 / 503.3 | Fits |
| MobileNetV3 Large | 96×96 | ONNX Runtime | 4 | 5.2 / 5.3 | 13.4 / 13.7 | 259.8 / 260.6 | Fits |
| MobileNetV3 Large | 96×128 | PyTorch | 1 | 19.2 / 19.4 | 45.9 / 46.7 | 659.5 / 669.8 | Fits |
| MobileNetV3 Large | 96×128 | ONNX Runtime | 4 | 5.8 / 5.9 | 17.0 / 17.2 | 341.0 / 342.2 | Fits |
| MobileNetV3 Small | 96×96 | PyTorch | 1 | 9.9 / 10.2 | 15.3 / 15.5 | 166.7 / 168.8 | Fits |
| MobileNetV3 Small | 96×96 | ONNX Runtime | 4 | 2.4 / 2.5 | 5.8 / 5.9 | 105.6 / 106.3 | Fits |
| MobileNetV3 Small | 96×128 | PyTorch | 1 | 10.0 / 10.2 | 17.5 / 17.7 | 209.7 / 217.2 | Fits |
| MobileNetV3 Small | 96×128 | ONNX Runtime | 4 | 2.6 / 2.7 | 7.1 / 7.3 | 140.1 / 141.3 | Fits |
| ResNet18 | 96×96 | PyTorch | 4 | 37.6 / 37.9 | 59.7 / 60.2 | 648.5 / 651.8 | Fits |
| ResNet18 | 96×96 | ONNX Runtime | 4 | 14.8 / 15.0 | 52.8 / 53.1 | 801.5 / 804.9 | Fits |
| ResNet18 | 96×128 | PyTorch | 4 | 42.0 / 42.3 | 72.9 / 73.8 | 880.3 / 884.1 | Fits |
| ResNet18 | 96×128 | ONNX Runtime | 4 | 16.5 / 16.7 | 62.0 / 62.4 | 956.7 / 958.3 | Fits |

## Interpretation and limits

- The 300 ms classification is based on batch 4 p95 as a conservative proxy for 2–4 changed squares. Batch 2 was not benchmarked.
- The full-board values are model inference only. They exclude image capture, warping, square cropping, move interpretation, and PGN output.
- These are untrained models. The measurements establish speed and resource use, not chess recognition accuracy.
- Each setting ran for a fixed duration, so run counts differ between fast and slow configurations. The p95 values are therefore based on different sample counts and should be treated as estimates.
- The best thread count may differ by model, engine, crop size, and workload. The selected thread count in the table optimizes batch-4 p95 only. Batch-64 values show the cost using that same thread count.
- The Pi heat test is documented separately in [heat_test.md](heat_test.md). It used ConvNeXt Tiny, ONNX Runtime, batch 64, four threads and 96×128 crops.

## Plots

Each plot uses the same vertical scale for the corresponding crop size and latency statistic across thread counts.

![Benchmark at one CPU thread](pi_speed_latency_threads_1.png)

![Benchmark at two CPU threads](pi_speed_latency_threads_2.png)

![Benchmark at four CPU threads](pi_speed_latency_threads_4.png)

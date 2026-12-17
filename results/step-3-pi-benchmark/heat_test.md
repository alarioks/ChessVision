# Raspberry Pi 5 heat test

This run checks whether sustained inference slows as the Raspberry Pi warms up. It was motivated by the embedded inference results and hardware constraints discussed in [LiveChess2FEN](../../literature/livechess2fen-2020.md).

## Configuration

| Setting | Value |
|---|---|
| Model | ConvNeXt Tiny, untrained benchmark model |
| Input | 96 × 128 pixels |
| Batch | 64 images |
| Threads | 4 |
| Engine | ONNX Runtime, CPU execution provider |
| Duration | About 302 seconds |
| Sampling interval | 10 seconds, with a final partial interval |
| Samples | 29 |

Each interval records inference time for one batch, CPU temperature from the Pi thermal zone, and the `vcgencmd get_throttled` status. The latency measurement covers `session.run` on an already-created ONNX Runtime session.

## Results

- Median batch latency was **2,632.3 ms** in the first interval and **2,681.3 ms** in the final interval, a rise of about **1.9%**.
- The interval median peaked at **2,702.8 ms**.
- CPU temperature rose from **66.65 °C** to a maximum of **76.55 °C**.
- Every recorded throttle status was `0x0`, with no active throttling reported.
- Each full 10-second interval contained only **four inference calls** at this batch size. The interval p95 values therefore have limited precision.

The plot's latency axis is automatically zoomed around the observed values, which makes the small latency variation look larger. The run shows no obvious thermal throttling for this one configuration. It does not establish behaviour for other models, input sizes, engines, or the complete camera-to-PGN workload.

## Artifacts

![Median inference latency and CPU temperature during the heat test](heat_test.png)

- Raw interval data: [heat_test.csv](heat_test.csv)
- Plot: [heat_test.png](heat_test.png)

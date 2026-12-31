# GPU Utilization Troubleshooting

> **Sample Documentation Notice:** This is an original sample runbook included with GPU Copilot for local RAG testing. It is **not** official E2E Networks documentation.

## Diagnosing Low GPU Utilization (< 50%)
Low GPU compute utilization paired with high CPU usage or idle waits between steps typically indicates that the GPU is starved waiting for input batches or host synchronization.

## Checklist
1. **Check DataLoader workers:** Setting `num_workers=0` executes loading on the main Python thread. Benchmark values such as `4` to `8` workers per GPU.
2. **Pin memory & non-blocking copies:** Enable `pin_memory=True` and transfer tensors using `.to(device, non_blocking=True)`.
3. **Avoid frequent CPU-GPU syncs:** Excessive `.item()`, `print(loss)`, or `torch.cuda.synchronize()` calls inside the inner loop stall CUDA streams.
4. **Inspect storage throughput:** Reading many tiny files over network storage causes I/O latency spikes; consider shard formats (WebDataset, Parquet, TFRecord).
5. **Increase batch size** if VRAM headroom permits so kernels saturate GPU SMs.

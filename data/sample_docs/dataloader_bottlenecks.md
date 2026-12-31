# Data-Loading Pipeline Bottlenecks

> **Sample Documentation Notice:** This is an original sample runbook included with GPU Copilot for local RAG testing. It is **not** official E2E Networks documentation.

## Symptoms
- Sawtooth GPU utilization (alternating 0% and 90%).
- High host RAM pressure or CPU saturation on preprocessing threads.
- Step time dominated by `data_time` rather than `forward`/`backward` compute time.

## Actionable Fixes
- Profile `data_time` vs `compute_time` separately over the first 50 steps.
- Use `persistent_workers=True` and tune `prefetch_factor` (default 2; test 4 if host RAM allows).
- Offload heavy image/audio augmentation to GPU libraries or pre-compute static transforms.
- Verify shared memory (`/dev/shm`) inside Docker/Kubernetes containers is large enough (`--shm-size=8g` or memory-backed emptyDir) to prevent DataLoader worker crashes.

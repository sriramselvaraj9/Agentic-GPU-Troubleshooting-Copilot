# End-to-End Demo Script

Run after starting Docker Compose, migrating, and running `python -m app.scripts.seed`.

Log in at `http://localhost:3010` as `engineer@gpucopilot.dev` / `DemoPass123!`.

## Demo 1: CUDA Out-of-Memory (OOM) + Approval-Gated Recovery
1. Open **Incidents** → **Demo: CUDA OOM on llama-7b-sft**.
2. Click **Run Agent Investigation**.
3. Observe:
   - Classification routes to `failure_investigation` → detects `cuda_oom` with quoted log evidence.
   - RAG Knowledge Agent cites `cuda_oom_troubleshooting.md` (marked `sample doc`).
   - Status pauses at **`awaiting_approval`** with `simulate_reduce_batch_size` and `simulate_enable_gradient_checkpointing`.
4. Click **Approve & Execute** → Execution Agent runs allowlisted simulated actions and logs results to **Sandbox Execution Audit History**.

## Demo 2: Low GPU Utilization (DataLoader Bottleneck)
1. Open **AI Copilot** → click **Sample: Low Util** → **Run Copilot**.
2. Observe `performance_optimization` agent flagging `data_loading_or_cpu_starvation`, recommending increased `num_workers` + `pin_memory=True`, and citing `dataloader_bottlenecks.md`.

## Demo 3: Missing Python Dependency (`flash_attn`)
1. Open **Incidents** → **Demo: Missing flash_attn dependency** → **Run Agent Investigation**.
2. Observe root cause extracts package `flash_attn` and creates a `disruptive` approval gate for `simulate_install_dependency({"package_name": "flash_attn"})`.
3. Click **Reject** (or **Approve & Execute**) to verify both audit paths.

## Demo 4: Deterministic GPU Sizing
1. Open **GPU Sizing** (`/recommend`), enter `7B` params, `bf16`, `adamw`, `batch_size=2`, `seq=2048`, `checkpointing=true`.
2. Inspect the itemized VRAM Recharts chart, documented assumptions, and ranked simulated GPU compatibility table.

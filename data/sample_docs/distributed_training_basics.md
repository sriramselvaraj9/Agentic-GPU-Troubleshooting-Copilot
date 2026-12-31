# Distributed Training Basics

> **Sample Documentation Notice:** This is an original sample runbook included with GPU Copilot for local RAG testing. It is **not** official E2E Networks documentation.

## Common Multi-GPU Failure Modes
- **NCCL timeout / watchdog:** Usually triggered by unequal batch sizes across ranks, slow rank I/O, or firewall/network interface mismatches (`NCCL_SOCKET_IFNAME`).
- **Address already in use:** Previous crashed distributed job still holds `MASTER_PORT`.
- **Rank mismatch / hang:** Conditional control flow causing one rank to skip a collective (`all_reduce`, `barrier`).

## Core Strategies
- **DDP (DistributedDataParallel):** Replicates model on each GPU; best when single model fits on one GPU.
- **FSDP / ZeRO-3:** Shards parameters, gradients, and optimizer states across GPUs for large models exceeding single-GPU VRAM.
- Enable `TORCH_DISTRIBUTED_DEBUG=DETAIL` and `NCCL_DEBUG=INFO` when troubleshooting collective hangs.

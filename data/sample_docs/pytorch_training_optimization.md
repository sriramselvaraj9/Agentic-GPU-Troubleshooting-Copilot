# PyTorch Training Optimization Guide

> **Sample Documentation Notice:** This is an original sample runbook included with GPU Copilot for local RAG testing. It is **not** official E2E Networks documentation.

## Precision & Compute Efficiency
- Prefer `bfloat16` (`torch.amp.autocast("cuda", dtype=torch.bfloat16)`) on NVIDIA A10G, L4, A100, and H100 GPUs for stability without loss scaling.
- Use `torch.backends.cuda.matmul.allow_tf32 = True` for matmuls when slight precision relaxation is acceptable.
- Use `torch.compile(model)` selectively after verifying dynamic shapes do not cause excessive recompilation.

## Memory-Efficient Training
- **Gradient Accumulation:** Keep effective batch size constant while fitting smaller micro-batches into VRAM.
- **Gradient Checkpointing:** Recompute activations during the backward pass to dramatically lower peak VRAM.
- **LoRA / PEFT:** Freezing base weights shrinks gradient and AdamW optimizer state memory proportionally to the trainable fraction.
- **Optimizer choice:** Standard AdamW keeps `m` and `v` FP32 states (`8 B/param`, plus `4 B/param` FP32 master weights in mixed precision).

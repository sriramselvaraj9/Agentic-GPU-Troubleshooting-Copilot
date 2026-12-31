# CUDA Out-of-Memory (OOM) Troubleshooting

> **Sample Documentation Notice:** This is an original sample runbook included with GPU Copilot for local RAG testing. It is **not** official E2E Networks documentation.

## Common Symptoms
- `torch.OutOfMemoryError: CUDA out of memory. Tried to allocate ... MiB.`
- `RuntimeError: CUDA error: out of memory`
- Reserved memory much higher than allocated memory due to fragmentation.

## Recommended Mitigations
1. **Reduce micro-batch size** and compensate using `gradient_accumulation_steps` to preserve the effective batch size.
2. **Switch to mixed precision** (`bf16` on Ampere/Hopper GPUs or `fp16` with `GradScaler` on older architectures like T4) to cut weight and activation memory.
3. **Enable gradient checkpointing** (`model.gradient_checkpointing_enable()`) to trade ~20-30% extra compute for substantially lower activation VRAM.
4. **Mitigate allocator fragmentation** by setting `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`.
5. **Clear stale tensors** or unintended computation graph retention (avoid storing loss tensors directly in Python lists; use `.item()`).
6. **Upgrade GPU tier or apply parameter-efficient fine-tuning (LoRA/QLoRA)** when model weights + optimizer states alone exceed device VRAM.

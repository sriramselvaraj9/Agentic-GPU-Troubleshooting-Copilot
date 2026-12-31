# GPU Resource Selection Basics

> **Sample Documentation Notice:** This is an original sample runbook included with GPU Copilot for local RAG testing. It is **not** official E2E Networks documentation.

## Sizing Rules of Thumb
Always verify VRAM deterministically from parameter count, precision, optimizer states, activations, CUDA overhead, and a safety margin (commonly 15-25%).

- **16 GB class (e.g., T4):** Small CNNs, BERT-base/large fine-tuning, small model inference.
- **24 GB class (e.g., L4, A10G):** 1B-3B fine-tuning with checkpointing, 7B LoRA/QLoRA, vision transformers.
- **40 GB class (e.g., A100-40GB):** Medium transformer training, 7B LoRA comfortably, larger batch inference.
- **80 GB class (e.g., A100-80GB, H100-80GB):** Full 7B-13B mixed-precision fine-tuning with AdamW and gradient checkpointing; larger models require multi-GPU sharding (FSDP/ZeRO).

Note: Hardware prices and availability vary by cloud region and must always be pulled from live provider APIs when running in production.

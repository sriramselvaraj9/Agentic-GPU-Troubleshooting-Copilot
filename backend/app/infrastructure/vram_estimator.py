"""Deterministic GPU VRAM estimator for ML training and inference workloads.

All values are computed deterministically in Python (never hallucinated by an LLM).
Assumptions are returned alongside every breakdown so engineers can inspect the math.
"""

import math
from dataclasses import dataclass

BYTES_PER_GIB = 1024**3

PRECISION_BYTES: dict[str, int] = {
    "fp32": 4,
    "fp16": 2,
    "bf16": 2,
    "int8": 1,
}

# Optimizer state bytes per trainable parameter (excluding weights & gradients).
# For mixed-precision (fp16/bf16), Adam/AdamW additionally keeps FP32 master weights (4 B).
OPTIMIZER_STATE_BYTES: dict[str, float] = {
    "adamw": 8.0,        # m (4 B) + v (4 B)
    "adam": 8.0,         # m (4 B) + v (4 B)
    "sgd_momentum": 4.0, # velocity buffer (4 B)
    "adafactor": 4.0,    # factored second moment approximation
    "sgd": 0.0,
    "none": 0.0,
}


@dataclass(frozen=True, slots=True)
class VRAMEstimateInput:
    """Typed input parameters for deterministic VRAM sizing."""

    model_size_params_b: float
    precision: str = "bf16"
    optimizer: str = "adamw"
    training_mode: str = "training"  # "training" | "inference"
    batch_size: int = 8
    sequence_length: int | None = 2048
    gradient_checkpointing: bool = False
    trainable_fraction: float = 1.0
    hidden_size: int | None = None
    num_layers: int | None = None
    cuda_overhead_gb: float = 1.5
    safety_margin_pct: float = 20.0


@dataclass(frozen=True, slots=True)
class VRAMEstimateBreakdown:
    """Deterministic memory breakdown in GiB with explicit assumptions."""

    weights_gb: float
    gradients_gb: float
    optimizer_gb: float
    activations_gb: float
    cuda_overhead_gb: float
    subtotal_gb: float
    safety_margin_gb: float
    total_required_gb: float
    precision: str
    optimizer: str
    training_mode: str
    safety_margin_pct: float
    assumptions: list[str]


@dataclass(frozen=True, slots=True)
class GPUFitAssessment:
    """Compatibility assessment comparing estimated VRAM against a GPU device."""

    gpu_id: str
    gpu_model: str
    vram_total_gb: float
    required_gb: float
    headroom_gb: float
    estimated_vram_util_pct: float
    fits: bool
    fit_tier: str  # "optimal" | "tight" | "insufficient"


def _infer_transformer_dims(params_b: float) -> tuple[int, int]:
    """Deterministically approximate (hidden_size, num_layers) from parameter count."""
    if params_b <= 0.35:
        return 768, 12
    if params_b <= 1.5:
        return 2048, 24
    if params_b <= 4.0:
        return 2560, 32
    if params_b <= 9.0:
        return 4096, 32
    if params_b <= 16.0:
        return 5120, 40
    if params_b <= 40.0:
        return 6656, 60
    return 8192, 80


def estimate_vram(params: VRAMEstimateInput) -> VRAMEstimateBreakdown:
    """Calculate deterministic VRAM consumption (GiB) and return itemized breakdown."""
    precision = params.precision.lower()
    if precision not in PRECISION_BYTES:
        raise ValueError(f"Unsupported precision '{params.precision}'.")
    optimizer = params.optimizer.lower()
    if optimizer not in OPTIMIZER_STATE_BYTES:
        raise ValueError(f"Unsupported optimizer '{params.optimizer}'.")
    if params.model_size_params_b <= 0:
        raise ValueError("model_size_params_b must be > 0.")
    if params.batch_size < 1:
        raise ValueError("batch_size must be >= 1.")
    if not (0.0 < params.trainable_fraction <= 1.0):
        raise ValueError("trainable_fraction must be in (0, 1].")

    num_params = params.model_size_params_b * 1e9
    weight_bytes = PRECISION_BYTES[precision]
    is_training = params.training_mode.lower() == "training"
    is_mixed_precision = precision in {"fp16", "bf16"}

    assumptions: list[str] = [
        f"Model parameter count: {params.model_size_params_b:.3f}B ({num_params:,.0f} params).",
        f"Weight storage: {weight_bytes} B/param ({precision}).",
    ]

    # 1. Model weights
    weights_bytes = num_params * weight_bytes

    # 2. Gradients (training only, scaled by trainable fraction for LoRA/PEFT)
    if is_training:
        grad_bytes_per_param = max(2, weight_bytes) if precision != "int8" else 2
        gradients_bytes = num_params * params.trainable_fraction * grad_bytes_per_param
        assumptions.append(
            f"Gradients: {grad_bytes_per_param} B/param x "
            f"{params.trainable_fraction:.2%} trainable."
        )
    else:
        gradients_bytes = 0.0
        assumptions.append("Inference mode: gradients and optimizer states set to 0 GiB.")

    # 3. Optimizer states (+ FP32 master weights for mixed-precision stateful optimizers)
    if is_training and optimizer != "none":
        state_bytes = OPTIMIZER_STATE_BYTES[optimizer]
        master_weight_bytes = 4.0 if (is_mixed_precision and state_bytes > 0) else 0.0
        total_opt_bytes_per_param = state_bytes + master_weight_bytes
        optimizer_bytes = num_params * params.trainable_fraction * total_opt_bytes_per_param
        master_note = " + 4 B FP32 master weights" if master_weight_bytes else ""
        assumptions.append(
            f"Optimizer ({optimizer}): {state_bytes:.0f} B/param states{master_note}."
        )
    else:
        optimizer_bytes = 0.0

    # 4. Activations
    act_bytes = 2.0 if precision in {"fp16", "bf16", "int8"} else 4.0
    seq_len = params.sequence_length if params.sequence_length and params.sequence_length > 0 else 0
    if seq_len > 0:
        if params.hidden_size and params.num_layers:
            hidden_size, num_layers = params.hidden_size, params.num_layers
            dim_source = "explicit config"
        else:
            hidden_size, num_layers = _infer_transformer_dims(params.model_size_params_b)
            dim_source = "heuristic lookup from parameter count"
        tokens = params.batch_size * seq_len
        # Standard transformer heuristic assuming fused/flash attention (~34 * h * act_bytes)
        raw_act_bytes = tokens * num_layers * 34.0 * hidden_size * act_bytes
        if not is_training:
            # Inference retains only transient layer activations + small KV cache approximation
            raw_act_bytes *= 0.12
        elif params.gradient_checkpointing:
            raw_act_bytes *= 0.25
            assumptions.append(
                "Gradient checkpointing enabled: activation memory scaled by 0.25x."
            )
        assumptions.append(
            f"Activations ({dim_source}: h={hidden_size}, L={num_layers}, "
            f"seq={seq_len}, micro-batch={params.batch_size}, fused attention heuristic)."
        )
    else:
        # Non-sequence model fallback (vision/tabular)
        scale = math.sqrt(params.model_size_params_b)
        raw_act_bytes = params.batch_size * max(0.05, scale * 0.12) * BYTES_PER_GIB
        if params.gradient_checkpointing and is_training:
            raw_act_bytes *= 0.35
        assumptions.append(
            "No sequence_length provided: used non-sequence batch activation heuristic."
        )

    weights_gb = weights_bytes / BYTES_PER_GIB
    gradients_gb = gradients_bytes / BYTES_PER_GIB
    optimizer_gb = optimizer_bytes / BYTES_PER_GIB
    activations_gb = raw_act_bytes / BYTES_PER_GIB
    cuda_overhead_gb = params.cuda_overhead_gb

    subtotal_gb = weights_gb + gradients_gb + optimizer_gb + activations_gb + cuda_overhead_gb
    safety_margin_gb = subtotal_gb * (params.safety_margin_pct / 100.0)
    total_required_gb = subtotal_gb + safety_margin_gb

    assumptions.append(
        f"CUDA context & allocator fragmentation overhead: {cuda_overhead_gb:.2f} GiB."
    )
    assumptions.append(f"Safety margin: {params.safety_margin_pct:.1f}% above subtotal.")

    return VRAMEstimateBreakdown(
        weights_gb=round(weights_gb, 3),
        gradients_gb=round(gradients_gb, 3),
        optimizer_gb=round(optimizer_gb, 3),
        activations_gb=round(activations_gb, 3),
        cuda_overhead_gb=round(cuda_overhead_gb, 3),
        subtotal_gb=round(subtotal_gb, 3),
        safety_margin_gb=round(safety_margin_gb, 3),
        total_required_gb=round(total_required_gb, 3),
        precision=precision,
        optimizer=optimizer,
        training_mode=params.training_mode.lower(),
        safety_margin_pct=params.safety_margin_pct,
        assumptions=assumptions,
    )


def assess_gpu_fit(
    *,
    gpu_id: str,
    gpu_model: str,
    vram_total_mb: int,
    required_gb: float,
) -> GPUFitAssessment:
    """Compare required VRAM (GiB) against a single GPU's capacity."""
    total_gb = round(vram_total_mb / 1024.0, 2)
    headroom_gb = round(total_gb - required_gb, 2)
    util_pct = round((required_gb / total_gb) * 100.0, 1) if total_gb > 0 else 999.9
    fits = headroom_gb >= 0
    if not fits:
        tier = "insufficient"
    elif util_pct <= 82.0:
        tier = "optimal"
    else:
        tier = "tight"
    return GPUFitAssessment(
        gpu_id=gpu_id,
        gpu_model=gpu_model,
        vram_total_gb=total_gb,
        required_gb=round(required_gb, 2),
        headroom_gb=headroom_gb,
        estimated_vram_util_pct=util_pct,
        fits=fits,
        fit_tier=tier,
    )

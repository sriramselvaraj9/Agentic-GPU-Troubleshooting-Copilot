"""Unit tests for the deterministic VRAM estimator."""

import pytest

from app.infrastructure.vram_estimator import (
    VRAMEstimateInput,
    assess_gpu_fit,
    estimate_vram,
)


def test_vram_estimate_is_deterministic_and_itemized() -> None:
    params = VRAMEstimateInput(
        model_size_params_b=7.0,
        precision="bf16",
        optimizer="adamw",
        training_mode="training",
        batch_size=2,
        sequence_length=2048,
        gradient_checkpointing=True,
        safety_margin_pct=20.0,
    )
    first = estimate_vram(params)
    second = estimate_vram(params)
    assert first == second
    assert first.weights_gb > 0
    assert first.gradients_gb > 0
    assert first.optimizer_gb > 0
    assert first.activations_gb > 0
    assert abs(first.total_required_gb - (first.subtotal_gb + first.safety_margin_gb)) < 0.01
    assert len(first.assumptions) >= 5


def test_fp32_weights_double_bf16_weights() -> None:
    bf16 = estimate_vram(VRAMEstimateInput(model_size_params_b=1.0, precision="bf16"))
    fp32 = estimate_vram(VRAMEstimateInput(model_size_params_b=1.0, precision="fp32"))
    assert abs(fp32.weights_gb - bf16.weights_gb * 2) < 0.01


def test_inference_mode_zeroes_gradients_and_optimizer() -> None:
    res = estimate_vram(
        VRAMEstimateInput(
            model_size_params_b=7.0,
            precision="fp16",
            training_mode="inference",
            batch_size=1,
            sequence_length=2048,
        )
    )
    assert res.gradients_gb == 0.0
    assert res.optimizer_gb == 0.0
    assert res.weights_gb > 12.0


def test_gradient_checkpointing_reduces_activations() -> None:
    without = estimate_vram(
        VRAMEstimateInput(
            model_size_params_b=7.0,
            batch_size=4,
            sequence_length=2048,
            gradient_checkpointing=False,
        )
    )
    with_ckpt = estimate_vram(
        VRAMEstimateInput(
            model_size_params_b=7.0,
            batch_size=4,
            sequence_length=2048,
            gradient_checkpointing=True,
        )
    )
    assert with_ckpt.activations_gb < without.activations_gb
    assert abs(with_ckpt.activations_gb / without.activations_gb - 0.25) < 0.01


def test_lora_trainable_fraction_reduces_optimizer_and_gradients() -> None:
    full = estimate_vram(VRAMEstimateInput(model_size_params_b=7.0, trainable_fraction=1.0))
    lora = estimate_vram(VRAMEstimateInput(model_size_params_b=7.0, trainable_fraction=0.02))
    assert lora.gradients_gb < full.gradients_gb * 0.05
    assert lora.optimizer_gb < full.optimizer_gb * 0.05
    assert lora.weights_gb == full.weights_gb


def test_invalid_inputs_raise_value_error() -> None:
    with pytest.raises(ValueError):
        estimate_vram(VRAMEstimateInput(model_size_params_b=-1.0))
    with pytest.raises(ValueError):
        estimate_vram(VRAMEstimateInput(model_size_params_b=1.0, precision="fp4"))
    with pytest.raises(ValueError):
        estimate_vram(VRAMEstimateInput(model_size_params_b=1.0, trainable_fraction=0.0))


def test_assess_gpu_fit_tiers() -> None:
    optimal = assess_gpu_fit(
        gpu_id="g1", gpu_model="A100-80GB", vram_total_mb=81920, required_gb=40.0
    )
    tight = assess_gpu_fit(
        gpu_id="g2", gpu_model="A100-80GB", vram_total_mb=81920, required_gb=75.0
    )
    insufficient = assess_gpu_fit(
        gpu_id="g3", gpu_model="T4", vram_total_mb=16384, required_gb=24.0
    )
    assert optimal.fits is True and optimal.fit_tier == "optimal"
    assert tight.fits is True and tight.fit_tier == "tight"
    assert insufficient.fits is False and insufficient.fit_tier == "insufficient"

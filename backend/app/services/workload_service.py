"""Workload CRUD and deterministic VRAM/compatibility analysis service."""

import uuid
from dataclasses import asdict

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import AppError
from app.infrastructure.gpu_provider import GPUProvider
from app.infrastructure.vram_estimator import VRAMEstimateInput, assess_gpu_fit, estimate_vram
from app.models.user import User
from app.models.workload import Workload
from app.repositories.gpu_repo import GPURepository
from app.repositories.user_repo import UserRepository
from app.repositories.workload_repo import WorkloadRepository
from app.schemas.gpu import GPUFitSchema, VRAMEstimateSchema
from app.schemas.workload import (
    WorkloadAnalysisResponse,
    WorkloadCreate,
    WorkloadResponse,
    WorkloadUpdate,
)


class WorkloadService:
    def __init__(
        self,
        session: AsyncSession,
        gpu_provider: GPUProvider,
        settings: Settings,
    ) -> None:
        self._session = session
        self._gpu_provider = gpu_provider
        self._settings = settings
        self._repo = WorkloadRepository(session)
        self._users = UserRepository(session)
        self._gpus = GPURepository(session)

    async def create_workload(
        self, payload: WorkloadCreate, current_user: User
    ) -> WorkloadResponse:
        if payload.project_id is not None:
            project = await self._users.get_project_by_id(payload.project_id)
            if project is None:
                raise AppError(
                    "Referenced project not found.",
                    code="project_not_found",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            project_id = project.id
        else:
            project = await self._users.get_or_create_default_project(current_user)
            project_id = project.id

        if payload.gpu_id is not None:
            gpu = await self._gpus.get_by_id(payload.gpu_id)
            if gpu is None:
                raise AppError(
                    "Referenced GPU not found.",
                    code="gpu_not_found",
                    status_code=status.HTTP_404_NOT_FOUND,
                )

        workload = Workload(
            project_id=project_id,
            gpu_id=payload.gpu_id,
            name=payload.name,
            framework=payload.framework,
            model_type=payload.model_type,
            model_size_params_b=payload.model_size_params_b,
            dataset_size_gb=payload.dataset_size_gb,
            batch_size=payload.batch_size,
            sequence_length=payload.sequence_length,
            epochs=payload.epochs,
            precision=payload.precision,
            optimizer=payload.optimizer,
            training_mode=payload.training_mode,
            num_workers=payload.num_workers,
            gradient_accumulation_steps=payload.gradient_accumulation_steps,
            gradient_checkpointing=payload.gradient_checkpointing,
            trainable_fraction=payload.trainable_fraction,
            status=payload.status,
            duration_seconds=payload.duration_seconds,
            config_json=payload.config_json,
        )
        saved = await self._repo.create(workload)
        await self._session.commit()
        return WorkloadResponse.model_validate(saved)

    async def list_workloads(
        self,
        *,
        status_filter: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[WorkloadResponse], int]:
        rows, total = await self._repo.list_workloads(
            status=status_filter, limit=limit, offset=offset
        )
        return [WorkloadResponse.model_validate(row) for row in rows], total

    async def get_workload(self, workload_id: uuid.UUID) -> WorkloadResponse:
        workload = await self._repo.get_by_id(workload_id)
        if workload is None:
            raise AppError(
                f"Workload '{workload_id}' not found.",
                code="workload_not_found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return WorkloadResponse.model_validate(workload)

    async def update_workload(
        self, workload_id: uuid.UUID, payload: WorkloadUpdate
    ) -> WorkloadResponse:
        workload = await self._repo.get_by_id(workload_id)
        if workload is None:
            raise AppError(
                f"Workload '{workload_id}' not found.",
                code="workload_not_found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        updates = payload.model_dump(exclude_unset=True)
        if "gpu_id" in updates and updates["gpu_id"] is not None:
            gpu = await self._gpus.get_by_id(updates["gpu_id"])
            if gpu is None:
                raise AppError(
                    "Referenced GPU not found.",
                    code="gpu_not_found",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
        for field, value in updates.items():
            setattr(workload, field, value)
        await self._session.commit()
        await self._session.refresh(workload)
        return WorkloadResponse.model_validate(workload)

    async def analyze_workload(self, workload_id: uuid.UUID) -> WorkloadAnalysisResponse:
        workload = await self._repo.get_by_id(workload_id)
        if workload is None:
            raise AppError(
                f"Workload '{workload_id}' not found.",
                code="workload_not_found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        hidden_size = workload.config_json.get("hidden_size")
        num_layers = workload.config_json.get("num_layers")
        breakdown = estimate_vram(
            VRAMEstimateInput(
                model_size_params_b=workload.model_size_params_b,
                precision=workload.precision,
                optimizer=workload.optimizer,
                training_mode=workload.training_mode,
                batch_size=workload.batch_size,
                sequence_length=workload.sequence_length,
                gradient_checkpointing=workload.gradient_checkpointing,
                trainable_fraction=workload.trainable_fraction,
                hidden_size=int(hidden_size) if hidden_size else None,
                num_layers=int(num_layers) if num_layers else None,
                safety_margin_pct=self._settings.default_vram_safety_margin_pct,
            )
        )

        # Ensure inventory exists in DB
        if await self._gpus.count() == 0:
            await self._gpus.upsert_inventory(self._gpu_provider.get_gpu_inventory())
            await self._session.commit()
        gpus, _ = await self._gpus.list_all(limit=100, offset=0)

        assessments = [
            assess_gpu_fit(
                gpu_id=gpu.external_id,
                gpu_model=gpu.gpu_model,
                vram_total_mb=gpu.vram_total_mb,
                required_gb=breakdown.total_required_gb,
            )
            for gpu in gpus
        ]
        fitting = [a for a in assessments if a.fits]
        fitting.sort(key=lambda a: (a.fit_tier != "optimal", a.vram_total_gb))
        recommended = fitting[0].gpu_model if fitting else None

        warnings: list[str] = []
        if workload.training_mode == "training" and workload.precision == "fp32":
            warnings.append("FP32 training doubles weight memory vs BF16/FP16; consider BF16.")
        if workload.num_workers == 0:
            warnings.append("num_workers=0 loads data on main thread and may starve the GPU.")
        if not workload.gradient_checkpointing and breakdown.activations_gb > 12.0:
            warnings.append(
                f"High activation memory ({breakdown.activations_gb:.1f} GiB); "
                "enable gradient checkpointing or reduce batch_size."
            )
        if not fitting:
            warnings.append(
                f"No single configured GPU fits {breakdown.total_required_gb:.1f} GiB; "
                "consider LoRA/QLoRA, gradient checkpointing, smaller batch_size, or multi-GPU."
            )

        return WorkloadAnalysisResponse(
            workload_id=workload.id,
            workload_name=workload.name,
            effective_batch_size=workload.batch_size * workload.gradient_accumulation_steps,
            vram_estimate=VRAMEstimateSchema(**asdict(breakdown)),
            gpu_compatibility=[GPUFitSchema(**asdict(a)) for a in assessments],
            recommended_gpu_model=recommended,
            config_warnings=warnings,
            is_simulated_inventory=all(gpu.is_simulated for gpu in gpus) if gpus else True,
        )

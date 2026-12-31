"use client";

import { useMutation } from "@tanstack/react-query";
import { FormEvent, useState } from "react";
import { Sparkles } from "lucide-react";

import { Card, ErrorState, SimulatedBanner, StatusBadge } from "@/components/ui";
import { VRAMBreakdownChart } from "@/components/VRAMBreakdownChart";
import { apiRequest } from "@/lib/api";
import type { AgentExecution } from "@/types/api";

export default function RecommendPage() {
  const [form, setForm] = useState({
    model_type: "llm",
    model_size_params_b: "7",
    precision: "bf16",
    optimizer: "adamw",
    training_mode: "training",
    batch_size: "2",
    sequence_length: "2048",
    trainable_fraction: "1",
    gradient_checkpointing: true,
  });

  const recommend = useMutation({
    mutationFn: () =>
      apiRequest<AgentExecution>("/ai/recommend-gpu", {
        method: "POST",
        body: JSON.stringify({
          workload_config: {
            ...form,
            model_size_params_b: Number(form.model_size_params_b),
            batch_size: Number(form.batch_size),
            sequence_length: Number(form.sequence_length),
            trainable_fraction: Number(form.trainable_fraction),
          },
        }),
      }),
  });

  const report = recommend.data?.final_report_json;

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    recommend.mutate();
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-semibold text-slate-100">GPU Recommendation</h1>
          <p className="text-xs text-slate-400">
            Deterministic VRAM math paired with configured GPU inventory (never fabricated benchmarks).
          </p>
        </div>
        <SimulatedBanner isSimulated={true} />
      </div>

      <Card title="Workload Sizing Parameters">
        <form onSubmit={onSubmit} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <label className="text-xs text-slate-400">
            Model Params (B)
            <input
              type="number"
              step="0.1"
              min="0.01"
              value={form.model_size_params_b}
              onChange={(e) => setForm({ ...form, model_size_params_b: e.target.value })}
              className="mt-1 w-full rounded-lg border border-border bg-canvas px-3 py-1.5 text-sm text-slate-100"
            />
          </label>
          <label className="text-xs text-slate-400">
            Precision
            <select
              value={form.precision}
              onChange={(e) => setForm({ ...form, precision: e.target.value })}
              className="mt-1 w-full rounded-lg border border-border bg-canvas px-3 py-1.5 text-sm text-slate-100"
            >
              <option value="bf16">bf16</option>
              <option value="fp16">fp16</option>
              <option value="fp32">fp32</option>
              <option value="int8">int8</option>
            </select>
          </label>
          <label className="text-xs text-slate-400">
            Mode
            <select
              value={form.training_mode}
              onChange={(e) => setForm({ ...form, training_mode: e.target.value })}
              className="mt-1 w-full rounded-lg border border-border bg-canvas px-3 py-1.5 text-sm text-slate-100"
            >
              <option value="training">training</option>
              <option value="inference">inference</option>
            </select>
          </label>
          <label className="text-xs text-slate-400">
            Optimizer
            <select
              value={form.optimizer}
              onChange={(e) => setForm({ ...form, optimizer: e.target.value })}
              className="mt-1 w-full rounded-lg border border-border bg-canvas px-3 py-1.5 text-sm text-slate-100"
            >
              <option value="adamw">adamw</option>
              <option value="adam">adam</option>
              <option value="sgd_momentum">sgd_momentum</option>
              <option value="adafactor">adafactor</option>
              <option value="sgd">sgd</option>
              <option value="none">none</option>
            </select>
          </label>
          <label className="text-xs text-slate-400">
            Batch Size
            <input
              type="number"
              min="1"
              value={form.batch_size}
              onChange={(e) => setForm({ ...form, batch_size: e.target.value })}
              className="mt-1 w-full rounded-lg border border-border bg-canvas px-3 py-1.5 text-sm text-slate-100"
            />
          </label>
          <label className="text-xs text-slate-400">
            Sequence Length
            <input
              type="number"
              min="0"
              value={form.sequence_length}
              onChange={(e) => setForm({ ...form, sequence_length: e.target.value })}
              className="mt-1 w-full rounded-lg border border-border bg-canvas px-3 py-1.5 text-sm text-slate-100"
            />
          </label>
          <label className="text-xs text-slate-400">
            Trainable Fraction (e.g. 0.02 LoRA)
            <input
              type="number"
              step="0.01"
              min="0.01"
              max="1"
              value={form.trainable_fraction}
              onChange={(e) => setForm({ ...form, trainable_fraction: e.target.value })}
              className="mt-1 w-full rounded-lg border border-border bg-canvas px-3 py-1.5 text-sm text-slate-100"
            />
          </label>
          <div className="flex items-end justify-between gap-2">
            <label className="flex items-center gap-2 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={form.gradient_checkpointing}
                onChange={(e) => setForm({ ...form, gradient_checkpointing: e.target.checked })}
              />
              Checkpointing
            </label>
            <button
              type="submit"
              disabled={recommend.isPending}
              className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 px-3 py-2 text-xs font-medium text-slate-950 hover:bg-sky-400 disabled:opacity-50"
            >
              <Sparkles className="h-3.5 w-3.5" />
              {recommend.isPending ? "Calculating..." : "Recommend"}
            </button>
          </div>
        </form>
      </Card>

      {recommend.isError && <ErrorState message={recommend.error.message} />}

      {report?.vram_estimate && (
        <div className="space-y-6">
          <div className="grid gap-6 lg:grid-cols-2">
            <Card
              title="VRAM Memory Breakdown"
              subtitle={`Total required: ${report.vram_estimate.total_required_gb.toFixed(2)} GiB · Best fit: ${report.recommended_gpu || "None (multi-GPU / LoRA needed)"}`}
            >
              <VRAMBreakdownChart estimate={report.vram_estimate} />
            </Card>
            <Card title="Documented Estimator Assumptions">
              <ul className="list-disc space-y-1.5 pl-4 text-xs text-slate-300">
                {report.vram_estimate.assumptions.map((a, i) => (
                  <li key={i}>{a}</li>
                ))}
              </ul>
            </Card>
          </div>

          <Card title="GPU Compatibility (Simulated Inventory)">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-border text-slate-400">
                  <tr>
                    <th className="py-2 pr-4">GPU Model</th>
                    <th className="py-2 pr-4">VRAM</th>
                    <th className="py-2 pr-4">Required</th>
                    <th className="py-2 pr-4">Headroom</th>
                    <th className="py-2 pr-4">Est. Util</th>
                    <th className="py-2">Fit</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/60">
                  {report.gpu_compatibility.map((g) => (
                    <tr key={g.gpu_id}>
                      <td className="py-2 pr-4 font-medium text-slate-100">{g.gpu_model}</td>
                      <td className="py-2 pr-4 font-mono">{g.vram_total_gb} GiB</td>
                      <td className="py-2 pr-4 font-mono">{g.required_gb} GiB</td>
                      <td className="py-2 pr-4 font-mono">{g.headroom_gb} GiB</td>
                      <td className="py-2 pr-4 font-mono">{g.estimated_vram_util_pct}%</td>
                      <td className="py-2"><StatusBadge status={g.fit_tier} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}

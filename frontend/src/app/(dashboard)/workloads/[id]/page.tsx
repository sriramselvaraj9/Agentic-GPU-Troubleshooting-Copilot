"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Sparkles } from "lucide-react";

import { Card, ErrorState, LoadingState, StatusBadge } from "@/components/ui";
import { VRAMBreakdownChart } from "@/components/VRAMBreakdownChart";
import { apiRequest } from "@/lib/api";
import type { Workload, WorkloadAnalysis } from "@/types/api";

export default function WorkloadDetailPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;

  const workload = useQuery({
    queryKey: ["workloads", id],
    queryFn: () => apiRequest<Workload>(`/workloads/${id}`),
  });

  const analyze = useMutation({
    mutationFn: () =>
      apiRequest<WorkloadAnalysis>(`/workloads/${id}/analyze`, { method: "POST" }),
  });

  if (workload.isLoading) return <LoadingState label="Loading workload..." />;
  if (workload.isError) return <ErrorState message={workload.error.message} />;
  const w = workload.data!;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <Link
            href="/workloads"
            className="mb-1 inline-flex items-center gap-1 text-xs text-slate-400 hover:text-slate-200"
          >
            <ArrowLeft className="h-3 w-3" /> Back to Workloads
          </Link>
          <h1 className="text-xl font-semibold text-slate-100">{w.name}</h1>
        </div>
        <button
          onClick={() => analyze.mutate()}
          disabled={analyze.isPending}
          className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 px-3 py-1.5 text-xs font-medium text-slate-950 hover:bg-sky-400 disabled:opacity-50"
        >
          <Sparkles className="h-3.5 w-3.5" />
          {analyze.isPending ? "Analyzing..." : "Run VRAM Analysis"}
        </button>
      </div>

      <Card title="Configuration" action={<StatusBadge status={w.status} />}>
        <div className="grid gap-3 text-xs sm:grid-cols-3 lg:grid-cols-4">
          <div><span className="text-slate-400">Framework:</span> {w.framework}</div>
          <div><span className="text-slate-400">Model Type:</span> {w.model_type}</div>
          <div><span className="text-slate-400">Params:</span> {w.model_size_params_b}B</div>
          <div><span className="text-slate-400">Precision:</span> {w.precision}</div>
          <div><span className="text-slate-400">Optimizer:</span> {w.optimizer}</div>
          <div><span className="text-slate-400">Batch / Accum:</span> {w.batch_size} / {w.gradient_accumulation_steps}</div>
          <div><span className="text-slate-400">Seq Length:</span> {w.sequence_length ?? "N/A"}</div>
          <div><span className="text-slate-400">Checkpointing:</span> {w.gradient_checkpointing ? "Enabled" : "Disabled"}</div>
          <div><span className="text-slate-400">DataLoader Workers:</span> {w.num_workers}</div>
          <div><span className="text-slate-400">Trainable Fraction:</span> {(w.trainable_fraction * 100).toFixed(0)}%</div>
        </div>
      </Card>

      {analyze.isError && <ErrorState message={analyze.error.message} />}

      {analyze.data && (
        <div className="space-y-6">
          <div className="grid gap-6 lg:grid-cols-2">
            <Card
              title="Deterministic VRAM Breakdown"
              subtitle={`Total required: ${analyze.data.vram_estimate.total_required_gb.toFixed(2)} GiB (incl. ${analyze.data.vram_estimate.safety_margin_pct}% safety margin)`}
            >
              <VRAMBreakdownChart estimate={analyze.data.vram_estimate} />
            </Card>
            <Card title="Assumptions & Warnings">
              {analyze.data.config_warnings.length > 0 && (
                <div className="mb-3 space-y-1.5">
                  {analyze.data.config_warnings.map((warn, idx) => (
                    <div
                      key={idx}
                      className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-2 text-xs text-amber-200"
                    >
                      {warn}
                    </div>
                  ))}
                </div>
              )}
              <ul className="list-disc space-y-1 pl-4 text-xs text-slate-300">
                {analyze.data.vram_estimate.assumptions.map((a, idx) => (
                  <li key={idx}>{a}</li>
                ))}
              </ul>
            </Card>
          </div>

          <Card
            title="GPU Compatibility Matrix"
            subtitle={
              analyze.data.recommended_gpu_model
                ? `Best match: ${analyze.data.recommended_gpu_model} (simulated inventory)`
                : "No single configured GPU fits this workload"
            }
          >
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-border text-slate-400">
                  <tr>
                    <th className="py-2 pr-4">GPU Model</th>
                    <th className="py-2 pr-4">Total VRAM</th>
                    <th className="py-2 pr-4">Headroom</th>
                    <th className="py-2 pr-4">Est. Usage</th>
                    <th className="py-2">Fit Tier</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/60">
                  {analyze.data.gpu_compatibility.map((g) => (
                    <tr key={g.gpu_id}>
                      <td className="py-2 pr-4 font-medium text-slate-100">{g.gpu_model}</td>
                      <td className="py-2 pr-4 font-mono">{g.vram_total_gb} GiB</td>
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

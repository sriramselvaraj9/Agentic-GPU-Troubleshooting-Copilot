"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { FormEvent, useState } from "react";
import { Plus } from "lucide-react";

import { Card, EmptyState, ErrorState, LoadingState, StatusBadge } from "@/components/ui";
import { apiRequest } from "@/lib/api";
import type { PaginatedResponse, Workload } from "@/types/api";

export default function WorkloadsPage() {
  const qc = useQueryClient();
  const [showForm, setShowForm] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({
    name: "",
    framework: "pytorch",
    model_type: "llm",
    model_size_params_b: "7",
    batch_size: "4",
    sequence_length: "2048",
    precision: "bf16",
    optimizer: "adamw",
    num_workers: "4",
    gradient_checkpointing: true,
  });

  const workloads = useQuery({
    queryKey: ["workloads"],
    queryFn: () => apiRequest<PaginatedResponse<Workload>>("/workloads"),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiRequest<Workload>("/workloads", {
        method: "POST",
        body: JSON.stringify({
          name: form.name,
          framework: form.framework,
          model_type: form.model_type,
          model_size_params_b: Number(form.model_size_params_b),
          batch_size: Number(form.batch_size),
          sequence_length: Number(form.sequence_length),
          precision: form.precision,
          optimizer: form.optimizer,
          num_workers: Number(form.num_workers),
          gradient_checkpointing: form.gradient_checkpointing,
        }),
      }),
    onSuccess: () => {
      setShowForm(false);
      setError(null);
      setForm({ ...form, name: "" });
      qc.invalidateQueries({ queryKey: ["workloads"] });
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Failed to create workload."),
  });

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    createMutation.mutate();
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-semibold text-slate-100">Workloads</h1>
          <p className="text-xs text-slate-400">
            Manage ML training jobs and run deterministic VRAM analysis.
          </p>
        </div>
        <button
          onClick={() => setShowForm((v) => !v)}
          className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 px-3 py-1.5 text-xs font-medium text-slate-950 hover:bg-sky-400"
        >
          <Plus className="h-3.5 w-3.5" /> New workload
        </button>
      </div>

      {showForm && (
        <Card title="Create Workload" subtitle="Requires Engineer or Admin role.">
          {error && <div className="mb-3"><ErrorState message={error} /></div>}
          <form onSubmit={onSubmit} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <input
              required
              placeholder="Workload name (e.g. llama-7b-ft)"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              className="rounded-lg border border-border bg-canvas px-3 py-2 text-sm sm:col-span-2"
            />
            <select
              value={form.framework}
              onChange={(e) => setForm({ ...form, framework: e.target.value })}
              className="rounded-lg border border-border bg-canvas px-3 py-2 text-sm"
            >
              <option value="pytorch">PyTorch</option>
              <option value="tensorflow">TensorFlow</option>
              <option value="jax">JAX</option>
            </select>
            <input
              required
              placeholder="Model type (llm, vision)"
              value={form.model_type}
              onChange={(e) => setForm({ ...form, model_type: e.target.value })}
              className="rounded-lg border border-border bg-canvas px-3 py-2 text-sm"
            />
            <label className="text-xs text-slate-400">
              Params (B)
              <input
                type="number"
                step="0.1"
                min="0.01"
                required
                value={form.model_size_params_b}
                onChange={(e) => setForm({ ...form, model_size_params_b: e.target.value })}
                className="mt-1 w-full rounded-lg border border-border bg-canvas px-3 py-1.5 text-sm text-slate-100"
              />
            </label>
            <label className="text-xs text-slate-400">
              Batch Size
              <input
                type="number"
                min="1"
                required
                value={form.batch_size}
                onChange={(e) => setForm({ ...form, batch_size: e.target.value })}
                className="mt-1 w-full rounded-lg border border-border bg-canvas px-3 py-1.5 text-sm text-slate-100"
              />
            </label>
            <label className="text-xs text-slate-400">
              Seq Length
              <input
                type="number"
                min="0"
                value={form.sequence_length}
                onChange={(e) => setForm({ ...form, sequence_length: e.target.value })}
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
            <label className="flex items-center gap-2 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={form.gradient_checkpointing}
                onChange={(e) => setForm({ ...form, gradient_checkpointing: e.target.checked })}
              />
              Gradient checkpointing
            </label>
            <div className="sm:col-span-2 lg:col-span-3 flex justify-end">
              <button
                type="submit"
                disabled={createMutation.isPending}
                className="rounded-lg bg-sky-500 px-4 py-2 text-xs font-medium text-slate-950 hover:bg-sky-400 disabled:opacity-50"
              >
                {createMutation.isPending ? "Creating..." : "Create Workload"}
              </button>
            </div>
          </form>
        </Card>
      )}

      {workloads.isLoading ? (
        <LoadingState label="Loading workloads..." />
      ) : workloads.isError ? (
        <ErrorState message={workloads.error.message} />
      ) : !workloads.data?.items.length ? (
        <EmptyState
          title="No workloads yet"
          description="Create a workload to analyze VRAM consumption and GPU compatibility."
        />
      ) : (
        <Card title={`Workloads (${workloads.data.total})`}>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-border text-slate-400">
                <tr>
                  <th className="py-2 pr-4">Name</th>
                  <th className="py-2 pr-4">Model</th>
                  <th className="py-2 pr-4">Params</th>
                  <th className="py-2 pr-4">Batch</th>
                  <th className="py-2 pr-4">Precision</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60">
                {workloads.data.items.map((w) => (
                  <tr key={w.id} className="hover:bg-elevated/40">
                    <td className="py-2.5 pr-4 font-medium text-slate-100">{w.name}</td>
                    <td className="py-2.5 pr-4 text-slate-300">
                      {w.framework} · {w.model_type}
                    </td>
                    <td className="py-2.5 pr-4 font-mono">{w.model_size_params_b}B</td>
                    <td className="py-2.5 pr-4 font-mono">{w.batch_size}</td>
                    <td className="py-2.5 pr-4 font-mono">{w.precision}</td>
                    <td className="py-2.5 pr-4">
                      <StatusBadge status={w.status} />
                    </td>
                    <td className="py-2.5 text-right">
                      <Link
                        href={`/workloads/${w.id}`}
                        className="text-sky-400 hover:underline"
                      >
                        Inspect →
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}

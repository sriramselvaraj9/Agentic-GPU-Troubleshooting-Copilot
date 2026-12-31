"use client";

import { useQuery } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import { useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
  SimulatedBanner,
  StatusBadge,
} from "@/components/ui";
import { apiRequest } from "@/lib/api";
import type { GPUMetric, GPUResource, PaginatedResponse } from "@/types/api";

export default function GPUsPage() {
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const gpus = useQuery({
    queryKey: ["gpus"],
    queryFn: () => apiRequest<PaginatedResponse<GPUResource>>("/gpus"),
  });

  const activeId = selectedId || gpus.data?.items[0]?.id || null;

  const metrics = useQuery({
    queryKey: ["gpus", activeId, "metrics"],
    queryFn: () => apiRequest<GPUMetric[]>(`/gpus/${activeId}/metrics?limit=25&sample_new=true`),
    enabled: Boolean(activeId),
  });

  if (gpus.isLoading) return <LoadingState label="Loading GPU inventory..." />;
  if (gpus.isError) return <ErrorState message={gpus.error.message} />;
  if (!gpus.data?.items.length) {
    return <EmptyState title="No GPUs discovered" description="Check the active GPUProvider." />;
  }

  const activeGpu = gpus.data.items.find((g) => g.id === activeId) || gpus.data.items[0];
  const chartData =
    metrics.data?.map((m) => ({
      time: new Date(m.recorded_at).toLocaleTimeString(),
      gpu: m.utilization_pct,
      cpu: m.cpu_utilization_pct,
      temp: m.temperature_c,
      vramGb: Number((m.memory_used_mb / 1024).toFixed(1)),
    })) || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-semibold text-slate-100">GPU Monitoring</h1>
          <p className="text-xs text-slate-400">
            Select a device to sample and inspect telemetry history.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <SimulatedBanner isSimulated={activeGpu.is_simulated} />
          <button
            onClick={() => metrics.refetch()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs text-slate-200 hover:bg-elevated"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${metrics.isFetching ? "animate-spin" : ""}`} />
            Sample now
          </button>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {gpus.data.items.map((gpu) => (
          <button
            key={gpu.id}
            onClick={() => setSelectedId(gpu.id)}
            className={`rounded-xl border p-4 text-left transition ${
              gpu.id === activeGpu.id
                ? "border-sky-500 bg-sky-500/10"
                : "border-border bg-surface hover:border-slate-600"
            }`}
          >
            <div className="flex items-center justify-between">
              <span className="text-sm font-semibold text-slate-100">{gpu.gpu_model}</span>
              <StatusBadge status={gpu.status} />
            </div>
            <div className="mt-1 text-xs text-slate-400">{gpu.name}</div>
            <div className="mt-3 flex flex-wrap gap-3 text-xs text-slate-300">
              <span>{gpu.vram_total_gb} GiB VRAM</span>
              {gpu.compute_capability && <span>CC {gpu.compute_capability}</span>}
              {gpu.hourly_cost_usd != null && (
                <span className="text-amber-300">${gpu.hourly_cost_usd.toFixed(2)}/hr*</span>
              )}
            </div>
          </button>
        ))}
      </div>

      <p className="text-[11px] text-slate-500">
        * Illustrative sample pricing from SimulatedGPUProvider; not live cloud pricing.
      </p>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title={`Utilization — ${activeGpu.gpu_model}`} subtitle="GPU vs CPU %">
          {metrics.isLoading ? (
            <LoadingState />
          ) : metrics.isError ? (
            <ErrorState message={metrics.error.message} />
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#222f46" />
                  <XAxis dataKey="time" tick={{ fill: "#94a3b8", fontSize: 10 }} />
                  <YAxis domain={[0, 100]} tick={{ fill: "#94a3b8", fontSize: 11 }} unit="%" />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0f1623",
                      border: "1px solid #222f46",
                      borderRadius: "8px",
                    }}
                  />
                  <Line type="monotone" dataKey="gpu" name="GPU %" stroke="#38bdf8" dot={false} />
                  <Line type="monotone" dataKey="cpu" name="CPU %" stroke="#f59e0b" dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        <Card title={`Memory & Temperature — ${activeGpu.gpu_model}`} subtitle="GiB used & °C">
          {metrics.isLoading ? (
            <LoadingState />
          ) : metrics.isError ? (
            <ErrorState message={metrics.error.message} />
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#222f46" />
                  <XAxis dataKey="time" tick={{ fill: "#94a3b8", fontSize: 10 }} />
                  <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0f1623",
                      border: "1px solid #222f46",
                      borderRadius: "8px",
                    }}
                  />
                  <Line type="monotone" dataKey="vramGb" name="VRAM GiB" stroke="#818cf8" dot={false} />
                  <Line type="monotone" dataKey="temp" name="Temp °C" stroke="#fb7185" dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}

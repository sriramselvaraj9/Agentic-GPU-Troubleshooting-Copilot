"use client";

import { useQuery } from "@tanstack/react-query";
import { Activity, AlertTriangle, CheckCircle2, Cpu, Gauge } from "lucide-react";
import Link from "next/link";
import {
  Bar,
  BarChart,
  CartesianGrid,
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
  StatCard,
  StatusBadge,
} from "@/components/ui";
import { apiRequest } from "@/lib/api";
import type {
  AgentExecution,
  DashboardMetrics,
  DashboardOverview,
  Incident,
  PaginatedResponse,
} from "@/types/api";

export default function DashboardPage() {
  const overview = useQuery({
    queryKey: ["dashboard", "overview"],
    queryFn: () => apiRequest<DashboardOverview>("/dashboard/overview"),
    refetchInterval: 15_000,
  });

  const metrics = useQuery({
    queryKey: ["dashboard", "metrics"],
    queryFn: () => apiRequest<DashboardMetrics>("/dashboard/metrics?sample_new=false"),
    refetchInterval: 15_000,
  });

  const incidents = useQuery({
    queryKey: ["incidents", "recent"],
    queryFn: () => apiRequest<PaginatedResponse<Incident>>("/incidents?limit=5"),
  });

  const executions = useQuery({
    queryKey: ["executions", "recent"],
    queryFn: () => apiRequest<PaginatedResponse<AgentExecution>>("/executions?limit=5"),
  });

  if (overview.isLoading) return <LoadingState label="Loading cluster overview..." />;
  if (overview.isError) return <ErrorState message={overview.error.message} />;
  const data = overview.data!;

  const chartData =
    metrics.data?.points.map((p) => {
      const total = p.memory_used_mb + p.memory_available_mb;
      return {
        name: p.gpu_model.replace("NVIDIA ", "").replace("-SXM4", "").replace("-SXM5", ""),
        util: Math.round(p.utilization_pct),
        mem: total > 0 ? Math.round((p.memory_used_mb / total) * 100) : 0,
      };
    }) || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-semibold text-slate-100">Cluster Overview</h1>
          <p className="text-xs text-slate-400">
            Source: <span className="font-mono text-slate-300">{data.data_source}</span>
          </p>
        </div>
        <SimulatedBanner isSimulated={data.is_simulated} />
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Total GPUs"
          value={data.total_gpus}
          hint={`${data.available_gpus} available`}
          icon={<Cpu className="h-4 w-4" />}
        />
        <StatCard
          label="Avg GPU Utilization"
          value={`${data.avg_gpu_utilization_pct.toFixed(1)}%`}
          hint={`Avg VRAM: ${data.avg_gpu_memory_utilization_pct.toFixed(1)}%`}
          icon={<Gauge className="h-4 w-4" />}
        />
        <StatCard
          label="Active / Failed Jobs"
          value={`${data.active_workloads} / ${data.failed_workloads}`}
          hint={`${data.total_workloads} total workloads`}
          icon={<Activity className="h-4 w-4" />}
        />
        <StatCard
          label="Incidents / Approvals"
          value={`${data.open_incidents} / ${data.pending_approvals}`}
          hint="Open incidents · pending gates"
          icon={<AlertTriangle className="h-4 w-4" />}
        />
      </div>

      <Card
        title="GPU Utilization & Memory (%)"
        subtitle={
          data.is_simulated
            ? "Simulated telemetry snapshots — not live hardware metrics"
            : "Live hardware telemetry"
        }
      >
        {chartData.length === 0 ? (
          <EmptyState title="No metrics yet" description="Telemetry will appear once GPUs report." />
        ) : (
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#222f46" />
                <XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 12 }} />
                <YAxis domain={[0, 100]} tick={{ fill: "#94a3b8", fontSize: 12 }} unit="%" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f1623",
                    border: "1px solid #222f46",
                    borderRadius: "8px",
                  }}
                />
                <Bar dataKey="util" name="GPU Util %" fill="#38bdf8" radius={[4, 4, 0, 0]} />
                <Bar dataKey="mem" name="VRAM Used %" fill="#818cf8" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card
          title="Recent Incidents"
          action={
            <Link href="/incidents" className="text-xs text-sky-400 hover:underline">
              View all
            </Link>
          }
        >
          {incidents.isLoading ? (
            <LoadingState label="Loading incidents..." />
          ) : incidents.isError ? (
            <ErrorState message={incidents.error.message} />
          ) : !incidents.data?.items.length ? (
            <EmptyState title="No incidents" description="Create an incident to run agent diagnosis." />
          ) : (
            <div className="space-y-2">
              {incidents.data.items.map((inc) => (
                <Link
                  key={inc.id}
                  href={`/incidents/${inc.id}`}
                  className="flex items-center justify-between rounded-lg border border-border bg-elevated/40 p-3 text-xs transition hover:border-sky-500/40"
                >
                  <div className="min-w-0 pr-3">
                    <div className="truncate font-medium text-slate-100">{inc.title}</div>
                    <div className="mt-0.5 text-slate-400">{inc.category}</div>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    <StatusBadge status={inc.severity} />
                    <StatusBadge status={inc.status} />
                  </div>
                </Link>
              ))}
            </div>
          )}
        </Card>

        <Card
          title="Recent Agent Activity"
          action={
            <Link href="/executions" className="text-xs text-sky-400 hover:underline">
              View history
            </Link>
          }
        >
          {executions.isLoading ? (
            <LoadingState label="Loading executions..." />
          ) : executions.isError ? (
            <ErrorState message={executions.error.message} />
          ) : !executions.data?.items.length ? (
            <EmptyState
              title="No agent runs yet"
              description="Run a diagnosis in AI Copilot or investigate an incident."
              action={
                <Link
                  href="/copilot"
                  className="inline-flex items-center gap-1 rounded-lg bg-sky-500 px-3 py-1.5 text-xs font-medium text-slate-950"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" /> Open AI Copilot
                </Link>
              }
            />
          ) : (
            <div className="space-y-2">
              {executions.data.items.map((ex) => (
                <Link
                  key={ex.id}
                  href="/executions"
                  className="flex items-center justify-between rounded-lg border border-border bg-elevated/40 p-3 text-xs transition hover:border-sky-500/40"
                >
                  <div className="min-w-0 pr-3">
                    <div className="font-medium text-slate-100">{ex.workflow_type}</div>
                    <div className="mt-0.5 font-mono text-[11px] text-slate-400">
                      {ex.total_latency_ms.toFixed(0)} ms · {ex.iterations} steps
                    </div>
                  </div>
                  <StatusBadge status={ex.status} />
                </Link>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}

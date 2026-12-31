"use client";

import { useQuery } from "@tanstack/react-query";

import { Card, ErrorState, LoadingState, StatusBadge } from "@/components/ui";
import { apiRequest, fetchBackendRoot } from "@/lib/api";
import type { User } from "@/types/api";

interface HealthPayload {
  status: string;
  service: string;
  version: string;
  environment: string;
  llm_provider: string;
  gpu_provider: string;
  is_simulated_gpu: boolean;
}

interface ReadyPayload {
  status: string;
  dependencies: Array<{
    name: string;
    status: string;
    latency_ms: number;
    error: string | null;
  }>;
}

export default function SettingsPage() {
  const me = useQuery({
    queryKey: ["auth", "me"],
    queryFn: () => apiRequest<User>("/auth/me"),
  });

  const health = useQuery({
    queryKey: ["backend", "health"],
    queryFn: () => fetchBackendRoot<HealthPayload>("/health"),
  });

  const ready = useQuery({
    queryKey: ["backend", "ready"],
    queryFn: () => fetchBackendRoot<ReadyPayload>("/health/ready"),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-100">Settings &amp; System Status</h1>
        <p className="text-xs text-slate-400">
          Inspect your active RBAC role, configured AI/GPU providers, and dependency health.
        </p>
      </div>

      <Card title="Active User Profile">
        {me.isLoading ? (
          <LoadingState />
        ) : me.isError ? (
          <ErrorState message={me.error.message} />
        ) : (
          <div className="grid gap-3 text-xs sm:grid-cols-3">
            <div><span className="text-slate-400">Name:</span> {me.data?.full_name}</div>
            <div><span className="text-slate-400">Email:</span> {me.data?.email}</div>
            <div>
              <span className="text-slate-400">Role:</span>{" "}
              <span className="rounded bg-sky-500/20 px-2 py-0.5 font-mono uppercase text-sky-300">
                {me.data?.role}
              </span>
            </div>
          </div>
        )}
      </Card>

      <Card title="Backend Provider Configuration">
        {health.isLoading ? (
          <LoadingState />
        ) : health.isError ? (
          <ErrorState message={health.error.message} />
        ) : (
          <div className="grid gap-3 text-xs sm:grid-cols-3">
            <div><span className="text-slate-400">Version:</span> {health.data?.version}</div>
            <div><span className="text-slate-400">Environment:</span> {health.data?.environment}</div>
            <div><span className="text-slate-400">LLM Provider:</span> {health.data?.llm_provider}</div>
            <div><span className="text-slate-400">GPU Provider:</span> {health.data?.gpu_provider}</div>
            <div>
              <span className="text-slate-400">Simulated GPU:</span>{" "}
              {health.data?.is_simulated_gpu ? "Yes (simulated)" : "No (hardware)"}
            </div>
            <div><StatusBadge status={health.data?.status || "unknown"} /></div>
          </div>
        )}
      </Card>

      <Card title="Infrastructure Dependencies">
        {ready.isLoading ? (
          <LoadingState />
        ) : ready.isError ? (
          <ErrorState message={ready.error.message} />
        ) : (
          <div className="space-y-2 text-xs">
            {ready.data?.dependencies.map((dep) => (
              <div
                key={dep.name}
                className="flex items-center justify-between rounded-lg border border-border bg-elevated/40 p-3"
              >
                <span className="font-mono font-medium uppercase text-slate-200">{dep.name}</span>
                <div className="flex items-center gap-3">
                  <span className="font-mono text-slate-400">{dep.latency_ms} ms</span>
                  <StatusBadge status={dep.status} />
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}

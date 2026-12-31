"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ExecutionTraceView } from "@/components/ExecutionTraceView";
import { Card, EmptyState, ErrorState, LoadingState, StatusBadge } from "@/components/ui";
import { apiRequest } from "@/lib/api";
import type { AgentExecution, PaginatedResponse } from "@/types/api";

export default function ExecutionsPage() {
  const qc = useQueryClient();
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const list = useQuery({
    queryKey: ["executions"],
    queryFn: () => apiRequest<PaginatedResponse<AgentExecution>>("/executions?limit=50"),
  });

  const detail = useQuery({
    queryKey: ["executions", selectedId],
    queryFn: () => apiRequest<AgentExecution>(`/executions/${selectedId}`),
    enabled: Boolean(selectedId),
  });

  const decide = useMutation({
    mutationFn: ({ execId, approve }: { execId: string; approve: boolean }) =>
      apiRequest<AgentExecution>(
        `/executions/${execId}/${approve ? "approve" : "reject"}`,
        {
          method: "POST",
          body: JSON.stringify({
            comment: approve ? "Approved from history" : "Rejected from history",
          }),
        }
      ),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["executions"] });
      qc.invalidateQueries({ queryKey: ["executions", selectedId] });
    },
  });

  if (list.isLoading) return <LoadingState label="Loading execution history..." />;
  if (list.isError) return <ErrorState message={list.error.message} />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-100">Agent Execution History</h1>
        <p className="text-xs text-slate-400">
          Inspect LangGraph workflow traces, tool calls, latency, tokens, and sandbox audits.
        </p>
      </div>

      {!list.data?.items.length ? (
        <EmptyState
          title="No executions yet"
          description="Use AI Copilot or investigate an incident to generate execution traces."
        />
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card title={`Runs (${list.data.total})`} className="lg:col-span-1">
            <div className="space-y-2">
              {list.data.items.map((ex) => (
                <button
                  key={ex.id}
                  onClick={() => setSelectedId(ex.id)}
                  className={`w-full rounded-lg border p-3 text-left text-xs transition ${
                    selectedId === ex.id
                      ? "border-sky-500 bg-sky-500/10"
                      : "border-border bg-elevated/40 hover:border-slate-600"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-slate-100">{ex.workflow_type}</span>
                    <StatusBadge status={ex.status} />
                  </div>
                  <div className="mt-1 font-mono text-[11px] text-slate-400">
                    {ex.total_latency_ms.toFixed(0)} ms · {ex.iterations} steps
                  </div>
                </button>
              ))}
            </div>
          </Card>

          <div className="lg:col-span-2">
            {!selectedId ? (
              <EmptyState title="Select a run" description="Choose an execution on the left to inspect its trace." />
            ) : detail.isLoading ? (
              <LoadingState label="Loading trace..." />
            ) : detail.isError ? (
              <ErrorState message={detail.error.message} />
            ) : detail.data ? (
              <ExecutionTraceView
                execution={detail.data}
                busy={decide.isPending}
                onApprove={(execId) => decide.mutate({ execId, approve: true })}
                onReject={(execId) => decide.mutate({ execId, approve: false })}
              />
            ) : null}
          </div>
        </div>
      )}
    </div>
  );
}

"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { CheckCircle2, XCircle } from "lucide-react";

import { Card, EmptyState, ErrorState, LoadingState, StatusBadge } from "@/components/ui";
import { apiRequest } from "@/lib/api";
import type { AgentExecution, ExecutionApproval } from "@/types/api";

export default function ApprovalsPage() {
  const qc = useQueryClient();
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);

  const pending = useQuery({
    queryKey: ["approvals", "pending"],
    queryFn: () => apiRequest<ExecutionApproval[]>("/executions/approvals/pending"),
  });

  const decide = useMutation({
    mutationFn: ({ execId, approve }: { execId: string; approve: boolean }) =>
      apiRequest<AgentExecution>(
        `/executions/${execId}/${approve ? "approve" : "reject"}`,
        {
          method: "POST",
          body: JSON.stringify({
            comment: comment || (approve ? "Approved by reviewer" : "Rejected by reviewer"),
          }),
        }
      ),
    onSuccess: () => {
      setComment("");
      setError(null);
      qc.invalidateQueries({ queryKey: ["approvals", "pending"] });
      qc.invalidateQueries({ queryKey: ["dashboard", "overview"] });
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Action failed."),
  });

  if (pending.isLoading) return <LoadingState label="Loading pending approvals..." />;
  if (pending.isError) return <ErrorState message={pending.error.message} />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-100">Approval Management</h1>
        <p className="text-xs text-slate-400">
          Review and authorize mutating or disruptive recovery actions (Engineer/Admin role required).
        </p>
      </div>

      {error && <ErrorState message={error} />}

      {!pending.data?.length ? (
        <EmptyState
          title="No pending approvals"
          description="When an agent recommends a mutating recovery action, it appears here for sign-off."
        />
      ) : (
        <Card title={`Pending Actions (${pending.data.length})`}>
          <div className="mb-4">
            <input
              placeholder="Optional review comment..."
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              className="w-full max-w-md rounded-lg border border-border bg-canvas px-3 py-1.5 text-xs"
            />
          </div>
          <div className="space-y-3">
            {pending.data.map((apr) => (
              <div
                key={apr.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-elevated/40 p-4 text-xs"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-semibold text-slate-100">{apr.action_name}</span>
                    <StatusBadge status={apr.risk_level} />
                  </div>
                  <div className="mt-1 font-mono text-[11px] text-slate-400">
                    Params: {JSON.stringify(apr.action_params_json)}
                  </div>
                  <div className="mt-0.5 text-[11px] text-slate-500">
                    Execution: {apr.execution_id}
                  </div>
                </div>
                <div className="flex gap-2">
                  <button
                    disabled={decide.isPending}
                    onClick={() => decide.mutate({ execId: apr.execution_id, approve: true })}
                    className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-500 disabled:opacity-50"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" /> Approve
                  </button>
                  <button
                    disabled={decide.isPending}
                    onClick={() => decide.mutate({ execId: apr.execution_id, approve: false })}
                    className="inline-flex items-center gap-1 rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-rose-500 disabled:opacity-50"
                  >
                    <XCircle className="h-3.5 w-3.5" /> Reject
                  </button>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}

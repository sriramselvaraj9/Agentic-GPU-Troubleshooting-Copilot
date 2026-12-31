"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FormEvent, useState } from "react";
import { RefreshCw, Search, Trash2, Upload } from "lucide-react";

import { Card, EmptyState, ErrorState, LoadingState, StatusBadge } from "@/components/ui";
import { apiRequest } from "@/lib/api";
import type {
  KnowledgeDocument,
  KnowledgeSearchResponse,
  PaginatedResponse,
} from "@/types/api";

export default function KnowledgePage() {
  const qc = useQueryClient();
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [error, setError] = useState<string | null>(null);

  const docs = useQuery({
    queryKey: ["knowledge", "documents"],
    queryFn: () => apiRequest<PaginatedResponse<KnowledgeDocument>>("/knowledge/documents"),
  });

  const upload = useMutation({
    mutationFn: () => {
      if (!file) throw new Error("Select a file first.");
      const fd = new FormData();
      fd.append("file", file);
      if (title.trim()) fd.append("title", title.trim());
      return apiRequest<KnowledgeDocument>("/knowledge/upload", { method: "POST", body: fd });
    },
    onSuccess: () => {
      setFile(null);
      setTitle("");
      setError(null);
      qc.invalidateQueries({ queryKey: ["knowledge", "documents"] });
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Upload failed."),
  });

  const reindex = useMutation({
    mutationFn: (id: string) =>
      apiRequest<KnowledgeDocument>(`/knowledge/documents/${id}/reindex`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["knowledge", "documents"] }),
    onError: (err) => setError(err instanceof Error ? err.message : "Re-index failed."),
  });

  const remove = useMutation({
    mutationFn: (id: string) =>
      apiRequest(`/knowledge/documents/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["knowledge", "documents"] }),
    onError: (err) => setError(err instanceof Error ? err.message : "Delete failed."),
  });

  const search = useMutation({
    mutationFn: () =>
      apiRequest<KnowledgeSearchResponse>("/knowledge/search", {
        method: "POST",
        body: JSON.stringify({ query: searchQuery, top_k: 5 }),
      }),
  });

  function onUpload(e: FormEvent) {
    e.preventDefault();
    upload.mutate();
  }

  function onSearch(e: FormEvent) {
    e.preventDefault();
    if (searchQuery.trim().length < 2) return;
    search.mutate();
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-100">Knowledge Base (RAG)</h1>
        <p className="text-xs text-slate-400">
          Upload PDF, TXT, Markdown, or JSON runbooks into Qdrant with deduplication and citations.
        </p>
      </div>

      {error && <ErrorState message={error} />}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Upload Document" subtitle="Requires Engineer or Admin role.">
          <form onSubmit={onUpload} className="space-y-3">
            <input
              placeholder="Document title (optional)"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full rounded-lg border border-border bg-canvas px-3 py-2 text-sm"
            />
            <input
              type="file"
              accept=".pdf,.txt,.md,.json"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="block w-full text-xs text-slate-400 file:mr-3 file:rounded-lg file:border-0 file:bg-elevated file:px-3 file:py-1.5 file:text-xs file:text-slate-200"
            />
            <button
              type="submit"
              disabled={!file || upload.isPending}
              className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 px-3 py-2 text-xs font-medium text-slate-950 hover:bg-sky-400 disabled:opacity-50"
            >
              <Upload className="h-3.5 w-3.5" />
              {upload.isPending ? "Indexing..." : "Upload & Index"}
            </button>
          </form>
        </Card>

        <Card title="Semantic Retrieval Tester" subtitle="Inspect cosine scores & evidence sufficiency">
          <form onSubmit={onSearch} className="flex gap-2">
            <input
              required
              minLength={2}
              placeholder="e.g. how to fix CUDA out of memory"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="flex-1 rounded-lg border border-border bg-canvas px-3 py-2 text-sm"
            />
            <button
              type="submit"
              disabled={search.isPending}
              className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-elevated px-3 py-2 text-xs text-slate-100 hover:bg-slate-700"
            >
              <Search className="h-3.5 w-3.5" /> Search
            </button>
          </form>
          {search.isError && <div className="mt-3"><ErrorState message={search.error.message} /></div>}
          {search.data && (
            <div className="mt-3 space-y-2 text-xs">
              <div
                className={`rounded-lg border p-2 ${
                  search.data.evidence_sufficient
                    ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-200"
                    : "border-amber-500/30 bg-amber-500/10 text-amber-200"
                }`}
              >
                {search.data.message}
              </div>
              {search.data.citations.map((c, idx) => (
                <div key={idx} className="rounded-lg border border-border bg-elevated/40 p-2.5">
                  <div className="flex items-center justify-between">
                    <span className="font-medium text-sky-300">{c.title}</span>
                    <span className="font-mono text-slate-400">score {c.score.toFixed(3)}</span>
                  </div>
                  <p className="mt-1 text-slate-300">{c.snippet}</p>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      {docs.isLoading ? (
        <LoadingState label="Loading documents..." />
      ) : docs.isError ? (
        <ErrorState message={docs.error.message} />
      ) : !docs.data?.items.length ? (
        <EmptyState
          title="No documents indexed yet"
          description="Upload a troubleshooting guide or run the seed script to ingest sample docs."
        />
      ) : (
        <Card title={`Indexed Documents (${docs.data.total})`}>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-border text-slate-400">
                <tr>
                  <th className="py-2 pr-4">Title</th>
                  <th className="py-2 pr-4">Type</th>
                  <th className="py-2 pr-4">Chunks</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60">
                {docs.data.items.map((d) => (
                  <tr key={d.id}>
                    <td className="py-2.5 pr-4">
                      <div className="font-medium text-slate-100">{d.title}</div>
                      <div className="text-[11px] text-slate-500">
                        {d.filename}
                        {d.is_sample && " · sample doc"}
                        {d.injection_suspected && " · injection flagged"}
                      </div>
                    </td>
                    <td className="py-2.5 pr-4 font-mono uppercase">{d.content_type}</td>
                    <td className="py-2.5 pr-4 font-mono">{d.chunk_count}</td>
                    <td className="py-2.5 pr-4"><StatusBadge status={d.status} /></td>
                    <td className="py-2.5 text-right">
                      <button
                        onClick={() => reindex.mutate(d.id)}
                        title="Re-index"
                        className="mr-2 rounded border border-border p-1 text-slate-300 hover:bg-elevated"
                      >
                        <RefreshCw className="h-3.5 w-3.5" />
                      </button>
                      <button
                        onClick={() => remove.mutate(d.id)}
                        title="Delete"
                        className="rounded border border-rose-500/30 p-1 text-rose-300 hover:bg-rose-500/10"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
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

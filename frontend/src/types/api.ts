export interface User {
  id: string;
  email: string;
  full_name: string;
  role: "admin" | "engineer" | "viewer" | string;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface GPUResource {
  id: string;
  external_id: string;
  name: string;
  gpu_model: string;
  vram_total_mb: number;
  vram_total_gb: number;
  compute_capability: string | null;
  hourly_cost_usd: number | null;
  status: string;
  provider_type: string;
  is_simulated: boolean;
  metadata_json: Record<string, unknown>;
}

export interface GPUMetric {
  id: string;
  gpu_id: string;
  recorded_at: string;
  utilization_pct: number;
  memory_used_mb: number;
  memory_available_mb: number;
  temperature_c: number;
  power_watts: number | null;
  cpu_utilization_pct: number;
  ram_utilization_pct: number;
  is_simulated: boolean;
}

export interface VRAMEstimate {
  weights_gb: number;
  gradients_gb: number;
  optimizer_gb: number;
  activations_gb: number;
  cuda_overhead_gb: number;
  subtotal_gb: number;
  safety_margin_gb: number;
  total_required_gb: number;
  precision: string;
  optimizer: string;
  training_mode: string;
  safety_margin_pct: number;
  assumptions: string[];
}

export interface GPUFit {
  gpu_id: string;
  gpu_model: string;
  vram_total_gb: number;
  required_gb: number;
  headroom_gb: number;
  estimated_vram_util_pct: number;
  fits: boolean;
  fit_tier: string;
}

export interface Workload {
  id: string;
  project_id: string;
  gpu_id: string | null;
  name: string;
  framework: string;
  model_type: string;
  model_size_params_b: number;
  dataset_size_gb: number;
  batch_size: number;
  sequence_length: number | null;
  epochs: number;
  precision: string;
  optimizer: string;
  training_mode: string;
  num_workers: number;
  gradient_accumulation_steps: number;
  gradient_checkpointing: boolean;
  trainable_fraction: number;
  status: string;
  duration_seconds: number | null;
  config_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface WorkloadAnalysis {
  workload_id: string;
  workload_name: string;
  effective_batch_size: number;
  vram_estimate: VRAMEstimate;
  gpu_compatibility: GPUFit[];
  recommended_gpu_model: string | null;
  config_warnings: string[];
  is_simulated_inventory: boolean;
}

export interface DashboardOverview {
  total_gpus: number;
  available_gpus: number;
  active_workloads: number;
  failed_workloads: number;
  total_workloads: number;
  avg_gpu_utilization_pct: number;
  avg_gpu_memory_utilization_pct: number;
  open_incidents: number;
  pending_approvals: number;
  data_source: string;
  is_simulated: boolean;
  generated_at: string;
}

export interface DashboardMetricPoint {
  recorded_at: string;
  gpu_id: string;
  gpu_model: string;
  utilization_pct: number;
  memory_used_mb: number;
  memory_available_mb: number;
  temperature_c: number;
  power_watts: number | null;
  cpu_utilization_pct: number;
  ram_utilization_pct: number;
  is_simulated: boolean;
}

export interface DashboardMetrics {
  data_source: string;
  is_simulated: boolean;
  points: DashboardMetricPoint[];
}

export interface IncidentLog {
  id: string;
  incident_id: string;
  source: string;
  raw_content: string;
  line_count: number;
  created_at: string;
}

export interface Incident {
  id: string;
  project_id: string;
  workload_id: string | null;
  title: string;
  description: string;
  category: string;
  severity: string;
  status: string;
  root_cause_summary: string | null;
  created_at: string;
  updated_at: string;
  logs?: IncidentLog[];
}

export interface AgentMessage {
  id: string;
  agent_name: string;
  step_order: number;
  role: string;
  content_text: string;
  structured_json: Record<string, unknown>;
  tool_name: string | null;
  latency_ms: number;
  token_usage: number | null;
  created_at: string;
}

export interface ExecutionApproval {
  id: string;
  execution_id: string;
  action_name: string;
  action_params_json: Record<string, unknown>;
  risk_level: string;
  status: string;
  review_comment: string | null;
  reviewed_at: string | null;
  created_at: string;
}

export interface ExecutionHistoryEntry {
  id: string;
  execution_id: string;
  action_name: string;
  validated_args_json: Record<string, unknown>;
  sandbox_mode: string;
  status: string;
  output_summary: string;
  duration_ms: number;
  error_message: string | null;
  created_at: string;
}

export interface Recommendation {
  id: string;
  category: string;
  title: string;
  rationale: string;
  priority: string;
  requires_approval: boolean;
  evidence_json: Array<Record<string, unknown>>;
  citations_json: Array<Record<string, unknown>>;
}

export interface Citation {
  document_id: string;
  title: string;
  filename: string;
  chunk_index: number;
  score: number;
  snippet: string;
  is_sample: boolean;
  injection_suspected?: boolean;
}

export interface AgentExecutionReport {
  workflow_type: string;
  status: string;
  summary: string;
  root_cause: string | null;
  recommended_gpu: string | null;
  vram_estimate: VRAMEstimate | null;
  gpu_compatibility: GPUFit[];
  citations: Citation[];
  recommendations: Array<Record<string, unknown>>;
  approval_required: boolean;
  planned_actions: Array<{
    action_name: string;
    params: Record<string, unknown>;
    risk_level: string;
    requires_approval: boolean;
    rationale: string;
  }>;
  execution_results: Array<{
    action_name: string;
    status: string;
    output_summary: string;
    duration_ms: number;
    error_message: string | null;
  }>;
  data_provenance: Record<string, unknown>;
  errors: string[];
}

export interface AgentExecution {
  id: string;
  thread_id: string;
  workflow_type: string;
  status: string;
  workload_id: string | null;
  incident_id: string | null;
  final_report_json: AgentExecutionReport | null;
  error_message: string | null;
  iterations: number;
  max_iterations: number;
  total_latency_ms: number;
  total_tokens: number | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  messages?: AgentMessage[];
  approvals?: ExecutionApproval[];
  history?: ExecutionHistoryEntry[];
  recommendations?: Recommendation[];
}

export interface KnowledgeDocument {
  id: string;
  title: string;
  filename: string;
  content_type: string;
  file_size_bytes: number;
  chunk_count: number;
  chunk_size: number;
  chunk_overlap: number;
  status: string;
  is_sample: boolean;
  injection_suspected: boolean;
  error_message: string | null;
  created_at: string;
}

export interface KnowledgeSearchResponse {
  query: string;
  citations: Citation[];
  evidence_sufficient: boolean;
  min_score_threshold: number;
  message: string;
  embedding_provider: string;
}

export type ThemeId = "light" | "dark" | "aurora" | "christmas";

export interface UserProfile {
  employee_id: string;
  full_name: string;
  role: "employee" | "hr_admin" | "it_admin" | "admin";
  department_id: string;
  department_name: string;
  work_mode: string;
}

export interface DemoAccount {
  employee_id: string;
  full_name: string;
  role: string;
  job_title: string;
  department_name: string;
  work_mode: string;
}

export interface Citation {
  source: string;
  title: string;
  policy_code: string;
  section: string;
  score: number;
  vector_score?: number;
  fts_score?: number;
}

export interface TimelineStep {
  node: string;
  status: string;
  duration_ms: number;
}

export interface TicketDraft {
  employee_id: string;
  category: string;
  priority: "Low" | "Medium" | "High" | "Urgent";
  sla_hours?: number;
  subject: string;
  description: string;
}

export interface ChatResponse {
  conversation_id: string;
  reply: string;
  blocked: boolean;
  block_category?: string | null;
  block_reason?: string | null;
  intent: string;
  route: string;
  assigned_agent?: string;
  agent_path?: string[];
  language?: string;
  tools_used: string[];
  citations: Citation[];
  redactions: string[];
  pending_confirmation?: TicketDraft | null;
  model_used: string;
  latency_ms: number;
  status: string;
  timeline?: TimelineStep[];
  transcript?: string;
  audio_url?: string | null;
  tts_note?: string | null;
}

export interface ChatMessageItem {
  id?: number;
  role: "user" | "assistant";
  content: string;
  citations?: Citation[];
  tools_used?: string[];
  agent_path?: string[];
  language?: string;
  blocked?: boolean;
  redactions?: string[];
  pending_confirmation?: TicketDraft | null;
  model_used?: string;
  latency_ms?: number;
  timeline?: TimelineStep[];
  audio_url?: string | null;
  feedback?: number | null;
  created_at?: string;
}

export interface TicketItem {
  ticket_id: string;
  employee_id: string;
  category: string;
  priority: "Low" | "Medium" | "High" | "Urgent";
  subject: string;
  description: string;
  status: "Open" | "In Progress" | "Resolved" | "Closed";
  assigned_team: string;
  sla_hours?: number;
  due_at?: string;
  escalated?: boolean;
  escalated_to?: string | null;
  sla_breached?: boolean;
  resolved_at?: string | null;
  created_at: string;
  updated_at?: string;
}

export interface TicketHistoryItem {
  actor_id: string;
  action: string;
  old_status: string | null;
  new_status: string | null;
  notes: string | null;
  created_at: string;
}

export interface TicketCommentItem {
  id: number;
  author_id: string;
  author_role: string;
  comment: string;
  is_internal: boolean;
  created_at: string;
}

export interface PolicyDocument {
  id: string;
  title: string;
  filename: string;
  file_type: string;
  category: string;
  policy_code: string;
  chunk_count: number;
  uploaded_by: string;
  status: string;
  version?: number;
  indexed_at: string;
}

export interface OverviewStats {
  policy_documents: number;
  indexed_chunks: number;
  total_tickets: number;
  open_tickets: number;
  agent_executions: number;
  blocked_security_events: number;
  avg_latency_ms: number;
}

export interface AnalyticsPayload {
  days?: number;
  by_intent: { intent: string; count: number; avg_latency_ms: number }[];
  latency_trend: {
    id: number;
    intent: string;
    route: string;
    latency_ms: number;
    status: string;
    model_used: string;
    created_at: string;
  }[];
  model_performance?: {
    model_used: string;
    count: number;
    avg_latency_ms: number;
    success_count: number;
  }[];
  agent_status?: { status: string; count: number }[];
  tickets_by_category: { category: string; status: string; count: number }[];
  tickets_by_status: { status: string; count: number }[];
  sla_compliance?: { total: number; breached: number; escalated: number };
  security_by_outcome: { outcome: string; count: number }[];
  security_by_severity: { severity: string; count: number }[];
  policies_by_category: { category: string; count: number; chunks: number }[];
  voice_stats: { channel: string; conversations: number }[];
  feedback_summary?: { total: number; positive: number; negative: number };
  rag_metrics: {
    rag_queries: number;
    documents_total: number;
    chunks_total: number;
    avg_retrieval_ms?: number;
    avg_top_score?: number;
    eval_runs?: number;
  };
  recent_activity: {
    id: number;
    event_type: string;
    severity: string;
    outcome: string;
    reason: string;
    created_at: string;
  }[];
}

export interface HealthStatus {
  status: string;
  app: string;
  database: {
    connected: boolean;
    pg_version: string | null;
    pgvector_installed: boolean;
    pgvector_version: string | null;
    error?: string;
  };
  ollama: {
    connected: boolean;
    base_url: string;
    chat_model: string;
    embed_model: string;
    available_models: string[];
  };
  mcp_transport: string;
}

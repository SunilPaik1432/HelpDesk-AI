-- HelpDesk AI: Enterprise Upgrade Schema (Multi-Agent, Persistent Memory, Hybrid FTS, ITSM SLA, Feedback, Rate Limits)

-- 1. PostgreSQL-backed LangGraph Checkpointing
CREATE TABLE IF NOT EXISTS langgraph_checkpoints (
    thread_id VARCHAR(128) NOT NULL,
    checkpoint_ns VARCHAR(128) NOT NULL DEFAULT '',
    checkpoint_id VARCHAR(128) NOT NULL,
    parent_checkpoint_id VARCHAR(128),
    employee_id VARCHAR(32),
    checkpoint_type VARCHAR(64) NOT NULL,
    checkpoint_blob BYTEA NOT NULL,
    metadata_type VARCHAR(64) NOT NULL,
    metadata_blob BYTEA NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id)
);

CREATE INDEX IF NOT EXISTS idx_lg_ckpt_emp ON langgraph_checkpoints(employee_id, created_at DESC);

CREATE TABLE IF NOT EXISTS langgraph_checkpoint_writes (
    thread_id VARCHAR(128) NOT NULL,
    checkpoint_ns VARCHAR(128) NOT NULL DEFAULT '',
    checkpoint_id VARCHAR(128) NOT NULL,
    task_id VARCHAR(128) NOT NULL,
    idx INT NOT NULL,
    channel VARCHAR(128) NOT NULL,
    value_type VARCHAR(64) NOT NULL,
    value_blob BYTEA NOT NULL,
    task_path TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id, task_id, idx)
);

-- 2. Conversations summary, language & employee memory retention settings
ALTER TABLE conversations ADD COLUMN IF NOT EXISTS summary TEXT;
ALTER TABLE conversations ADD COLUMN IF NOT EXISTS language VARCHAR(16) NOT NULL DEFAULT 'en';
ALTER TABLE conversations ADD COLUMN IF NOT EXISTS retention_days INT NOT NULL DEFAULT 90;

CREATE TABLE IF NOT EXISTS employee_memory_settings (
    employee_id VARCHAR(32) PRIMARY KEY REFERENCES employees(employee_id) ON DELETE CASCADE,
    retention_days INT NOT NULL DEFAULT 90 CHECK (retention_days BETWEEN 7 AND 365),
    auto_summarize BOOLEAN NOT NULL DEFAULT TRUE,
    preferred_language VARCHAR(16) NOT NULL DEFAULT 'en',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. Document versioning + PostgreSQL Full-Text Search (tsvector + GIN)
ALTER TABLE policy_documents ADD COLUMN IF NOT EXISTS version INT NOT NULL DEFAULT 1;
ALTER TABLE policy_documents ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT TRUE;

CREATE TABLE IF NOT EXISTS policy_document_versions (
    id SERIAL PRIMARY KEY,
    document_id VARCHAR(64) NOT NULL REFERENCES policy_documents(id) ON DELETE CASCADE,
    version INT NOT NULL,
    checksum VARCHAR(64) NOT NULL,
    chunk_count INT NOT NULL,
    uploaded_by VARCHAR(32) NOT NULL,
    indexed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE document_chunks
    ADD COLUMN IF NOT EXISTS tsv tsvector
    GENERATED ALWAYS AS (to_tsvector('english', COALESCE(section_title, '') || ' ' || COALESCE(content, ''))) STORED;

CREATE INDEX IF NOT EXISTS idx_chunks_tsv ON document_chunks USING GIN (tsv);

-- 4. Enterprise Ticket SLA, Escalation & Comments
ALTER TABLE support_tickets ADD COLUMN IF NOT EXISTS sla_hours INT NOT NULL DEFAULT 24;
ALTER TABLE support_tickets ADD COLUMN IF NOT EXISTS due_at TIMESTAMPTZ;
ALTER TABLE support_tickets ADD COLUMN IF NOT EXISTS escalated BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE support_tickets ADD COLUMN IF NOT EXISTS escalated_to VARCHAR(64);
ALTER TABLE support_tickets ADD COLUMN IF NOT EXISTS resolved_at TIMESTAMPTZ;

UPDATE support_tickets
SET sla_hours = CASE priority
        WHEN 'Urgent' THEN 2
        WHEN 'High' THEN 4
        WHEN 'Medium' THEN 24
        ELSE 48
    END,
    due_at = COALESCE(due_at, created_at + (
        CASE priority
            WHEN 'Urgent' THEN INTERVAL '2 hours'
            WHEN 'High' THEN INTERVAL '4 hours'
            WHEN 'Medium' THEN INTERVAL '24 hours'
            ELSE INTERVAL '48 hours'
        END
    ))
WHERE due_at IS NULL;

CREATE TABLE IF NOT EXISTS ticket_comments (
    id SERIAL PRIMARY KEY,
    ticket_id VARCHAR(32) NOT NULL REFERENCES support_tickets(ticket_id) ON DELETE CASCADE,
    author_id VARCHAR(32) NOT NULL,
    author_role VARCHAR(32) NOT NULL,
    comment TEXT NOT NULL,
    is_internal BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_ticket_comments_tid ON ticket_comments(ticket_id, id ASC);

-- 5. AI Response Quality Feedback & RAG Evaluation Metrics
CREATE TABLE IF NOT EXISTS response_feedback (
    id SERIAL PRIMARY KEY,
    conversation_id VARCHAR(64) NOT NULL REFERENCES conversations(conversation_id) ON DELETE CASCADE,
    message_id INT,
    employee_id VARCHAR(32) NOT NULL,
    rating INT NOT NULL CHECK (rating IN (-1, 1)),
    comment TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS rag_evaluations (
    id SERIAL PRIMARY KEY,
    query TEXT NOT NULL,
    top_score NUMERIC(6,4) NOT NULL DEFAULT 0.0,
    avg_score NUMERIC(6,4) NOT NULL DEFAULT 0.0,
    retrieval_ms INT NOT NULL DEFAULT 0,
    chunks_returned INT NOT NULL DEFAULT 0,
    grounded BOOLEAN NOT NULL DEFAULT FALSE,
    citations_count INT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 6. Agent Execution Trace Metadata
ALTER TABLE agent_execution_logs ADD COLUMN IF NOT EXISTS agent_path JSONB NOT NULL DEFAULT '[]'::jsonb;
ALTER TABLE agent_execution_logs ADD COLUMN IF NOT EXISTS language VARCHAR(16) NOT NULL DEFAULT 'en';

-- 7. Persistent Rate Limiting
CREATE TABLE IF NOT EXISTS rate_limit_entries (
    rate_key VARCHAR(160) PRIMARY KEY,
    window_start TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    request_count INT NOT NULL DEFAULT 1
);

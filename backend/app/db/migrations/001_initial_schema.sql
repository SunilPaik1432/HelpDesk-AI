-- HelpDesk AI: Initial PostgreSQL + pgvector Schema

CREATE EXTENSION IF NOT EXISTS vector;

-- 1. Departments
CREATE TABLE IF NOT EXISTS departments (
    id VARCHAR(32) PRIMARY KEY,
    code VARCHAR(32) UNIQUE NOT NULL,
    name VARCHAR(120) NOT NULL,
    cost_center VARCHAR(32) NOT NULL,
    location VARCHAR(120) NOT NULL,
    head_name VARCHAR(120) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Employees & User Roles
CREATE TABLE IF NOT EXISTS employees (
    employee_id VARCHAR(32) PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(180) UNIQUE NOT NULL,
    phone VARCHAR(40) NOT NULL,
    department_id VARCHAR(32) NOT NULL REFERENCES departments(id),
    role VARCHAR(32) NOT NULL CHECK (role IN ('employee', 'hr_admin', 'it_admin', 'admin')),
    job_title VARCHAR(120) NOT NULL,
    manager_id VARCHAR(32) NULL,
    work_mode VARCHAR(32) NOT NULL CHECK (work_mode IN ('hybrid', 'remote', 'onsite')),
    location VARCHAR(120) NOT NULL,
    hire_date DATE NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'active',
    demo_pin_hash VARCHAR(128) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. Leave Balances
CREATE TABLE IF NOT EXISTS leave_balances (
    id SERIAL PRIMARY KEY,
    employee_id VARCHAR(32) NOT NULL REFERENCES employees(employee_id) ON DELETE CASCADE,
    leave_year INT NOT NULL,
    annual_total NUMERIC(5,2) NOT NULL DEFAULT 22.0,
    annual_used NUMERIC(5,2) NOT NULL DEFAULT 0.0,
    annual_pending NUMERIC(5,2) NOT NULL DEFAULT 0.0,
    sick_total NUMERIC(5,2) NOT NULL DEFAULT 12.0,
    sick_used NUMERIC(5,2) NOT NULL DEFAULT 0.0,
    carryover_days NUMERIC(5,2) NOT NULL DEFAULT 0.0,
    wfh_allowance_days INT NOT NULL DEFAULT 10,
    wfh_used_days INT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (employee_id, leave_year)
);

-- 4. IT Assets
CREATE TABLE IF NOT EXISTS it_assets (
    asset_id VARCHAR(32) PRIMARY KEY,
    employee_id VARCHAR(32) NOT NULL REFERENCES employees(employee_id) ON DELETE CASCADE,
    asset_type VARCHAR(64) NOT NULL,
    model VARCHAR(150) NOT NULL,
    serial_number VARCHAR(64) UNIQUE NOT NULL,
    os_version VARCHAR(80) NOT NULL,
    assigned_date DATE NOT NULL,
    warranty_expiry DATE NOT NULL,
    refresh_eligible_date DATE NOT NULL,
    status VARCHAR(32) NOT NULL CHECK (status IN ('assigned', 'loaner', 'maintenance', 'retired')),
    disk_encrypted BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 5. Support Tickets
CREATE TABLE IF NOT EXISTS support_tickets (
    ticket_id VARCHAR(32) PRIMARY KEY,
    employee_id VARCHAR(32) NOT NULL REFERENCES employees(employee_id) ON DELETE CASCADE,
    category VARCHAR(64) NOT NULL,
    priority VARCHAR(16) NOT NULL CHECK (priority IN ('Low', 'Medium', 'High', 'Urgent')),
    subject VARCHAR(200) NOT NULL,
    description TEXT NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'Open' CHECK (status IN ('Open', 'In Progress', 'Resolved', 'Closed')),
    assigned_team VARCHAR(64) NOT NULL,
    idempotency_key VARCHAR(128) UNIQUE,
    content_hash VARCHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_tickets_employee ON support_tickets(employee_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_tickets_content_hash ON support_tickets(employee_id, content_hash, created_at DESC);

-- 6. Ticket History
CREATE TABLE IF NOT EXISTS ticket_history (
    id SERIAL PRIMARY KEY,
    ticket_id VARCHAR(32) NOT NULL REFERENCES support_tickets(ticket_id) ON DELETE CASCADE,
    actor_id VARCHAR(32) NOT NULL,
    action VARCHAR(64) NOT NULL,
    old_status VARCHAR(32),
    new_status VARCHAR(32),
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 7. Policy Documents
CREATE TABLE IF NOT EXISTS policy_documents (
    id VARCHAR(64) PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    filename VARCHAR(255) NOT NULL,
    file_type VARCHAR(16) NOT NULL,
    category VARCHAR(32) NOT NULL,
    policy_code VARCHAR(32) NOT NULL,
    checksum VARCHAR(64) NOT NULL,
    chunk_count INT NOT NULL DEFAULT 0,
    uploaded_by VARCHAR(32) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'indexed',
    indexed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 8. Document Chunks with pgvector
CREATE TABLE IF NOT EXISTS document_chunks (
    id SERIAL PRIMARY KEY,
    document_id VARCHAR(64) NOT NULL REFERENCES policy_documents(id) ON DELETE CASCADE,
    chunk_index INT NOT NULL,
    section_title VARCHAR(200) NOT NULL,
    content TEXT NOT NULL,
    token_estimate INT NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    embedding vector(768) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (document_id, chunk_index)
);

CREATE INDEX IF NOT EXISTS idx_chunks_document ON document_chunks(document_id);
CREATE INDEX IF NOT EXISTS idx_chunks_embedding_hnsw ON document_chunks USING hnsw (embedding vector_cosine_ops);

-- 9. Conversations
CREATE TABLE IF NOT EXISTS conversations (
    conversation_id VARCHAR(64) PRIMARY KEY,
    employee_id VARCHAR(32) NOT NULL REFERENCES employees(employee_id) ON DELETE CASCADE,
    title VARCHAR(200) NOT NULL,
    channel VARCHAR(16) NOT NULL DEFAULT 'text' CHECK (channel IN ('text', 'voice')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 10. Conversation Messages
CREATE TABLE IF NOT EXISTS conversation_messages (
    id SERIAL PRIMARY KEY,
    conversation_id VARCHAR(64) NOT NULL REFERENCES conversations(conversation_id) ON DELETE CASCADE,
    employee_id VARCHAR(32) NOT NULL,
    role VARCHAR(16) NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    citations JSONB NOT NULL DEFAULT '[]'::jsonb,
    tools_used JSONB NOT NULL DEFAULT '[]'::jsonb,
    model_provider VARCHAR(32),
    model_name VARCHAR(64),
    latency_ms INT DEFAULT 0,
    blocked BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_conv_messages_conv ON conversation_messages(conversation_id, id ASC);

-- 11. Agent Execution Logs
CREATE TABLE IF NOT EXISTS agent_execution_logs (
    id SERIAL PRIMARY KEY,
    conversation_id VARCHAR(64),
    employee_id VARCHAR(32) NOT NULL,
    user_role VARCHAR(32) NOT NULL,
    intent VARCHAR(64) NOT NULL,
    route VARCHAR(64) NOT NULL,
    tools_invoked JSONB NOT NULL DEFAULT '[]'::jsonb,
    step_count INT NOT NULL DEFAULT 0,
    latency_ms INT NOT NULL DEFAULT 0,
    status VARCHAR(32) NOT NULL,
    error_message TEXT,
    model_used VARCHAR(80),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 12. Security Audit Logs
CREATE TABLE IF NOT EXISTS security_audit_logs (
    id SERIAL PRIMARY KEY,
    event_type VARCHAR(64) NOT NULL,
    severity VARCHAR(16) NOT NULL CHECK (severity IN ('INFO', 'WARNING', 'HIGH', 'CRITICAL')),
    employee_id VARCHAR(32),
    actor_role VARCHAR(32),
    resource VARCHAR(128),
    action VARCHAR(64) NOT NULL,
    outcome VARCHAR(32) NOT NULL CHECK (outcome IN ('ALLOWED', 'BLOCKED', 'REDACTED', 'ERROR')),
    reason TEXT NOT NULL,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_audit_created ON security_audit_logs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_agent_logs_created ON agent_execution_logs(created_at DESC);

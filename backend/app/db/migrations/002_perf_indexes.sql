-- Performance indexes for HelpDesk AI dashboard, audit logs, and multi-turn history

CREATE INDEX IF NOT EXISTS idx_agent_logs_emp_created
    ON agent_execution_logs (employee_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_audit_emp_outcome_created
    ON security_audit_logs (employee_id, outcome, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_conversations_emp_updated
    ON conversations (employee_id, updated_at DESC);

CREATE INDEX IF NOT EXISTS idx_tickets_status_created
    ON support_tickets (status, created_at DESC);

"use client";

import React, { useEffect, useState } from "react";
import {
  Laptop,
  Calendar,
  Ticket,
  BookOpen,
  Upload,
  Search,
  CheckCircle2,
  History,
  AlertTriangle,
  MessageSquarePlus,
  Columns3,
  Table2,
  Eye,
  X,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import type {
  PolicyDocument,
  TicketCommentItem,
  TicketHistoryItem,
  TicketItem,
  UserProfile,
} from "@/lib/types";

export function EmployeeAndLeavePanel({ token, user }: { token: string; user: UserProfile }) {
  const [profile, setProfile] = useState<Record<string, string> | null>(null);
  const [leave, setLeave] = useState<Record<string, number | string> | null>(null);
  const [department, setDepartment] = useState<Record<string, string> | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setError(null);
    Promise.all([
      apiFetch<{ profile: Record<string, string> }>("/api/employee/profile", {}, token),
      apiFetch<{ leave_balance: Record<string, number | string> }>("/api/employee/leave-balance", {}, token),
      apiFetch<{ department: Record<string, string> }>("/api/employee/department", {}, token),
    ])
      .then(([p, l, d]) => {
        setProfile(p.profile);
        setLeave(l.leave_balance);
        setDepartment(d.department);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load employee data."));
  }, [token, user.employee_id]);

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-xl border border-red-200 dark:border-red-900 bg-red-500/10 p-4 text-sm text-red-600 dark:text-red-300">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-3xl glass-panel p-6 space-y-4">
          <h2 className="font-semibold text-base">Employee Profile (MCP: get_employee_profile)</h2>
          {profile ? (
            <dl className="grid grid-cols-2 gap-3 text-sm">
              <div><dt className="text-xs text-slate-500">Employee ID</dt><dd className="font-mono font-semibold">{profile.employee_id}</dd></div>
              <div><dt className="text-xs text-slate-500">Full Name</dt><dd className="font-semibold">{profile.full_name}</dd></div>
              <div><dt className="text-xs text-slate-500">Job Title</dt><dd>{profile.job_title}</dd></div>
              <div><dt className="text-xs text-slate-500">Role</dt><dd className="uppercase text-xs font-semibold">{profile.role}</dd></div>
              <div><dt className="text-xs text-slate-500">Work Mode / Location</dt><dd>{profile.work_mode} / {profile.location}</dd></div>
              <div><dt className="text-xs text-slate-500">Hire Date</dt><dd>{profile.hire_date}</dd></div>
              <div><dt className="text-xs text-slate-500">Email</dt><dd className="truncate">{profile.email}</dd></div>
              <div><dt className="text-xs text-slate-500">Status</dt><dd className="text-emerald-600 font-medium">{profile.status}</dd></div>
            </dl>
          ) : (
            <div className="h-32 rounded-2xl skeleton" />
          )}
        </div>

        <div className="rounded-3xl glass-panel p-6 space-y-4">
          <h2 className="font-semibold text-base">Department Info (MCP: get_employee_department)</h2>
          {department ? (
            <dl className="grid grid-cols-2 gap-3 text-sm">
              <div><dt className="text-xs text-slate-500">Department Name</dt><dd className="font-semibold">{department.department_name}</dd></div>
              <div><dt className="text-xs text-slate-500">Code</dt><dd className="font-mono">{department.department_code}</dd></div>
              <div><dt className="text-xs text-slate-500">Cost Center</dt><dd className="font-mono">{department.cost_center}</dd></div>
              <div><dt className="text-xs text-slate-500">Department Head</dt><dd>{department.head_name}</dd></div>
              <div className="col-span-2"><dt className="text-xs text-slate-500">Primary Hub</dt><dd>{department.location}</dd></div>
            </dl>
          ) : (
            <div className="h-32 rounded-2xl skeleton" />
          )}
        </div>
      </div>

      <div className="rounded-3xl glass-panel p-6 space-y-4">
        <div className="flex items-center gap-2">
          <Calendar className="w-5 h-5 text-blue-600" />
          <h2 className="font-semibold text-base">Leave Balance 2026 (MCP: get_leave_balance)</h2>
        </div>
        {leave ? (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="rounded-2xl border border-slate-200/70 dark:border-slate-800 p-4 space-y-2">
              <p className="text-xs text-slate-500 uppercase font-semibold">Annual Leave</p>
              <p className="text-2xl font-bold">{leave.annual_remaining} days left</p>
              <p className="text-xs text-slate-500">
                Used: {leave.annual_used} / {leave.annual_total} &bull; Pending: {leave.annual_pending} &bull; Carryover: {leave.carryover_days}
              </p>
            </div>
            <div className="rounded-2xl border border-slate-200/70 dark:border-slate-800 p-4 space-y-2">
              <p className="text-xs text-slate-500 uppercase font-semibold">Sick Leave</p>
              <p className="text-2xl font-bold">{leave.sick_remaining} days left</p>
              <p className="text-xs text-slate-500">Used: {leave.sick_used} / {leave.sick_total}</p>
            </div>
            <div className="rounded-2xl border border-slate-200/70 dark:border-slate-800 p-4 space-y-2">
              <p className="text-xs text-slate-500 uppercase font-semibold">Temp Remote / WFH Quota</p>
              <p className="text-2xl font-bold">{leave.wfh_remaining_days} days left</p>
              <p className="text-xs text-slate-500">Used: {leave.wfh_used_days} / {leave.wfh_allowance_days} quarterly days</p>
            </div>
          </div>
        ) : (
          <div className="h-24 rounded-2xl skeleton" />
        )}
      </div>
    </div>
  );
}

export function AssetsPanel({ token }: { token: string }) {
  const [assets, setAssets] = useState<Record<string, string | boolean>[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<{ assets: Record<string, string | boolean>[] }>("/api/employee/assets", {}, token)
      .then((res) => setAssets(res.assets || []))
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load assets."));
  }, [token]);

  return (
    <div className="rounded-3xl glass-panel p-6 space-y-4">
      <div className="flex items-center gap-2">
        <Laptop className="w-5 h-5 text-blue-600" />
        <h2 className="font-semibold text-base">Assigned IT Assets (MCP: get_assigned_it_assets)</h2>
      </div>
      {error && <p className="text-sm text-red-600">{error}</p>}
      <div className="overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="text-xs uppercase text-slate-500 border-b border-slate-200/70 dark:border-slate-800">
            <tr>
              <th className="py-2.5 pr-4">Asset ID</th>
              <th className="py-2.5 pr-4">Type</th>
              <th className="py-2.5 pr-4">Model</th>
              <th className="py-2.5 pr-4">Serial</th>
              <th className="py-2.5 pr-4">OS / Firmware</th>
              <th className="py-2.5 pr-4">Encrypted</th>
              <th className="py-2.5 pr-4">Refresh Eligible</th>
              <th className="py-2.5">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200/40 dark:divide-slate-800">
            {assets.map((a) => (
              <tr key={String(a.asset_id)}>
                <td className="py-3 pr-4 font-mono text-xs font-semibold">{String(a.asset_id)}</td>
                <td className="py-3 pr-4">{String(a.asset_type)}</td>
                <td className="py-3 pr-4 font-medium">{String(a.model)}</td>
                <td className="py-3 pr-4 font-mono text-xs">{String(a.serial_number)}</td>
                <td className="py-3 pr-4 text-xs">{String(a.os_version)}</td>
                <td className="py-3 pr-4">{a.disk_encrypted ? "Yes" : "N/A"}</td>
                <td className="py-3 pr-4 text-xs">{String(a.refresh_eligible_date)}</td>
                <td className="py-3">
                  <span className="px-2 py-0.5 rounded-full text-xs bg-emerald-500/15 text-emerald-700 dark:text-emerald-300">
                    {String(a.status)}
                  </span>
                </td>
              </tr>
            ))}
            {assets.length === 0 && (
              <tr>
                <td colSpan={8} className="py-4 text-slate-500">No assets assigned.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

const KANBAN_COLS: TicketItem["status"][] = ["Open", "In Progress", "Resolved", "Closed"];

export function TicketsPanel({
  token,
  user,
  onDataChanged,
}: {
  token: string;
  user: UserProfile;
  onDataChanged: () => void;
}) {
  const [tickets, setTickets] = useState<TicketItem[]>([]);
  const [viewMode, setViewMode] = useState<"kanban" | "table">("kanban");
  const [searchQ, setSearchQ] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [priorityFilter, setPriorityFilter] = useState("all");
  const [selectedDetail, setSelectedDetail] = useState<{
    ticket: TicketItem;
    history: TicketHistoryItem[];
    comments: TicketCommentItem[];
  } | null>(null);
  const [newComment, setNewComment] = useState("");
  const [category, setCategory] = useState("Network / VPN");
  const [priority, setPriority] = useState<"Low" | "Medium" | "High" | "Urgent">("Medium");
  const [subject, setSubject] = useState("");
  const [description, setDescription] = useState("");
  const [confirmStep, setConfirmStep] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const isAdmin = user.role !== "employee";

  function loadTickets() {
    const params = new URLSearchParams({
      all_tickets: String(isAdmin),
      status: statusFilter,
      priority: priorityFilter,
    });
    if (searchQ.trim()) params.set("q", searchQ.trim());
    apiFetch<{ tickets: TicketItem[] }>(`/api/tickets?${params.toString()}`, {}, token)
      .then((res) => setTickets(res.tickets || []))
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load tickets."));
  }

  useEffect(() => {
    loadTickets();
  }, [token, isAdmin, statusFilter, priorityFilter]);

  async function submitTicket() {
    setSubmitting(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiFetch<{ ticket: TicketItem; duplicate_prevented?: boolean; message?: string }>(
        "/api/tickets",
        {
          method: "POST",
          body: JSON.stringify({ category, priority, subject, description, confirmed: true }),
        },
        token,
      );
      setNotice(
        res.duplicate_prevented
          ? res.message || `Duplicate prevented: ${res.ticket.ticket_id}`
          : `Created ticket ${res.ticket.ticket_id} (${res.ticket.assigned_team})`,
      );
      setSubject("");
      setDescription("");
      setConfirmStep(false);
      loadTickets();
      onDataChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ticket creation failed.");
    } finally {
      setSubmitting(false);
    }
  }

  async function inspectTicket(ticketId: string) {
    try {
      const res = await apiFetch<{
        ticket: TicketItem;
        history: TicketHistoryItem[];
        comments: TicketCommentItem[];
      }>(`/api/tickets/${ticketId}`, {}, token);
      setSelectedDetail(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not fetch ticket history.");
    }
  }

  async function updateTicket(ticketId: string, body: Record<string, unknown>) {
    try {
      await apiFetch(`/api/tickets/${ticketId}`, { method: "PATCH", body: JSON.stringify(body) }, token);
      loadTickets();
      inspectTicket(ticketId);
      onDataChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to update ticket.");
    }
  }

  async function postComment(ticketId: string) {
    if (!newComment.trim()) return;
    try {
      await apiFetch(
        `/api/tickets/${ticketId}/comments`,
        { method: "POST", body: JSON.stringify({ comment: newComment.trim(), is_internal: false }) },
        token,
      );
      setNewComment("");
      inspectTicket(ticketId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add comment.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="rounded-3xl glass-panel p-6 space-y-4">
        <div className="flex items-center gap-2">
          <Ticket className="w-5 h-5 text-blue-600" />
          <h2 className="font-semibold text-base">Create Support Ticket (MCP: create_ticket)</h2>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-500 mb-1">Category</label>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full rounded-xl border border-slate-300/70 dark:border-slate-700 bg-white/70 dark:bg-slate-950/70 px-3 py-2 text-sm"
            >
              <option>Network / VPN</option>
              <option>Access / Password</option>
              <option>Hardware / Laptop</option>
              <option>Software Request</option>
              <option>HR / Leave</option>
              <option>HR / Benefits</option>
              <option>Security Incident</option>
              <option>General Support</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-500 mb-1">Priority (SLA)</label>
            <select
              value={priority}
              onChange={(e) => setPriority(e.target.value as "Low" | "Medium" | "High" | "Urgent")}
              className="w-full rounded-xl border border-slate-300/70 dark:border-slate-700 bg-white/70 dark:bg-slate-950/70 px-3 py-2 text-sm"
            >
              <option value="Low">Low (48h SLA)</option>
              <option value="Medium">Medium (24h SLA)</option>
              <option value="High">High (4h SLA)</option>
              <option value="Urgent">Urgent (2h SLA)</option>
            </select>
          </div>
          <div className="md:col-span-2">
            <label className="block text-xs font-semibold text-slate-500 mb-1">Subject</label>
            <input
              type="text"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              placeholder="Brief summary of the issue"
              className="w-full rounded-xl border border-slate-300/70 dark:border-slate-700 bg-white/70 dark:bg-slate-950/70 px-3 py-2 text-sm"
            />
          </div>
          <div className="md:col-span-2">
            <label className="block text-xs font-semibold text-slate-500 mb-1">Description</label>
            <textarea
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Detailed steps, error message, or request justification"
              className="w-full rounded-xl border border-slate-300/70 dark:border-slate-700 bg-white/70 dark:bg-slate-950/70 px-3 py-2 text-sm"
            />
          </div>
        </div>

        {!confirmStep ? (
          <button
            type="button"
            disabled={subject.trim().length < 4 || description.trim().length < 8}
            onClick={() => setConfirmStep(true)}
            className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-sm font-medium"
          >
            Review Ticket Before Submission
          </button>
        ) : (
          <div className="rounded-2xl border border-amber-400/60 bg-amber-500/10 p-4 space-y-3">
            <p className="text-sm font-medium">
              Confirm creating <strong>{priority}</strong> ticket under <strong>{category}</strong> for{" "}
              <strong>{user.employee_id}</strong>?
            </p>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={submitting}
                onClick={submitTicket}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-medium"
              >
                <CheckCircle2 className="w-4 h-4" />
                {submitting ? "Submitting..." : "Confirm & Submit Ticket"}
              </button>
              <button
                type="button"
                onClick={() => setConfirmStep(false)}
                className="px-4 py-2 rounded-xl bg-slate-200 dark:bg-slate-800 text-xs font-medium"
              >
                Edit Draft
              </button>
            </div>
          </div>
        )}

        {notice && (
          <div className="rounded-xl bg-emerald-500/10 border border-emerald-400/50 p-3 text-xs text-emerald-700 dark:text-emerald-300">
            {notice}
          </div>
        )}
        {error && (
          <div className="rounded-xl bg-red-500/10 border border-red-400/50 p-3 text-xs text-red-600 dark:text-red-300">
            {error}
          </div>
        )}
      </div>

      <div className="rounded-3xl glass-panel p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="font-semibold text-base">
            {isAdmin ? "Enterprise ITSM Queue" : `Support Tickets (${user.employee_id})`}
          </h3>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <input
              type="text"
              value={searchQ}
              onChange={(e) => setSearchQ(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && loadTickets()}
              placeholder="Search ID or subject..."
              className="rounded-xl border border-slate-300/70 dark:border-slate-700 bg-white/70 dark:bg-slate-950/70 px-3 py-1.5"
            />
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-xl glass-panel px-2.5 py-1.5"
            >
              <option value="all">All Status</option>
              {KANBAN_COLS.map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
            <select
              value={priorityFilter}
              onChange={(e) => setPriorityFilter(e.target.value)}
              className="rounded-xl glass-panel px-2.5 py-1.5"
            >
              <option value="all">All Priority</option>
              <option value="Urgent">Urgent</option>
              <option value="High">High</option>
              <option value="Medium">Medium</option>
              <option value="Low">Low</option>
            </select>
            <div className="inline-flex rounded-xl glass-panel p-0.5">
              <button
                type="button"
                onClick={() => setViewMode("kanban")}
                className={`px-2.5 py-1 rounded-lg inline-flex items-center gap-1 ${viewMode === "kanban" ? "bg-blue-600 text-white" : ""}`}
              >
                <Columns3 className="w-3.5 h-3.5" />
                Kanban
              </button>
              <button
                type="button"
                onClick={() => setViewMode("table")}
                className={`px-2.5 py-1 rounded-lg inline-flex items-center gap-1 ${viewMode === "table" ? "bg-blue-600 text-white" : ""}`}
              >
                <Table2 className="w-3.5 h-3.5" />
                Table
              </button>
            </div>
          </div>
        </div>

        {viewMode === "kanban" ? (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
            {KANBAN_COLS.map((col) => {
              const colTickets = tickets.filter((t) => t.status === col);
              return (
                <div key={col} className="rounded-2xl bg-slate-500/5 border border-slate-200/60 dark:border-slate-800 p-3 space-y-2.5">
                  <div className="flex items-center justify-between text-xs font-semibold">
                    <span>{col}</span>
                    <span className="px-2 py-0.5 rounded-full bg-slate-500/15">{colTickets.length}</span>
                  </div>
                  <div className="space-y-2">
                    {colTickets.map((t) => (
                      <button
                        key={t.ticket_id}
                        type="button"
                        onClick={() => inspectTicket(t.ticket_id)}
                        className="w-full text-left rounded-xl glass-panel p-3 space-y-1.5 hover:border-blue-500/60 hover:-translate-y-0.5 transition-all"
                      >
                        <div className="flex items-center justify-between text-[11px]">
                          <span className="font-mono font-bold">{t.ticket_id}</span>
                          <span className="px-2 py-0.5 rounded-full bg-blue-500/15 text-blue-600 dark:text-cyan-300 font-semibold">
                            {t.priority}
                          </span>
                        </div>
                        <p className="text-xs font-medium line-clamp-2">{t.subject}</p>
                        <div className="flex flex-wrap items-center gap-1.5 text-[10px] text-slate-500">
                          <span>{t.assigned_team}</span>
                          {t.sla_hours && <span>&bull; {t.sla_hours}h SLA</span>}
                          {t.escalated && (
                            <span className="px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-600 dark:text-amber-300 font-semibold">
                              Escalated
                            </span>
                          )}
                          {t.sla_breached && (
                            <span className="px-1.5 py-0.5 rounded bg-rose-500/20 text-rose-600 dark:text-rose-300 font-semibold">
                              SLA Breached
                            </span>
                          )}
                        </div>
                      </button>
                    ))}
                    {colTickets.length === 0 && <p className="text-[11px] text-slate-400 py-3 text-center">Empty</p>}
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200/70 dark:border-slate-800">
                <tr>
                  <th className="py-2 pr-3">Ticket ID</th>
                  <th className="py-2 pr-3">Employee</th>
                  <th className="py-2 pr-3">Category</th>
                  <th className="py-2 pr-3">Priority / SLA</th>
                  <th className="py-2 pr-3">Subject</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2">Inspect</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200/40 dark:divide-slate-800">
                {tickets.map((t) => (
                  <tr key={t.ticket_id}>
                    <td className="py-3 pr-3 font-mono text-xs font-semibold">{t.ticket_id}</td>
                    <td className="py-3 pr-3 font-mono text-xs">{t.employee_id}</td>
                    <td className="py-3 pr-3 text-xs">{t.category}</td>
                    <td className="py-3 pr-3 text-xs font-semibold">{t.priority} ({t.sla_hours || 24}h)</td>
                    <td className="py-3 pr-3">{t.subject}</td>
                    <td className="py-3 pr-3">
                      <span className="px-2 py-0.5 rounded-full text-xs bg-blue-500/15 text-blue-600 dark:text-cyan-300">
                        {t.status}
                      </span>
                    </td>
                    <td className="py-3">
                      <button
                        type="button"
                        onClick={() => inspectTicket(t.ticket_id)}
                        className="inline-flex items-center gap-1 text-xs text-blue-600 dark:text-cyan-300 hover:underline"
                      >
                        <History className="w-3.5 h-3.5" />
                        Details
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {selectedDetail && (
          <div className="rounded-2xl border border-slate-300/60 dark:border-slate-700 bg-slate-950/5 dark:bg-slate-950/60 p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h4 className="font-semibold text-sm">
                  {selectedDetail.ticket.ticket_id} &mdash; {selectedDetail.ticket.subject}
                </h4>
                <p className="text-xs text-slate-500">
                  Team: {selectedDetail.ticket.assigned_team} &bull; SLA: {selectedDetail.ticket.sla_hours || 24}h &bull; Due:{" "}
                  {selectedDetail.ticket.due_at || "N/A"}
                </p>
              </div>
              <div className="flex items-center gap-2">
                {!selectedDetail.ticket.escalated && (
                  <button
                    type="button"
                    onClick={() =>
                      updateTicket(selectedDetail.ticket.ticket_id, {
                        escalated: true,
                        escalated_to: "Senior Escalation Lead",
                        note: `Escalated by ${user.employee_id}`,
                      })
                    }
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-amber-600 hover:bg-amber-700 text-white text-xs font-medium"
                  >
                    <AlertTriangle className="w-3.5 h-3.5" />
                    Escalate to Human
                  </button>
                )}
                {isAdmin && (
                  <select
                    aria-label="Update ticket status"
                    value={selectedDetail.ticket.status}
                    onChange={(e) => updateTicket(selectedDetail.ticket.ticket_id, { status: e.target.value })}
                    className="text-xs rounded-xl glass-panel px-2.5 py-1.5"
                  >
                    {KANBAN_COLS.map((s) => (
                      <option key={s} value={s}>{s}</option>
                    ))}
                  </select>
                )}
                <button
                  type="button"
                  onClick={() => setSelectedDetail(null)}
                  className="text-xs text-slate-500 hover:underline px-2"
                >
                  Close
                </button>
              </div>
            </div>

            <p className="text-xs text-slate-600 dark:text-slate-300">{selectedDetail.ticket.description}</p>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2 border-t border-slate-200/60 dark:border-slate-800">
              <div className="space-y-2">
                <p className="text-xs font-semibold">Lifecycle Audit History</p>
                <ul className="space-y-1 text-xs">
                  {selectedDetail.history.map((h, i) => (
                    <li key={i} className="text-slate-600 dark:text-slate-400">
                      <strong>{h.action}</strong> by {h.actor_id} ({h.new_status}) &mdash; {h.notes}
                    </li>
                  ))}
                </ul>
              </div>
              <div className="space-y-2">
                <p className="text-xs font-semibold">Comments ({selectedDetail.comments.length})</p>
                <div className="space-y-1.5 max-h-32 overflow-y-auto">
                  {selectedDetail.comments.map((c) => (
                    <div key={c.id} className="text-xs p-2 rounded-xl bg-white/60 dark:bg-slate-900 border border-slate-200/60 dark:border-slate-800">
                      <span className="font-semibold">{c.author_id}</span> ({c.author_role}): {c.comment}
                    </div>
                  ))}
                </div>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={newComment}
                    onChange={(e) => setNewComment(e.target.value)}
                    placeholder="Add a comment..."
                    className="flex-1 rounded-xl border border-slate-300/70 dark:border-slate-700 bg-white/70 dark:bg-slate-950/70 px-3 py-1.5 text-xs"
                  />
                  <button
                    type="button"
                    onClick={() => postComment(selectedDetail.ticket.ticket_id)}
                    className="px-3 py-1.5 rounded-xl bg-blue-600 text-white text-xs font-medium inline-flex items-center gap-1"
                  >
                    <MessageSquarePlus className="w-3.5 h-3.5" />
                    Post
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export function KnowledgeBasePanel({
  token,
  user,
  onDataChanged,
}: {
  token: string;
  user: UserProfile;
  onDataChanged: () => void;
}) {
  const [docs, setDocs] = useState<PolicyDocument[]>([]);
  const [query, setQuery] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [fileTypeFilter, setFileTypeFilter] = useState("all");
  const [searchHits, setSearchHits] = useState<Record<string, string | number>[]>([]);
  const [previewDoc, setPreviewDoc] = useState<{
    document: PolicyDocument;
    chunks: { chunk_index: number; section_title: string; content: string }[];
    versions: { version: number; checksum: string; chunk_count: number; indexed_at: string }[];
  } | null>(null);
  const [ragSummary, setRagSummary] = useState<{
    total_searches: number;
    avg_retrieval_ms: number;
    avg_top_score: number;
    grounded_count: number;
  } | null>(null);
  const [uploadStatus, setUploadStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  function loadDocsAndEvals() {
    apiFetch<{ documents: PolicyDocument[] }>("/api/knowledge/documents", {}, token)
      .then((res) => setDocs(res.documents || []))
      .catch(() => {});
    apiFetch<{ summary: typeof ragSummary }>("/api/knowledge/evaluations", {}, token)
      .then((res) => setRagSummary(res.summary))
      .catch(() => {});
  }

  useEffect(() => {
    loadDocsAndEvals();
  }, [token]);

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;
    setError(null);
    try {
      const params = new URLSearchParams({ q: query.trim(), top_k: "4" });
      if (categoryFilter !== "all") params.set("category", categoryFilter);
      if (fileTypeFilter !== "all") params.set("file_type", fileTypeFilter);
      const res = await apiFetch<{ chunks: Record<string, string | number>[] }>(
        `/api/knowledge/search?${params.toString()}`,
        {},
        token,
      );
      setSearchHits(res.chunks || []);
      loadDocsAndEvals();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search failed.");
    }
  }

  async function handleUpload(file: File) {
    setError(null);
    setUploadStatus("Uploading, checking duplicates, and indexing into pgvector...");
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await apiFetch<{ indexed: { filename: string; chunk_count: number; status: string; version?: number } }>(
        "/api/knowledge/upload",
        { method: "POST", body: fd },
        token,
      );
      const info = res.indexed;
      setUploadStatus(
        info.status === "duplicate_detected"
          ? `Duplicate detected: identical content already indexed in ${info.filename} (v${info.version}).`
          : `Indexed ${info.filename} v${info.version || 1} (${info.chunk_count} chunks).`,
      );
      loadDocsAndEvals();
      onDataChanged();
    } catch (err) {
      setUploadStatus(null);
      setError(err instanceof Error ? err.message : "Upload failed.");
    }
  }

  async function openPreview(docId: string) {
    try {
      const res = await apiFetch<typeof previewDoc>(`/api/knowledge/documents/${docId}/preview`, {}, token);
      setPreviewDoc(res);
    } catch {
      // ignore
    }
  }

  return (
    <div className="space-y-6">
      <div className="rounded-3xl glass-panel p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <BookOpen className="w-5 h-5 text-blue-600" />
            <h2 className="font-semibold text-base">Hybrid RAG Knowledge Base (pgvector + PostgreSQL FTS)</h2>
          </div>

          {user.role !== "employee" && (
            <label className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium cursor-pointer">
              <Upload className="w-4 h-4" />
              Upload PDF / DOCX / TXT Policy
              <input
                type="file"
                accept=".pdf,.docx,.txt"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) handleUpload(f);
                }}
              />
            </label>
          )}
        </div>

        <form onSubmit={handleSearch} className="flex flex-wrap gap-2">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Hybrid vector + full-text policy search..."
            className="flex-1 min-w-[220px] rounded-xl border border-slate-300/70 dark:border-slate-700 bg-white/70 dark:bg-slate-950/70 px-3.5 py-2 text-sm"
          />
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="rounded-xl glass-panel px-3 py-2 text-xs"
          >
            <option value="all">All Categories</option>
            <option value="HR">HR</option>
            <option value="IT">IT</option>
            <option value="Security">Security</option>
          </select>
          <select
            value={fileTypeFilter}
            onChange={(e) => setFileTypeFilter(e.target.value)}
            className="rounded-xl glass-panel px-3 py-2 text-xs"
          >
            <option value="all">All Formats</option>
            <option value="txt">TXT</option>
            <option value="pdf">PDF</option>
            <option value="docx">DOCX</option>
          </select>
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium"
          >
            <Search className="w-4 h-4" />
            Search
          </button>
        </form>

        {ragSummary && (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div className="p-2.5 rounded-xl bg-slate-500/5">Searches: <strong>{ragSummary.total_searches}</strong></div>
            <div className="p-2.5 rounded-xl bg-slate-500/5">Avg Retrieval: <strong>{ragSummary.avg_retrieval_ms} ms</strong></div>
            <div className="p-2.5 rounded-xl bg-slate-500/5">Avg Confidence: <strong>{ragSummary.avg_top_score.toFixed(3)}</strong></div>
            <div className="p-2.5 rounded-xl bg-slate-500/5">Grounded Hits: <strong>{ragSummary.grounded_count}</strong></div>
          </div>
        )}

        {uploadStatus && (
          <div className="rounded-xl bg-emerald-500/10 border border-emerald-400/50 p-3 text-xs text-emerald-700 dark:text-emerald-300">
            {uploadStatus}
          </div>
        )}
        {error && (
          <div className="rounded-xl bg-red-500/10 border border-red-400/50 p-3 text-xs text-red-600 dark:text-red-300">
            {error}
          </div>
        )}

        {searchHits.length > 0 && (
          <div className="space-y-2 pt-2">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Top Hybrid Matches</h3>
            {searchHits.map((hit, i) => (
              <div key={i} className="rounded-2xl border border-slate-200/70 dark:border-slate-800 p-3 text-xs space-y-1">
                <div className="flex flex-wrap justify-between gap-2 font-semibold">
                  <span>{String(hit.policy_code)} &bull; {String(hit.source)} ({String(hit.section)})</span>
                  <span className="text-blue-600 dark:text-cyan-300">
                    Hybrid: {String(hit.score)} (Vec: {String(hit.vector_score)} | FTS: {String(hit.fts_score ?? 0)})
                  </span>
                </div>
                <p className="text-slate-600 dark:text-slate-300 whitespace-pre-wrap">{String(hit.content)}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="rounded-3xl glass-panel p-6 space-y-3">
        <h3 className="font-semibold text-base">Indexed Policy Documents ({docs.length})</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="text-xs uppercase text-slate-500 border-b border-slate-200/70 dark:border-slate-800">
              <tr>
                <th className="py-2 pr-3">Code</th>
                <th className="py-2 pr-3">Title</th>
                <th className="py-2 pr-3">Category</th>
                <th className="py-2 pr-3">Format</th>
                <th className="py-2 pr-3">Ver</th>
                <th className="py-2 pr-3">Chunks</th>
                <th className="py-2">Preview</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/40 dark:divide-slate-800">
              {docs.map((d) => (
                <tr key={d.id}>
                  <td className="py-2.5 pr-3 font-mono text-xs font-semibold">{d.policy_code}</td>
                  <td className="py-2.5 pr-3 font-medium">{d.title}</td>
                  <td className="py-2.5 pr-3 text-xs">{d.category}</td>
                  <td className="py-2.5 pr-3 uppercase text-xs">{d.file_type}</td>
                  <td className="py-2.5 pr-3 font-mono text-xs">v{d.version || 1}</td>
                  <td className="py-2.5 pr-3">{d.chunk_count}</td>
                  <td className="py-2.5">
                    <button
                      type="button"
                      onClick={() => openPreview(d.id)}
                      className="inline-flex items-center gap-1 text-xs text-blue-600 dark:text-cyan-300 hover:underline"
                    >
                      <Eye className="w-3.5 h-3.5" />
                      View
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {previewDoc && (
        <div className="rounded-3xl glass-panel p-6 space-y-4 border border-blue-500/40">
          <div className="flex items-center justify-between">
            <div>
              <h4 className="font-semibold text-base">
                {previewDoc.document.policy_code} &mdash; {previewDoc.document.title} (v{previewDoc.document.version || 1})
              </h4>
              <p className="text-xs text-slate-500">
                {previewDoc.versions.length} indexed version(s) &bull; {previewDoc.chunks.length} chunks
              </p>
            </div>
            <button type="button" onClick={() => setPreviewDoc(null)} className="p-1.5 rounded-xl glass-panel">
              <X className="w-4 h-4" />
            </button>
          </div>
          <div className="space-y-2 max-h-72 overflow-y-auto text-xs">
            {previewDoc.chunks.map((c) => (
              <div key={c.chunk_index} className="p-3 rounded-xl bg-slate-500/5 border border-slate-200/50 dark:border-slate-800 space-y-1">
                <p className="font-semibold text-blue-600 dark:text-cyan-300">{c.section_title}</p>
                <p className="whitespace-pre-wrap">{c.content}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

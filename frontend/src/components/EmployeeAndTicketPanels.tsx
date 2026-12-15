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
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { PolicyDocument, TicketHistoryItem, TicketItem, UserProfile } from "@/lib/types";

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
        <div className="rounded-xl border border-red-200 dark:border-red-900 bg-red-50 dark:bg-red-950 p-4 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-4">
          <h2 className="font-semibold text-base">Employee Profile (MCP: get_employee_profile)</h2>
          {profile ? (
            <dl className="grid grid-cols-2 gap-3 text-sm">
              <div>
                <dt className="text-xs text-slate-500">Employee ID</dt>
                <dd className="font-mono font-semibold">{profile.employee_id}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Full Name</dt>
                <dd className="font-semibold">{profile.full_name}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Job Title</dt>
                <dd>{profile.job_title}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Role</dt>
                <dd className="uppercase text-xs font-semibold">{profile.role}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Work Mode / Location</dt>
                <dd>{profile.work_mode} / {profile.location}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Hire Date</dt>
                <dd>{profile.hire_date}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Email</dt>
                <dd className="truncate">{profile.email}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Status</dt>
                <dd className="text-emerald-600 font-medium">{profile.status}</dd>
              </div>
            </dl>
          ) : (
            <p className="text-sm text-slate-500">Loading profile...</p>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-4">
          <h2 className="font-semibold text-base">Department Info (MCP: get_employee_department)</h2>
          {department ? (
            <dl className="grid grid-cols-2 gap-3 text-sm">
              <div>
                <dt className="text-xs text-slate-500">Department Name</dt>
                <dd className="font-semibold">{department.department_name}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Code</dt>
                <dd className="font-mono">{department.department_code}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Cost Center</dt>
                <dd className="font-mono">{department.cost_center}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Department Head</dt>
                <dd>{department.head_name}</dd>
              </div>
              <div className="col-span-2">
                <dt className="text-xs text-slate-500">Primary Hub</dt>
                <dd>{department.location}</dd>
              </div>
            </dl>
          ) : (
            <p className="text-sm text-slate-500">Loading department...</p>
          )}
        </div>
      </div>

      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-4">
        <div className="flex items-center gap-2">
          <Calendar className="w-5 h-5 text-blue-600" />
          <h2 className="font-semibold text-base">Leave Balance 2026 (MCP: get_leave_balance)</h2>
        </div>
        {leave ? (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-4 space-y-2">
              <p className="text-xs text-slate-500 uppercase font-semibold">Annual Leave</p>
              <p className="text-2xl font-bold">{leave.annual_remaining} days left</p>
              <p className="text-xs text-slate-500">
                Used: {leave.annual_used} / {leave.annual_total} &bull; Pending: {leave.annual_pending} &bull; Carryover: {leave.carryover_days}
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-4 space-y-2">
              <p className="text-xs text-slate-500 uppercase font-semibold">Sick Leave</p>
              <p className="text-2xl font-bold">{leave.sick_remaining} days left</p>
              <p className="text-xs text-slate-500">
                Used: {leave.sick_used} / {leave.sick_total}
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-4 space-y-2">
              <p className="text-xs text-slate-500 uppercase font-semibold">Temp Remote / WFH Quota</p>
              <p className="text-2xl font-bold">{leave.wfh_remaining_days} days left</p>
              <p className="text-xs text-slate-500">
                Used: {leave.wfh_used_days} / {leave.wfh_allowance_days} quarterly days
              </p>
            </div>
          </div>
        ) : (
          <p className="text-sm text-slate-500">Loading leave balances...</p>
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
    <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-4">
      <div className="flex items-center gap-2">
        <Laptop className="w-5 h-5 text-blue-600" />
        <h2 className="font-semibold text-base">Assigned IT Assets (MCP: get_assigned_it_assets)</h2>
      </div>
      {error && <p className="text-sm text-red-600">{error}</p>}
      <div className="overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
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
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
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
                  <span className="px-2 py-0.5 rounded-full text-xs bg-emerald-100 dark:bg-emerald-950 text-emerald-700 dark:text-emerald-300">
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
  const [selectedHistory, setSelectedHistory] = useState<{ ticket: TicketItem; history: TicketHistoryItem[] } | null>(null);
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
    apiFetch<{ tickets: TicketItem[] }>(`/api/tickets?all_tickets=${isAdmin}`, {}, token)
      .then((res) => setTickets(res.tickets || []))
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load tickets."));
  }

  useEffect(() => {
    loadTickets();
  }, [token, isAdmin]);

  async function submitTicket() {
    setSubmitting(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiFetch<{ ticket: TicketItem; duplicate_prevented?: boolean; message?: string }>(
        "/api/tickets",
        {
          method: "POST",
          body: JSON.stringify({
            category,
            priority,
            subject,
            description,
            confirmed: true,
          }),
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
      const res = await apiFetch<{ ticket: TicketItem; history: TicketHistoryItem[] }>(`/api/tickets/${ticketId}`, {}, token);
      setSelectedHistory(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not fetch ticket history.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-4">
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
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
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
            <label className="block text-xs font-semibold text-slate-500 mb-1">Priority</label>
            <select
              value={priority}
              onChange={(e) => setPriority(e.target.value as "Low" | "Medium" | "High" | "Urgent")}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            >
              <option value="Low">Low</option>
              <option value="Medium">Medium</option>
              <option value="High">High</option>
              <option value="Urgent">Urgent</option>
            </select>
          </div>
          <div className="md:col-span-2">
            <label className="block text-xs font-semibold text-slate-500 mb-1">Subject</label>
            <input
              type="text"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              placeholder="Brief summary of the issue"
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            />
          </div>
          <div className="md:col-span-2">
            <label className="block text-xs font-semibold text-slate-500 mb-1">Description</label>
            <textarea
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Detailed steps, error message, or request justification"
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            />
          </div>
        </div>

        {!confirmStep ? (
          <button
            type="button"
            disabled={subject.trim().length < 4 || description.trim().length < 8}
            onClick={() => setConfirmStep(true)}
            className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-sm font-medium"
          >
            Review Ticket Before Submission
          </button>
        ) : (
          <div className="rounded-xl border border-amber-300 dark:border-amber-800 bg-amber-50 dark:bg-amber-950/40 p-4 space-y-3">
            <p className="text-sm font-medium">
              Confirm creating <strong>{priority}</strong> ticket under <strong>{category}</strong> for{" "}
              <strong>{user.employee_id}</strong>?
            </p>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={submitting}
                onClick={submitTicket}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-medium"
              >
                <CheckCircle2 className="w-4 h-4" />
                {submitting ? "Submitting..." : "Confirm & Submit Ticket"}
              </button>
              <button
                type="button"
                onClick={() => setConfirmStep(false)}
                className="px-4 py-2 rounded-lg bg-slate-200 dark:bg-slate-800 text-xs font-medium"
              >
                Edit Draft
              </button>
            </div>
          </div>
        )}

        {notice && (
          <div className="rounded-lg bg-emerald-50 dark:bg-emerald-950 border border-emerald-200 dark:border-emerald-900 p-3 text-xs text-emerald-700 dark:text-emerald-300">
            {notice}
          </div>
        )}
        {error && (
          <div className="rounded-lg bg-red-50 dark:bg-red-950 border border-red-200 dark:border-red-900 p-3 text-xs text-red-700 dark:text-red-300">
            {error}
          </div>
        )}
      </div>

      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-4">
        <h3 className="font-semibold text-base">
          {isAdmin ? "All Organization Support Tickets" : `Support Tickets for ${user.employee_id}`}
        </h3>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="py-2 pr-3">Ticket ID</th>
                <th className="py-2 pr-3">Employee</th>
                <th className="py-2 pr-3">Category</th>
                <th className="py-2 pr-3">Priority</th>
                <th className="py-2 pr-3">Subject</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2">History</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {tickets.map((t) => (
                <tr key={t.ticket_id}>
                  <td className="py-3 pr-3 font-mono text-xs font-semibold">{t.ticket_id}</td>
                  <td className="py-3 pr-3 font-mono text-xs">{t.employee_id}</td>
                  <td className="py-3 pr-3 text-xs">{t.category}</td>
                  <td className="py-3 pr-3 text-xs font-semibold">{t.priority}</td>
                  <td className="py-3 pr-3">{t.subject}</td>
                  <td className="py-3 pr-3">
                    <span className="px-2 py-0.5 rounded-full text-xs bg-blue-100 dark:bg-blue-950 text-blue-700 dark:text-blue-300">
                      {t.status}
                    </span>
                  </td>
                  <td className="py-3">
                    <button
                      type="button"
                      onClick={() => inspectTicket(t.ticket_id)}
                      className="inline-flex items-center gap-1 text-xs text-blue-600 hover:underline"
                    >
                      <History className="w-3.5 h-3.5" />
                      View
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {selectedHistory && (
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 p-4 space-y-2">
            <div className="flex items-center justify-between">
              <h4 className="font-semibold text-sm">
                Ticket Audit History: {selectedHistory.ticket.ticket_id}
              </h4>
              <button
                type="button"
                onClick={() => setSelectedHistory(null)}
                className="text-xs text-slate-500 hover:underline"
              >
                Close
              </button>
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-300">{selectedHistory.ticket.description}</p>
            <ul className="space-y-1 text-xs pt-2">
              {selectedHistory.history.map((h, i) => (
                <li key={i} className="text-slate-600 dark:text-slate-400">
                  <strong>{h.action}</strong> by {h.actor_id} ({h.new_status}) &mdash; {h.notes} ({h.created_at})
                </li>
              ))}
            </ul>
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
  const [searchHits, setSearchHits] = useState<Record<string, string | number>[]>([]);
  const [uploadStatus, setUploadStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  function loadDocs() {
    apiFetch<{ documents: PolicyDocument[] }>("/api/knowledge/documents", {}, token)
      .then((res) => setDocs(res.documents || []))
      .catch(() => {});
  }

  useEffect(() => {
    loadDocs();
  }, [token]);

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;
    setError(null);
    try {
      const res = await apiFetch<{ chunks: Record<string, string | number>[] }>(
        `/api/knowledge/search?q=${encodeURIComponent(query)}&top_k=4`,
        {},
        token,
      );
      setSearchHits(res.chunks || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search failed.");
    }
  }

  async function handleUpload(file: File) {
    setError(null);
    setUploadStatus("Uploading and indexing into pgvector...");
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await apiFetch<{ indexed: { filename: string; chunk_count: number } }>(
        "/api/knowledge/upload",
        { method: "POST", body: fd },
        token,
      );
      setUploadStatus(`Indexed ${res.indexed.filename} (${res.indexed.chunk_count} chunks).`);
      loadDocs();
      onDataChanged();
    } catch (err) {
      setUploadStatus(null);
      setError(err instanceof Error ? err.message : "Upload failed.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <BookOpen className="w-5 h-5 text-blue-600" />
            <h2 className="font-semibold text-base">Policy Knowledge Base (pgvector RAG)</h2>
          </div>

          {user.role !== "employee" && (
            <label className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium cursor-pointer">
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

        <form onSubmit={handleSearch} className="flex gap-2">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Test pgvector semantic + keyword policy search..."
            className="flex-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 px-3.5 py-2 text-sm"
          />
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-slate-900 dark:bg-slate-100 text-white dark:text-slate-900 text-sm font-medium"
          >
            <Search className="w-4 h-4" />
            Search
          </button>
        </form>

        {uploadStatus && (
          <div className="rounded-lg bg-emerald-50 dark:bg-emerald-950 border border-emerald-200 dark:border-emerald-900 p-3 text-xs text-emerald-700 dark:text-emerald-300">
            {uploadStatus}
          </div>
        )}
        {error && (
          <div className="rounded-lg bg-red-50 dark:bg-red-950 border border-red-200 dark:border-red-900 p-3 text-xs text-red-700 dark:text-red-300">
            {error}
          </div>
        )}

        {searchHits.length > 0 && (
          <div className="space-y-2 pt-2">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Top Grounded Matches</h3>
            {searchHits.map((hit, i) => (
              <div key={i} className="rounded-xl border border-slate-200 dark:border-slate-800 p-3 text-xs space-y-1">
                <div className="flex justify-between font-semibold">
                  <span>{String(hit.policy_code)} &bull; {String(hit.source)} ({String(hit.section)})</span>
                  <span className="text-blue-600">Score: {String(hit.score)}</span>
                </div>
                <p className="text-slate-600 dark:text-slate-300 whitespace-pre-wrap">{String(hit.content)}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-3">
        <h3 className="font-semibold text-base">Indexed Policy Documents ({docs.length})</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="py-2 pr-3">Code</th>
                <th className="py-2 pr-3">Title</th>
                <th className="py-2 pr-3">Category</th>
                <th className="py-2 pr-3">Format</th>
                <th className="py-2 pr-3">Chunks</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {docs.map((d) => (
                <tr key={d.id}>
                  <td className="py-2.5 pr-3 font-mono text-xs font-semibold">{d.policy_code}</td>
                  <td className="py-2.5 pr-3 font-medium">{d.title}</td>
                  <td className="py-2.5 pr-3 text-xs">{d.category}</td>
                  <td className="py-2.5 pr-3 uppercase text-xs">{d.file_type}</td>
                  <td className="py-2.5 pr-3">{d.chunk_count}</td>
                  <td className="py-2.5">
                    <span className="px-2 py-0.5 rounded-full text-xs bg-emerald-100 dark:bg-emerald-950 text-emerald-700 dark:text-emerald-300">
                      {d.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

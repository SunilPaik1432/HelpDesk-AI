"""Synthetic enterprise seed data for HelpDesk AI (including employee E102)."""

import hashlib
import json
from datetime import date

from app.db.connection import db_session


def hash_pin(pin: str) -> str:
    """Create a deterministic SHA-256 hash for synthetic demo account PINs."""
    return hashlib.sha256(f"helpdesk-demo::{pin}".encode("utf-8")).hexdigest()


def seed_database() -> dict:
    """Insert or update idempotent synthetic demo data into PostgreSQL."""
    departments = [
        ("DEPT-ENG", "ENG", "Platform Engineering", "CC-4100", "Bengaluru / Hybrid", "Priya Patel"),
        ("DEPT-PRD", "PRD", "Product & Design", "CC-4200", "Bengaluru / Hybrid", "Arjun Mehta"),
        ("DEPT-HR", "HR", "People Operations & HR", "CC-1100", "Bengaluru / Hybrid", "Elena Vance"),
        ("DEPT-IT", "IT", "Information Technology & Security", "CC-2100", "Hyderabad / Hybrid", "Marcus Chen"),
    ]

    # Demo PIN for all synthetic demo accounts: "demo1234" (non-sensitive local demo)
    demo_hash = hash_pin("demo1234")

    employees = [
        (
            "E101",
            "Alice Carter",
            "alice.carter@novatech-demo.internal",
            "+1-555-0101",
            "DEPT-PRD",
            "employee",
            "Senior Product Designer",
            "E103",
            "hybrid",
            "Bengaluru",
            date(2024, 3, 15),
            "active",
            demo_hash,
        ),
        (
            "E102",
            "Rohan Verma",
            "rohan.verma@novatech-demo.internal",
            "+1-555-0102",
            "DEPT-ENG",
            "employee",
            "Software Engineer II",
            "E103",
            "hybrid",
            "Bengaluru",
            date(2024, 7, 1),
            "active",
            demo_hash,
        ),
        (
            "E103",
            "Priya Patel",
            "priya.patel@novatech-demo.internal",
            "+1-555-0103",
            "DEPT-ENG",
            "employee",
            "Engineering Manager",
            None,
            "hybrid",
            "Bengaluru",
            date(2022, 1, 10),
            "active",
            demo_hash,
        ),
        (
            "E104",
            "Elena Vance",
            "elena.vance@novatech-demo.internal",
            "+1-555-0104",
            "DEPT-HR",
            "hr_admin",
            "HR Operations Lead",
            None,
            "hybrid",
            "Bengaluru",
            date(2021, 9, 5),
            "active",
            demo_hash,
        ),
        (
            "E105",
            "Marcus Chen",
            "marcus.chen@novatech-demo.internal",
            "+1-555-0105",
            "DEPT-IT",
            "admin",
            "IT & Security Administrator",
            None,
            "onsite",
            "Hyderabad",
            date(2021, 4, 20),
            "active",
            demo_hash,
        ),
    ]

    leave_balances = [
        ("E101", 2026, 22.0, 6.0, 2.0, 12.0, 1.0, 3.0, 10, 2),
        ("E102", 2026, 22.0, 4.5, 1.5, 12.0, 2.0, 4.0, 10, 3),
        ("E103", 2026, 22.0, 8.0, 0.0, 12.0, 0.0, 5.0, 10, 4),
        ("E104", 2026, 22.0, 5.0, 0.0, 12.0, 1.0, 2.0, 10, 1),
        ("E105", 2026, 22.0, 3.0, 0.0, 12.0, 0.0, 5.0, 10, 0),
    ]

    it_assets = [
        ("AST-1001", "E101", "Laptop", "MacBook Pro 14 (M3 Pro)", "SN-MBP-88412", "macOS 15.3", date(2024, 3, 15), date(2027, 3, 15), date(2027, 3, 15), "assigned", True),
        ("AST-1002", "E102", "Laptop", "Lenovo ThinkPad X1 Carbon Gen 12", "SN-TPX1-99201", "Windows 11 Pro 24H2", date(2024, 7, 1), date(2027, 7, 1), date(2027, 7, 1), "assigned", True),
        ("AST-1003", "E102", "Security Key", "YubiKey 5C NFC", "SN-YK-44109", "Firmware 5.7", date(2024, 7, 1), date(2028, 7, 1), date(2029, 7, 1), "assigned", True),
        ("AST-1004", "E102", "Monitor", "Dell UltraSharp 27 4K U2723QE", "SN-DL27-31882", "N/A", date(2024, 7, 10), date(2027, 7, 10), date(2028, 7, 10), "assigned", False),
        ("AST-1005", "E103", "Laptop", "MacBook Pro 16 (M3 Max)", "SN-MBP-77102", "macOS 15.3", date(2023, 2, 1), date(2026, 2, 1), date(2026, 2, 1), "assigned", True),
        ("AST-1006", "E104", "Laptop", "Dell Latitude 7440", "SN-LAT-55190", "Windows 11 Pro 24H2", date(2023, 8, 12), date(2026, 8, 12), date(2026, 8, 12), "assigned", True),
        ("AST-1007", "E105", "Workstation", "ThinkStation P3 Tiny", "SN-TKS-12009", "Ubuntu 24.04 LTS", date(2024, 1, 15), date(2027, 1, 15), date(2027, 1, 15), "assigned", True),
    ]

    tickets = [
        (
            "HD-2026-1001",
            "E102",
            "Network / VPN",
            "Medium",
            "Corporate VPN split-tunnel posture check failing after OS update",
            "After updating Windows 11 Pro, WireGuard client shows endpoint posture warning on EDR status.",
            "In Progress",
            "Network Security Team",
            "seed-hd-2026-1001",
            hashlib.sha256(b"E102|Network / VPN|Corporate VPN split-tunnel posture check failing after OS update").hexdigest(),
        ),
        (
            "HD-2026-1002",
            "E102",
            "Software Request",
            "Low",
            "Request license approval for JetBrains DataGrip",
            "Need JetBrains DataGrip for PostgreSQL schema tuning in Platform Engineering.",
            "Resolved",
            "Endpoint Engineering",
            "seed-hd-2026-1002",
            hashlib.sha256(b"E102|Software Request|Request license approval for JetBrains DataGrip").hexdigest(),
        ),
        (
            "HD-2026-1003",
            "E101",
            "HR / Leave",
            "Low",
            "Clarify carryover leave expiry exception for March travel",
            "Requesting confirmation on using 3 carryover days before March 31.",
            "Open",
            "People Operations",
            "seed-hd-2026-1003",
            hashlib.sha256(b"E101|HR / Leave|Clarify carryover leave expiry exception for March travel").hexdigest(),
        ),
    ]

    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            for d in departments:
                cur.execute(
                    """
                    INSERT INTO departments (id, code, name, cost_center, location, head_name)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        name = EXCLUDED.name,
                        cost_center = EXCLUDED.cost_center,
                        location = EXCLUDED.location,
                        head_name = EXCLUDED.head_name
                    """,
                    d,
                )

            for e in employees:
                cur.execute(
                    """
                    INSERT INTO employees (
                        employee_id, full_name, email, phone, department_id,
                        role, job_title, manager_id, work_mode, location,
                        hire_date, status, demo_pin_hash
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (employee_id) DO UPDATE SET
                        full_name = EXCLUDED.full_name,
                        department_id = EXCLUDED.department_id,
                        role = EXCLUDED.role,
                        job_title = EXCLUDED.job_title,
                        work_mode = EXCLUDED.work_mode,
                        location = EXCLUDED.location,
                        status = EXCLUDED.status
                    """,
                    e,
                )

            for lb in leave_balances:
                cur.execute(
                    """
                    INSERT INTO leave_balances (
                        employee_id, leave_year, annual_total, annual_used, annual_pending,
                        sick_total, sick_used, carryover_days, wfh_allowance_days, wfh_used_days
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (employee_id, leave_year) DO NOTHING
                    """,
                    lb,
                )

            for a in it_assets:
                cur.execute(
                    """
                    INSERT INTO it_assets (
                        asset_id, employee_id, asset_type, model, serial_number,
                        os_version, assigned_date, warranty_expiry, refresh_eligible_date,
                        status, disk_encrypted
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (asset_id) DO NOTHING
                    """,
                    a,
                )

            for t in tickets:
                cur.execute(
                    """
                    INSERT INTO support_tickets (
                        ticket_id, employee_id, category, priority, subject,
                        description, status, assigned_team, idempotency_key, content_hash
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (ticket_id) DO NOTHING
                    """,
                    t,
                )
                if cur.rowcount > 0:
                    cur.execute(
                        """
                        INSERT INTO ticket_history (ticket_id, actor_id, action, old_status, new_status, notes)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        (t[0], t[1], "CREATED", None, t[6], "Initial seeded support ticket."),
                    )

            # Seed one initial conversation & audit entry if empty
            cur.execute("SELECT COUNT(*) AS cnt FROM conversations")
            if cur.fetchone()["cnt"] == 0:
                cur.execute(
                    """
                    INSERT INTO conversations (conversation_id, employee_id, title, channel)
                    VALUES (%s, %s, %s, %s)
                    """,
                    ("conv-seed-e102", "E102", "Annual leave & VPN check", "text"),
                )
                cur.execute(
                    """
                    INSERT INTO conversation_messages (
                        conversation_id, employee_id, role, content, citations, tools_used,
                        model_provider, model_name, latency_ms, blocked
                    )
                    VALUES
                    (%s, %s, 'user', %s, '[]'::jsonb, '[]'::jsonb, NULL, NULL, 0, FALSE),
                    (%s, %s, 'assistant', %s, %s::jsonb, %s::jsonb, 'ollama', 'qwen2.5:3b', 420, FALSE)
                    """,
                    (
                        "conv-seed-e102",
                        "E102",
                        "How many carryover leave days can I roll over into next year?",
                        "conv-seed-e102",
                        "E102",
                        "Under HR-POL-001 (Annual Leave and Paid Time Off Policy, Section 2.1-2.2), you can carry over up to 5 unused annual leave days into the next calendar year, and they must be used by March 31.",
                        json.dumps([{"source": "hr_annual_leave_policy.txt", "policy_code": "HR-POL-001", "section": "2. Carryover and Encashment"}]),
                        json.dumps(["search_policies"]),
                    ),
                )

            cur.execute("SELECT COUNT(*) AS cnt FROM security_audit_logs")
            if cur.fetchone()["cnt"] == 0:
                cur.execute(
                    """
                    INSERT INTO security_audit_logs (
                        event_type, severity, employee_id, actor_role, resource, action, outcome, reason, details
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                    """,
                    (
                        "SYSTEM_BOOTSTRAP",
                        "INFO",
                        "E105",
                        "admin",
                        "database",
                        "SEED",
                        "ALLOWED",
                        "Synthetic demo database seeded successfully.",
                        json.dumps({"seeded_employees": len(employees), "seeded_tickets": len(tickets)}),
                    ),
                )

    return {
        "departments": len(departments),
        "employees": len(employees),
        "leave_balances": len(leave_balances),
        "it_assets": len(it_assets),
        "tickets": len(tickets),
    }


if __name__ == "__main__":
    print("Seed summary:", seed_database())

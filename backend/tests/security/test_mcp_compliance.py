"""Exercise the installed SDK, the actual JSON wire format and PostgreSQL isolation."""

import json
import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from mcp import ClientSession
from mcp.client.stdio import stdio_client

from app.db.connection import check_db_health, db_session
from app.mcp_server import server
from app.mcp_server.client import _server_params
from app.security.auth import verify_access_token

ACTOR = {"actor_employee_id": "E102", "actor_role": "employee"}
SELF = dict(ACTOR, target_employee_id="E102")
TICKET = dict(SELF, category="General Support", priority="Medium",
              subject="Support request", description="Test description")
SCHEMAS = {
    "get_employee_profile": (SELF, {}),
    "get_leave_balance": (SELF, {"leave_year": 2026}),
    "get_employee_department": (SELF, {}),
    "get_assigned_it_assets": (SELF, {}),
    "search_policies": ({"query"}, {"top_k": 4, "category": None, "file_type": None}),
    "create_ticket": (TICKET, {"confirmed": False, "idempotency_key": None}),
    "get_ticket_status": (set(ACTOR) | {"ticket_id"}, {}),
    "list_employee_tickets": (SELF, {"limit": 20}),
}


async def test_sdk_discovery():
    async with stdio_client(_server_params()) as streams:
        async with ClientSession(*streams) as session:
            await session.initialize()
            tools = (await session.list_tools()).tools
            assert len(tools) == 8
            assert {t.name for t in tools} == SCHEMAS.keys()
            assert all(t.annotations is not None for t in tools)
            bad = await session.call_tool("create_ticket", dict(TICKET, confirmed="true"))
            assert bad.is_error


def test_wire_annotations_and_inputs():
    # Inspect raw JSON before SDK defaults or coercion can mask omissions.
    messages = [
        dict(id=1, method="initialize", params=dict(protocolVersion="2025-11-25",
             capabilities={}, clientInfo=dict(name="contract", version="1"))),
        dict(method="notifications/initialized"),
        dict(id=2, method="tools/list", params={}),
    ]
    with subprocess.Popen([sys.executable, "-m", "app.mcp_server.server"],
                          cwd=_server_params().cwd, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True) as proc:
        try:
            for msg in messages:
                print(json.dumps(dict(msg, jsonrpc="2.0")), file=proc.stdin, flush=True)
                if "id" in msg:
                    response = json.loads(proc.stdout.readline())
                    assert response["id"] == msg["id"]
            tools = response["result"]["tools"]
        finally:
            proc.terminate()
    assert len(tools) == 8 and {t["name"] for t in tools} == SCHEMAS.keys()
    for tool in tools:
        name = tool["name"]
        read = name != "create_ticket"
        hints = tool["annotations"]
        for key, value in dict(readOnlyHint=read, destructiveHint=False,
                               idempotentHint=read, openWorldHint=False).items():
            assert hints[key] is value, name
        schema = tool["inputSchema"]
        required, defaults = SCHEMAS[name]
        assert set(schema["required"]) == set(required)
        props = schema["properties"]
        assert set(props) == set(required) | defaults.keys()
        for field, default in defaults.items():
            assert props[field]["default"] == default
        for field in required:
            assert props[field]["type"] == "string"
        if not read:
            assert props["confirmed"]["type"] == "boolean"
            assert props["priority"]["enum"] == ["Low", "Medium", "High", "Urgent"]



def test_token_rejects_trailing_junk(token_e102):
    assert verify_access_token(token_e102) is not None
    assert verify_access_token(token_e102 + "!!!!") is None


@pytest.mark.integration
def test_concurrent_ticket_isolation():
    if not check_db_health()["connected"]:
        pytest.skip("PostgreSQL unavailable")
    key = uuid.uuid4().hex
    args = dict(TICKET, subject="Concurrent " + key, confirmed=True)
    assert server.get_employee_profile(**SELF)["ok"]
    assert not server.get_employee_profile(**dict(SELF, actor_role="admin",
                                                  target_employee_id="E101"))["authorized"]
    assert server.create_ticket(**TICKET)["confirmation_required"]
    assert not server.create_ticket(**dict(args, target_employee_id="E101"))["authorized"]
    barrier = Barrier(4)

    def submit(i):
        barrier.wait(timeout=10)
        return server.create_ticket(**args, idempotency_key=key if i < 2 else None)

    try:
        with ThreadPoolExecutor(4) as pool:
            results = list(pool.map(submit, range(4)))
        assert all(r["ok"] for r in results)
        assert sum(r["duplicate_prevented"] for r in results) == 3
        assert len({r["ticket"]["ticket_id"] for r in results}) == 1
        # A separate subject ensures a stored key even if the unkeyed insert won.
        other = dict(args, subject="Key " + key, idempotency_key="k" + key)
        assert server.create_ticket(**other)["ok"]
        assert server.create_ticket(**other)["duplicate_prevented"]
        denied = server.create_ticket(**dict(other, actor_employee_id="E101", target_employee_id="E101"))
        assert not denied["ok"] and "ticket" not in denied
    finally:
        with db_session(register_vec=False) as conn:
            conn.execute("DELETE FROM support_tickets WHERE subject IN (%s, %s)",
                         (args["subject"], "Key " + key))


@pytest.mark.integration
def test_conversation_owner_cannot_be_replaced():
    from fastapi import HTTPException
    from app.api.routes.chat import load_conversation_history, persist_turn

    if not check_db_health()["connected"]:
        pytest.skip("PostgreSQL unavailable")
    cid = uuid.uuid4().hex
    try:
        persist_turn(cid, "E102", "hello", {"reply": "example"})
        with pytest.raises(HTTPException) as denied:
            persist_turn(cid, "E101", "other", {"reply": "other"})
        assert denied.value.status_code == 403
        with pytest.raises(HTTPException):
            load_conversation_history(cid, "E101")
        assert len(load_conversation_history(cid, "E102")) == 2
    finally:
        with db_session(register_vec=False) as conn:
            conn.execute("DELETE FROM conversations WHERE conversation_id = %s", (cid,))


def test_audio_capability(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from app.api.routes import voice
    from app.main import app

    monkeypatch.setattr(voice, "AUDIO_DIR", tmp_path)
    (tmp_path / "test.wav").write_bytes(b"audio")
    client = TestClient(app)
    url = voice._audio_url("test.wav")
    assert client.get(url).content == b"audio"
    assert client.get(url.split("?")[0]).status_code == 403
    assert client.get(url.replace("test.wav", "other.wav")).status_code == 403
    assert client.get("/api/voice/audio/test.wav?expires=1&sig=" +
                      voice._audio_signature("test.wav", 1)).status_code == 403


def test_login_throttled(monkeypatch):
    from fastapi.testclient import TestClient
    from app.api.routes import auth
    from app.main import app

    monkeypatch.setattr(auth.rate_limiter, "check", lambda *a, **kw: (False, 0))
    client = TestClient(app)
    assert client.post("/api/auth/login", json={"employee_id": "E102", "pin": uuid.uuid4().hex}).status_code == 429


def test_production_rejects_default_secret():
    from app.config import Settings

    default = Settings.model_fields["auth_secret_key"].default
    for invalid in (default, f" {default} ", " Replace-With-" + "x" * 32, "x" * 31):
        with pytest.raises(ValueError, match="AUTH_SECRET_KEY") as error:
            Settings(app_env="production", auth_secret_key=invalid)
        assert invalid not in str(error.value)
    valid = uuid.uuid4().hex
    assert Settings(app_env="prod", auth_secret_key=valid).auth_secret_key == valid

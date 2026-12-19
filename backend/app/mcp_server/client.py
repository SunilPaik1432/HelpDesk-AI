"""Real MCP SDK stdio client with anyio-safe persistent worker task and clean per-call fallback."""

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any, Optional

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.config import BACKEND_DIR


class MCPToolError(RuntimeError):
    """Raised when an MCP tool call fails at transport or protocol level."""


def _server_params() -> StdioServerParameters:
    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH", "")
    backend_str = str(BACKEND_DIR)
    env["PYTHONPATH"] = f"{backend_str}{os.pathsep}{existing_pp}" if existing_pp else backend_str
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.mcp_server.server"],
        env=env,
        cwd=str(Path(BACKEND_DIR)),
    )


def _extract_payload(call_result: Any) -> dict[str, Any]:
    """Extract structured dict from MCP CallToolResult."""
    if getattr(call_result, "is_error", False) or getattr(call_result, "isError", False):
        return {"ok": False, "error": "MCP tool request failed."}
    sc = getattr(call_result, "structured_content", None)
    if sc is None:
        sc = getattr(call_result, "structuredContent", None)
    if isinstance(sc, dict):
        return sc
    texts: list[str] = []
    for block in getattr(call_result, "content", []) or []:
        text = getattr(block, "text", None)
        if text:
            texts.append(text)
    raw = "\n".join(texts).strip()
    if not raw:
        return {"ok": False}
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return parsed
        return {"ok": True, "result": parsed}
    except json.JSONDecodeError:
        return {"ok": False, "error": "Invalid MCP response."}


class _MCPOwnerWorker:
    """Owns stdio_client + ClientSession inside a single asyncio Task for anyio safety."""

    def __init__(self) -> None:
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._queue: Optional[asyncio.Queue] = None
        self._task: Optional[asyncio.Task] = None

    async def start(self) -> None:
        loop = asyncio.get_running_loop()
        if self._task is not None and not self._task.done() and self._loop is loop:
            return
        self._loop = loop
        self._queue = asyncio.Queue()
        self._task = loop.create_task(self._run_owner())

    async def stop(self) -> None:
        if self._queue is not None and self._task is not None and not self._task.done():
            fut = asyncio.get_running_loop().create_future()
            await self._queue.put(("__STOP__", None, fut))
            try:
                await asyncio.wait_for(fut, timeout=5.0)
            except Exception:
                self._task.cancel()
        self._task = None
        self._queue = None
        self._loop = None

    def is_active_on_current_loop(self) -> bool:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return False
        return self._task is not None and not self._task.done() and self._loop is loop

    async def _run_owner(self) -> None:
        assert self._queue is not None
        while True:
            try:
                async with stdio_client(_server_params()) as (read, write):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        while True:
                            op, payload, fut = await self._queue.get()
                            if op == "__STOP__":
                                if not fut.done():
                                    fut.set_result(True)
                                return
                            try:
                                if op == "list_tools":
                                    res = await session.list_tools()
                                    data = [
                                        {"name": t.name, "description": t.description or ""}
                                        for t in res.tools
                                    ]
                                    if not fut.done():
                                        fut.set_result(data)
                                elif op == "call_batch":
                                    outputs = []
                                    for name, args in payload:
                                        res = await session.call_tool(name, args)
                                        outputs.append(_extract_payload(res))
                                    if not fut.done():
                                        fut.set_result(outputs)
                            except Exception as exc:
                                if not fut.done():
                                    fut.set_exception(exc)
                                # Break inner loop to recycle session cleanly on next call
                                break
            except asyncio.CancelledError:
                return
            except Exception as exc:
                # Drain one waiting item with error if startup failed
                if not self._queue.empty():
                    op, _, fut = self._queue.get_nowait()
                    if op == "__STOP__":
                        if not fut.done():
                            fut.set_result(True)
                        return
                    if not fut.done():
                        fut.set_exception(exc)
                await asyncio.sleep(0.1)

    async def request(self, op: str, payload: Any, timeout_seconds: float) -> Any:
        assert self._queue is not None
        fut = asyncio.get_running_loop().create_future()
        await self._queue.put((op, payload, fut))
        return await asyncio.wait_for(fut, timeout=timeout_seconds)


_owner_worker = _MCPOwnerWorker()


async def start_mcp_session() -> None:
    """Start the persistent MCP stdio owner task (called in FastAPI lifespan)."""
    await _owner_worker.start()


async def stop_mcp_session() -> None:
    """Gracefully stop the persistent MCP stdio owner task."""
    await _owner_worker.stop()


async def _oneshot_list_tools(timeout_seconds: float) -> list[dict[str, Any]]:
    async def _run() -> list[dict[str, Any]]:
        async with stdio_client(_server_params()) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.list_tools()
                return [
                    {"name": tool.name, "description": tool.description or ""}
                    for tool in result.tools
                ]

    return await asyncio.wait_for(_run(), timeout=timeout_seconds)


async def _oneshot_call_batch(
    calls: list[tuple[str, dict[str, Any]]],
    timeout_seconds: float,
) -> list[dict[str, Any]]:
    async def _run() -> list[dict[str, Any]]:
        async with stdio_client(_server_params()) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                outputs: list[dict[str, Any]] = []
                for name, args in calls:
                    res = await session.call_tool(name, args)
                    outputs.append(_extract_payload(res))
                return outputs

    return await asyncio.wait_for(_run(), timeout=timeout_seconds)


async def list_mcp_tools(timeout_seconds: float = 20.0) -> list[dict[str, Any]]:
    """Connect via stdio_client + ClientSession and list registered MCP tools."""
    try:
        if _owner_worker.is_active_on_current_loop():
            return await _owner_worker.request("list_tools", None, timeout_seconds)
        return await _oneshot_list_tools(timeout_seconds)
    except Exception as exc:
        raise MCPToolError("MCP list_tools failed") from exc


async def call_mcp_tool(
    tool_name: str,
    arguments: dict[str, Any],
    timeout_seconds: float = 25.0,
) -> dict[str, Any]:
    """Invoke a single MCP tool over a real stdio MCP ClientSession."""
    results = await call_mcp_tools_batch([(tool_name, arguments)], timeout_seconds=timeout_seconds)
    return results[0]


async def call_mcp_tools_batch(
    calls: list[tuple[str, dict[str, Any]]],
    timeout_seconds: float = 25.0,
) -> list[dict[str, Any]]:
    """Invoke multiple MCP tools over a real stdio MCP ClientSession."""
    if not calls:
        return []
    try:
        if _owner_worker.is_active_on_current_loop():
            return await _owner_worker.request("call_batch", calls, timeout_seconds)
        return await _oneshot_call_batch(calls, timeout_seconds)
    except asyncio.TimeoutError as exc:
        raise MCPToolError(f"MCP batch timed out after {timeout_seconds}s") from exc
    except Exception as exc:
        raise MCPToolError("MCP batch execution failed") from exc

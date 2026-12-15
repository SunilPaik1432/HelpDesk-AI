"""PostgreSQL-backed LangGraph checkpointer with employee-isolated thread state."""

import asyncio
from typing import Any, AsyncIterator, Iterator, Optional, Sequence
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import (
    WRITES_IDX_MAP,
    BaseCheckpointSaver,
    ChannelVersions,
    Checkpoint,
    CheckpointMetadata,
    CheckpointTuple,
    get_checkpoint_id,
    get_checkpoint_metadata,
)

from app.db.connection import db_session


class PostgresCheckpointSaver(BaseCheckpointSaver):
    """Stores LangGraph checkpoints & pending writes in PostgreSQL for restart recovery."""

    def get_tuple(self, config: RunnableConfig) -> Optional[CheckpointTuple]:
        thread_id: str = config["configurable"]["thread_id"]
        checkpoint_ns: str = config["configurable"].get("checkpoint_ns", "")
        checkpoint_id = get_checkpoint_id(config)

        try:
            with db_session(register_vec=False) as conn:
                with conn.cursor() as cur:
                    if checkpoint_id:
                        cur.execute(
                            """
                            SELECT checkpoint_id, parent_checkpoint_id, checkpoint_type,
                                   checkpoint_blob, metadata_type, metadata_blob
                            FROM langgraph_checkpoints
                            WHERE thread_id = %s AND checkpoint_ns = %s AND checkpoint_id = %s
                            """,
                            (thread_id, checkpoint_ns, checkpoint_id),
                        )
                    else:
                        cur.execute(
                            """
                            SELECT checkpoint_id, parent_checkpoint_id, checkpoint_type,
                                   checkpoint_blob, metadata_type, metadata_blob
                            FROM langgraph_checkpoints
                            WHERE thread_id = %s AND checkpoint_ns = %s
                            ORDER BY checkpoint_id DESC
                            LIMIT 1
                            """,
                            (thread_id, checkpoint_ns),
                        )
                    row = cur.fetchone()
                    if not row:
                        return None

                    cid = row["checkpoint_id"]
                    cur.execute(
                        """
                        SELECT task_id, channel, value_type, value_blob
                        FROM langgraph_checkpoint_writes
                        WHERE thread_id = %s AND checkpoint_ns = %s AND checkpoint_id = %s
                        ORDER BY task_id ASC, idx ASC
                        """,
                        (thread_id, checkpoint_ns, cid),
                    )
                    writes_rows = list(cur.fetchall())
        except Exception:
            return None

        checkpoint_obj: Checkpoint = self.serde.loads_typed(
            (row["checkpoint_type"], bytes(row["checkpoint_blob"]))
        )
        metadata_obj: CheckpointMetadata = self.serde.loads_typed(
            (row["metadata_type"], bytes(row["metadata_blob"]))
        )
        pending_writes = [
            (
                w["task_id"],
                w["channel"],
                self.serde.loads_typed((w["value_type"], bytes(w["value_blob"]))),
            )
            for w in writes_rows
        ]
        parent_id = row["parent_checkpoint_id"]
        return CheckpointTuple(
            config={
                "configurable": {
                    "thread_id": thread_id,
                    "checkpoint_ns": checkpoint_ns,
                    "checkpoint_id": cid,
                }
            },
            checkpoint=checkpoint_obj,
            metadata=metadata_obj,
            pending_writes=pending_writes,
            parent_config=(
                {
                    "configurable": {
                        "thread_id": thread_id,
                        "checkpoint_ns": checkpoint_ns,
                        "checkpoint_id": parent_id,
                    }
                }
                if parent_id
                else None
            ),
        )

    def put(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        thread_id: str = config["configurable"]["thread_id"]
        checkpoint_ns: str = config["configurable"].get("checkpoint_ns", "")
        parent_id: Optional[str] = config["configurable"].get("checkpoint_id")
        employee_id: Optional[str] = config["configurable"].get("employee_id")

        ckpt_type, ckpt_bytes = self.serde.dumps_typed(checkpoint)
        meta_type, meta_bytes = self.serde.dumps_typed(get_checkpoint_metadata(config, metadata))

        try:
            with db_session(register_vec=False) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO langgraph_checkpoints (
                            thread_id, checkpoint_ns, checkpoint_id, parent_checkpoint_id,
                            employee_id, checkpoint_type, checkpoint_blob,
                            metadata_type, metadata_blob
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (thread_id, checkpoint_ns, checkpoint_id) DO UPDATE SET
                            checkpoint_type = EXCLUDED.checkpoint_type,
                            checkpoint_blob = EXCLUDED.checkpoint_blob,
                            metadata_type = EXCLUDED.metadata_type,
                            metadata_blob = EXCLUDED.metadata_blob
                        """,
                        (
                            thread_id,
                            checkpoint_ns,
                            checkpoint["id"],
                            parent_id,
                            employee_id,
                            ckpt_type,
                            ckpt_bytes,
                            meta_type,
                            meta_bytes,
                        ),
                    )
        except Exception:
            pass

        return {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
                "checkpoint_id": checkpoint["id"],
            }
        }

    def put_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        thread_id: str = config["configurable"]["thread_id"]
        checkpoint_ns: str = config["configurable"].get("checkpoint_ns", "")
        checkpoint_id: str = config["configurable"]["checkpoint_id"]

        try:
            with db_session(register_vec=False) as conn:
                with conn.cursor() as cur:
                    for idx, (channel, value) in enumerate(writes):
                        mapped_idx = WRITES_IDX_MAP.get(channel, idx)
                        val_type, val_bytes = self.serde.dumps_typed(value)
                        cur.execute(
                            """
                            INSERT INTO langgraph_checkpoint_writes (
                                thread_id, checkpoint_ns, checkpoint_id, task_id,
                                idx, channel, value_type, value_blob, task_path
                            )
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                            ON CONFLICT (thread_id, checkpoint_ns, checkpoint_id, task_id, idx) DO NOTHING
                            """,
                            (
                                thread_id,
                                checkpoint_ns,
                                checkpoint_id,
                                task_id,
                                mapped_idx,
                                channel,
                                val_type,
                                val_bytes,
                                task_path,
                            ),
                        )
        except Exception:
            pass

    def list(
        self,
        config: Optional[RunnableConfig],
        *,
        filter: Optional[dict[str, Any]] = None,
        before: Optional[RunnableConfig] = None,
        limit: Optional[int] = None,
    ) -> Iterator[CheckpointTuple]:
        if not config:
            return iter(())
        tup = self.get_tuple(config)
        return iter([tup] if tup else [])

    def delete_thread(self, thread_id: str) -> None:
        try:
            with db_session(register_vec=False) as conn:
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM langgraph_checkpoint_writes WHERE thread_id = %s", (thread_id,))
                    cur.execute("DELETE FROM langgraph_checkpoints WHERE thread_id = %s", (thread_id,))
        except Exception:
            pass

    async def aget_tuple(self, config: RunnableConfig) -> Optional[CheckpointTuple]:
        return await asyncio.to_thread(self.get_tuple, config)

    async def aput(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        return await asyncio.to_thread(self.put, config, checkpoint, metadata, new_versions)

    async def aput_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        await asyncio.to_thread(self.put_writes, config, writes, task_id, task_path)

    async def alist(
        self,
        config: Optional[RunnableConfig],
        *,
        filter: Optional[dict[str, Any]] = None,
        before: Optional[RunnableConfig] = None,
        limit: Optional[int] = None,
    ) -> AsyncIterator[CheckpointTuple]:
        if not config:
            return
        tup = await self.aget_tuple(config)
        if tup:
            yield tup

    async def adelete_thread(self, thread_id: str) -> None:
        await asyncio.to_thread(self.delete_thread, thread_id)

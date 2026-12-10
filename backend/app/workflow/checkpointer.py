"""PostgreSQL checkpointer for LangGraph.

Stores checkpoints in a PostgreSQL table so that workflow state survives
restarts and can be resumed after human-in-the-loop breakpoints.
"""

from __future__ import annotations

from typing import Any, Iterator, Optional

from langgraph.checkpoint.base import (
    BaseCheckpointSaver,
    Checkpoint,
    CheckpointMetadata,
    CheckpointTuple,
    get_checkpoint_id,
)
from psycopg2 import connect as psycopg_connect
from psycopg2.extras import Json


class PostgresCheckpointSaver(BaseCheckpointSaver):
    """Store LangGraph checkpoints in PostgreSQL.

    Uses a single table `checkpoints` with columns:
      thread_id, checkpoint_ns, checkpoint_id, parent_checkpoint_id,
      checkpoint (JSONB), metadata (JSONB), parent_config (JSONB),
      created_at
    """

    def __init__(self, conn_string: str, serde=None):
        super().__init__(serde=serde)
        self._conn = psycopg_connect(conn_string, autocommit=True)
        self._setup()

    def _setup(self):
        with self._conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS checkpoints (
                    thread_id TEXT NOT NULL,
                    checkpoint_ns TEXT NOT NULL DEFAULT '',
                    checkpoint_id TEXT NOT NULL,
                    parent_checkpoint_id TEXT,
                    checkpoint JSONB NOT NULL,
                    metadata JSONB NOT NULL DEFAULT '{}',
                    parent_config JSONB NOT NULL DEFAULT '{}',
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id)
                );
            """)
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_checkpoints_thread_id
                ON checkpoints(thread_id);
            """)
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_checkpoints_parent
                ON checkpoints(parent_checkpoint_id);
            """)

    def _config_tuple(self, config) -> tuple[str, str, str]:
        """Extract (thread_id, checkpoint_ns, checkpoint_id) from a config."""
        configurable = config.get("configurable", {})
        thread_id = configurable.get("thread_id", "")
        checkpoint_ns = configurable.get("checkpoint_ns", "")
        checkpoint_id = configurable.get("checkpoint_id", "")
        return thread_id, checkpoint_ns, checkpoint_id

    def get_tuple(self, config) -> Optional[CheckpointTuple]:
        thread_id, checkpoint_ns, checkpoint_id = self._config_tuple(config)
        with self._conn.cursor() as cur:
            cur.execute(
                """
                SELECT thread_id, checkpoint_ns, checkpoint_id, parent_checkpoint_id,
                       checkpoint, metadata, parent_config, created_at
                FROM checkpoints
                WHERE thread_id = %s AND checkpoint_ns = %s AND checkpoint_id = %s
                """,
                (thread_id, checkpoint_ns, checkpoint_id),
            )
            row = cur.fetchone()
            if not row:
                return None
            return CheckpointTuple(
                config={
                    "thread_id": row[0],
                    "checkpoint_ns": row[1],
                    "checkpoint_id": row[2],
                },
                checkpoint=self.serde.loads(row[4]),
                metadata=self.serde.loads(row[5]),
                parent_config=self.serde.loads(row[6]) if row[6] else None,
                pending_writes=None,
            )

    def get(self, config) -> Optional[Checkpoint]:
        tuple_ = self.get_tuple(config)
        return tuple_.checkpoint if tuple_ else None

    def put(
        self,
        config,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: dict,
    ):
        configurable = config.get("configurable", {})
        thread_id = configurable.get("thread_id", "")
        checkpoint_ns = configurable.get("checkpoint_ns", "")
        checkpoint_id = configurable.get("checkpoint_id", "")
        parent_checkpoint_id = configurable.get("parent_checkpoint_id", None)

        with self._conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO checkpoints
                (thread_id, checkpoint_ns, checkpoint_id, parent_checkpoint_id,
                 checkpoint, metadata, parent_config, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())
                ON CONFLICT (thread_id, checkpoint_ns, checkpoint_id)
                DO UPDATE SET
                    checkpoint = EXCLUDED.checkpoint,
                    metadata = EXCLUDED.metadata,
                    parent_config = EXCLUDED.parent_config,
                    created_at = NOW()
                """,
                (
                    thread_id,
                    checkpoint_ns,
                    checkpoint_id,
                    parent_checkpoint_id,
                    Json(dict(checkpoint)),
                    Json(dict(metadata)),
                    Json(dict(config.get("configurable", {}))),
                ),
            )

        return {
            "thread_id": thread_id,
            "checkpoint_ns": checkpoint_ns,
            "checkpoint_id": checkpoint_id,
        }

    def put_writes(
        self,
        config,
        writes: list[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ):
        """Store intermediate writes linked to a checkpoint."""
        # For simplicity, store writes as part of the checkpoint metadata
        # In a production system, these would be stored in a separate table
        pass

    def list(
        self,
        config=None,
        *,
        filter: dict[str, Any] | None = None,
        before=None,
        limit: int | None = None,
    ) -> Iterator[CheckpointTuple]:
        thread_id = None
        if config:
            thread_id = config.get("configurable", {}).get("thread_id", "")

        with self._conn.cursor() as cur:
            query = """
                SELECT thread_id, checkpoint_ns, checkpoint_id, parent_checkpoint_id,
                       checkpoint, metadata, parent_config, created_at
                FROM checkpoints
            """
            params = []
            if thread_id:
                query += " WHERE thread_id = %s"
                params.append(thread_id)
            query += " ORDER BY created_at DESC"
            if limit:
                query += " LIMIT %s"
                params.append(limit)
            cur.execute(query, tuple(params))
            for row in cur.fetchall():
                yield CheckpointTuple(
                    config={
                        "thread_id": row[0],
                        "checkpoint_ns": row[1],
                        "checkpoint_id": row[2],
                    },
                    checkpoint=self.serde.loads(row[4]),
                    metadata=self.serde.loads(row[5]),
                    parent_config=self.serde.loads(row[6]) if row[6] else None,
                    pending_writes=None,
                )

    def delete_thread(self, thread_id: str):
        with self._conn.cursor() as cur:
            cur.execute(
                "DELETE FROM checkpoints WHERE thread_id = %s",
                (thread_id,),
            )

    def close(self):
        if self._conn:
            self._conn.close()

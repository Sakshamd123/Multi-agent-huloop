import os

import psycopg
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row
from supabase import Client, create_client

_supabase_client: Client | None = None
_checkpointer: PostgresSaver | None = None


def get_supabase() -> Client:
    global _supabase_client
    if _supabase_client is None:
        _supabase_client = create_client(
            os.environ["SUPABASE_URL"],
            os.environ["SUPABASE_SERVICE_ROLE_KEY"],
        )
    return _supabase_client


def get_checkpointer() -> PostgresSaver:
    """
    Returns a PostgresSaver bound to the same Supabase Postgres instance, so
    LangGraph interrupt()/resume state survives process restarts -- this is
    what makes the human-in-the-loop gate durable rather than in-memory.

    Built manually (not via PostgresSaver.from_conn_string) because that
    helper hardcodes prepare_threshold=0, which means "prepare a named
    server-side statement on first use" -- fine on a direct connection, but
    actively wrong through Supabase's transaction-mode pooler (Supavisor),
    where pooled backend connections get reused across unrelated client
    sessions and a leftover prepared-statement name collides
    (DuplicatePreparedStatement). prepare_threshold=None disables named
    server-side prepared statements entirely, which is pooler-safe.
    """
    global _checkpointer
    if _checkpointer is None:
        conn = psycopg.connect(
            os.environ["DATABASE_URL"],
            autocommit=True,
            prepare_threshold=None,
            row_factory=dict_row,
        )
        _checkpointer = PostgresSaver(conn)
        _checkpointer.setup()
    return _checkpointer

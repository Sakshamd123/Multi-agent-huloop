"""
Applies a random realistic schema/integrity change to the demo database so
the deployed system always has fresh activity for anyone viewing the
dashboard. DDL only -- row-level data edits aren't monitored (see
sql/schema.sql), so simulating them here would be pointless noise.

Run on a schedule (systemd timer / cron) in production.

Usage: python scripts/simulate_change.py
"""

import os
import random

import psycopg

DDL_ACTIONS = [
    "ALTER TABLE orders ADD COLUMN IF NOT EXISTS priority TEXT DEFAULT 'normal';",
    "ALTER TABLE orders DROP COLUMN IF EXISTS priority;",
    "ALTER TABLE orders ALTER COLUMN total_amount TYPE NUMERIC(12, 2);",
    "ALTER TABLE refunds ALTER COLUMN reason SET NOT NULL;",
    "ALTER TABLE refunds ALTER COLUMN reason DROP NOT NULL;",
    "ALTER TABLE inventory ALTER COLUMN reorder_threshold TYPE INTEGER;",
]


def apply_random_change() -> str:
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn, conn.cursor() as cur:
        action = random.choice(DDL_ACTIONS)
        cur.execute(action)
        conn.commit()
    return action


if __name__ == "__main__":
    print(f"simulated change applied: {apply_random_change()}")

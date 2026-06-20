"""
DB initialisation — creates SQLite tables on startup
Member 2 — Feature B, Step B1
Learning: time-series schema design, SQLite with aiosqlite
"""
import aiosqlite
from pathlib import Path

DB_PATH = Path(__file__).parent / "infra_saas.db"


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
        -- System metrics: CPU, memory, GPU, latency, errors
        CREATE TABLE IF NOT EXISTS metrics (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            ts        REAL    NOT NULL,          -- Unix timestamp
            name      TEXT    NOT NULL,          -- e.g. "cpu_pct", "mem_pct", "latency_ms"
            value     REAL    NOT NULL,
            host      TEXT    DEFAULT 'sim-01'
        );
        CREATE INDEX IF NOT EXISTS idx_metrics_ts   ON metrics(ts);
        CREATE INDEX IF NOT EXISTS idx_metrics_name ON metrics(name);

        -- Token events: every LLM call is recorded here
        CREATE TABLE IF NOT EXISTS token_events (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            ts               REAL    NOT NULL,
            request_id       TEXT    NOT NULL,
            model            TEXT    NOT NULL,
            prompt_tokens    INTEGER NOT NULL,
            completion_tokens INTEGER NOT NULL,
            api_tokens_used  INTEGER DEFAULT 0,   -- external API calls (non-LLM)
            cost_usd         REAL    NOT NULL,
            user_id          TEXT    DEFAULT 'anonymous',
            anomaly_flag     INTEGER DEFAULT 0    -- 1 if anomaly detected
        );
        CREATE INDEX IF NOT EXISTS idx_te_ts      ON token_events(ts);
        CREATE INDEX IF NOT EXISTS idx_te_user    ON token_events(user_id);
        CREATE INDEX IF NOT EXISTS idx_te_model   ON token_events(model);
        """)
        await db.commit()


async def get_db():
    return aiosqlite.connect(DB_PATH)

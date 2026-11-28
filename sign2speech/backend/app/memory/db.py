import os
import sqlite3
from pathlib import Path
from contextlib import contextmanager


# Database path
BACKEND_DIR = Path(__file__).resolve().parents[2]
RUNTIME_DIR = BACKEND_DIR / "data" / "runtime"

DB_PATH = Path(
    os.getenv("SIGN2SPEECH_DB_PATH", str(RUNTIME_DIR / "app.db"))
)


def get_connection():
    """Create a new SQLite connection."""

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(DB_PATH), timeout=30)

    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 5000")

    return conn


@contextmanager
def transaction():
    """Automatically commit or roll back database operations."""

    conn = get_connection()

    try:
        yield conn
        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


SCHEMA = """

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    display_name TEXT,
    preferred_language TEXT DEFAULT 'en',
    synthetic INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);


CREATE TABLE IF NOT EXISTS facts (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    slot TEXT NOT NULL,
    value TEXT NOT NULL,
    sensitivity TEXT NOT NULL DEFAULT 'L1'
        CHECK(sensitivity IN ('L0', 'L1', 'L2', 'L3')),
    allowed_scenarios TEXT DEFAULT '[]',
    allowed_roles TEXT DEFAULT '[]',
    source TEXT DEFAULT 'user',
    confirmed INTEGER DEFAULT 0,
    confidence REAL DEFAULT 1.0,
    valid_from TEXT,
    valid_to TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY(user_id)
        REFERENCES users(id) ON DELETE CASCADE
);


CREATE TABLE IF NOT EXISTS contacts (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    name TEXT NOT NULL,
    relationship TEXT,
    phone TEXT,
    is_emergency INTEGER DEFAULT 0,
    sensitivity TEXT DEFAULT 'L2',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY(user_id)
        REFERENCES users(id) ON DELETE CASCADE
);


CREATE TABLE IF NOT EXISTS kg_nodes (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    node_type TEXT NOT NULL,
    label TEXT NOT NULL,
    properties TEXT DEFAULT '{}',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY(user_id)
        REFERENCES users(id) ON DELETE CASCADE
);


CREATE TABLE IF NOT EXISTS kg_edges (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    relation TEXT NOT NULL,
    object_id TEXT NOT NULL,
    sensitivity TEXT DEFAULT 'L1',
    allowed_scenarios TEXT DEFAULT '[]',
    allowed_roles TEXT DEFAULT '[]',
    consent_scope TEXT,
    source TEXT DEFAULT 'user',
    confidence REAL DEFAULT 1.0,
    valid_from TEXT,
    valid_to TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY(user_id)
        REFERENCES users(id) ON DELETE CASCADE,

    FOREIGN KEY(subject_id)
        REFERENCES kg_nodes(id) ON DELETE CASCADE,

    FOREIGN KEY(object_id)
        REFERENCES kg_nodes(id) ON DELETE CASCADE
);


CREATE TABLE IF NOT EXISTS personas (
    user_id TEXT PRIMARY KEY,
    preferred_language TEXT DEFAULT 'en',
    speaking_style TEXT DEFAULT 'short and polite',
    style_samples TEXT DEFAULT '[]',
    style_stats TEXT DEFAULT '{}',
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY(user_id)
        REFERENCES users(id) ON DELETE CASCADE
);


CREATE TABLE IF NOT EXISTS contexts (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    scenario TEXT NOT NULL,
    partner_role TEXT,
    purpose TEXT,
    status TEXT DEFAULT 'upcoming',
    filled_slots TEXT DEFAULT '{}',
    allowed_fact_ids TEXT DEFAULT '[]',
    prepared_messages TEXT DEFAULT '[]',
    scheduled_at TEXT,
    activated_at TEXT,
    ended_at TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY(user_id)
        REFERENCES users(id) ON DELETE CASCADE
);


CREATE TABLE IF NOT EXISTS phrase_packs (
    id TEXT PRIMARY KEY,
    scenario TEXT NOT NULL,
    partner_role TEXT,
    language TEXT NOT NULL,
    question TEXT NOT NULL,
    reply_template TEXT NOT NULL,
    slot TEXT,
    dialogue_act TEXT,
    required_facts TEXT DEFAULT '[]',
    required_context_slots TEXT DEFAULT '[]',
    sensitivity TEXT DEFAULT 'L0',
    needs_confirm INTEGER DEFAULT 0,
    intent_group TEXT,
    source TEXT DEFAULT 'pack'
);


CREATE TABLE IF NOT EXISTS conversation_history (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    session_id TEXT,
    context_id TEXT,
    scenario TEXT,
    partner_role TEXT,
    language TEXT DEFAULT 'en',
    question TEXT NOT NULL,
    reply TEXT NOT NULL,
    slot TEXT,
    dialogue_act TEXT,
    evidence_ids TEXT DEFAULT '[]',
    sensitivity TEXT DEFAULT 'L0',
    source TEXT DEFAULT 'user',
    weight REAL DEFAULT 1.0,
    times_accepted INTEGER DEFAULT 0,
    times_edited INTEGER DEFAULT 0,
    times_ignored INTEGER DEFAULT 0,
    times_not_relevant INTEGER DEFAULT 0,
    valid_from TEXT,
    valid_to TEXT,
    metadata TEXT DEFAULT '{}',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY(user_id)
        REFERENCES users(id) ON DELETE CASCADE,

    FOREIGN KEY(context_id)
        REFERENCES contexts(id) ON DELETE SET NULL
);


CREATE TABLE IF NOT EXISTS turns (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    session_id TEXT,
    context_id TEXT,
    question TEXT NOT NULL,
    rewritten_question TEXT,
    scenario TEXT,
    partner_role TEXT,
    language TEXT DEFAULT 'en',
    slot TEXT,
    dialogue_act TEXT,
    suggestions TEXT DEFAULT '[]',
    evidence TEXT DEFAULT '[]',
    debug_info TEXT DEFAULT '{}',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY(user_id)
        REFERENCES users(id) ON DELETE CASCADE
);


CREATE TABLE IF NOT EXISTS choices (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    turn_id TEXT NOT NULL,
    suggestion_id TEXT,
    action TEXT NOT NULL,
    original_text TEXT,
    final_text TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY(user_id)
        REFERENCES users(id) ON DELETE CASCADE,

    FOREIGN KEY(turn_id)
        REFERENCES turns(id) ON DELETE CASCADE
);


CREATE TABLE IF NOT EXISTS learned_proposals (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    slot TEXT NOT NULL,
    proposed_value TEXT NOT NULL,
    sensitivity TEXT DEFAULT 'L1',
    evidence_ids TEXT DEFAULT '[]',
    confidence REAL DEFAULT 0.0,
    status TEXT DEFAULT 'pending'
        CHECK(status IN ('pending', 'approved', 'rejected')),
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    reviewed_at TEXT,

    FOREIGN KEY(user_id)
        REFERENCES users(id) ON DELETE CASCADE
);


CREATE TABLE IF NOT EXISTS consent (
    user_id TEXT NOT NULL,
    consent_key TEXT NOT NULL,
    granted INTEGER DEFAULT 0,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY(user_id, consent_key),

    FOREIGN KEY(user_id)
        REFERENCES users(id) ON DELETE CASCADE
);


CREATE TABLE IF NOT EXISTS scenario_scripts (
    scenario TEXT PRIMARY KEY,
    script TEXT NOT NULL,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);


CREATE INDEX IF NOT EXISTS idx_facts_user_slot
ON facts(user_id, slot);


CREATE INDEX IF NOT EXISTS idx_kg_subject
ON kg_edges(user_id, subject_id, relation);


CREATE INDEX IF NOT EXISTS idx_kg_object
ON kg_edges(user_id, object_id);


CREATE INDEX IF NOT EXISTS idx_history_user_scenario
ON conversation_history(user_id, scenario);


CREATE INDEX IF NOT EXISTS idx_history_user_slot
ON conversation_history(user_id, slot);


CREATE INDEX IF NOT EXISTS idx_phrases_lookup
ON phrase_packs(scenario, language, slot);


CREATE INDEX IF NOT EXISTS idx_contexts_status
ON contexts(user_id, status);


CREATE INDEX IF NOT EXISTS idx_turns_session
ON turns(user_id, session_id);


CREATE INDEX IF NOT EXISTS idx_choices_turn
ON choices(turn_id);


CREATE INDEX IF NOT EXISTS idx_learned_status
ON learned_proposals(user_id, status);

"""


def init_db():
    """Initialize all required database tables and indexes."""

    with transaction() as conn:
        conn.executescript(SCHEMA)

    return DB_PATH


def list_tables():
    """Return all application tables."""

    with transaction() as conn:
        rows = conn.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """).fetchall()

    return [row["name"] for row in rows]


def database_stats():
    """Return the number of records in each table."""

    stats = {}

    with transaction() as conn:

        tables = conn.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """).fetchall()

        for table in tables:
            name = table["name"]
            safe_name = name.replace('"', '""')

            count = conn.execute(
                f'SELECT COUNT(*) FROM "{safe_name}"'
            ).fetchone()[0]

            stats[name] = count

    return stats


if __name__ == "__main__":

    path = init_db()

    print("\nDatabase initialized successfully!")
    print(f"Database path: {path}")

    print("\nCreated tables:")

    for table in list_tables():
        print(f"  - {table}")

    print(f"\nTotal tables: {len(list_tables())}")

    print("\nDatabase statistics:")

    for table, count in database_stats().items():
        print(f"  {table}: {count} records")
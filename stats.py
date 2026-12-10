"""Registro de uso del bot en SQLite (sin dependencias externas).

Guarda:
- Usuarios únicos que han interactuado (message, comando, click, mención).
- Altas/bajas del bot en chats (update `my_chat_member`) y estado actual.

Telegram no almacena estos datos: viven en el fichero SQLite del servidor
donde corre el bot.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id      INTEGER PRIMARY KEY,
    first_seen   TEXT NOT NULL,
    last_seen    TEXT NOT NULL,
    interactions INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS chats (
    chat_id    INTEGER PRIMARY KEY,
    title      TEXT,
    status     TEXT NOT NULL,
    first_seen  TEXT NOT NULL,
    last_seen   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS member_events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    ts         TEXT NOT NULL,
    chat_id    INTEGER NOT NULL,
    title      TEXT,
    old_status TEXT,
    new_status TEXT,
    actor_id   INTEGER
);
"""

# Estados "activos" de pertenencia del bot a un chat.
_ACTIVE = ("member", "administrator", "restricted", "creator")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Stats:
    """Acceso simple y monohilo al SQLite de estadísticas."""

    def __init__(self, path: str | Path):
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(p))
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def record_interaction(self, user_id: int) -> None:
        now = _now()
        self._conn.execute(
            "INSERT INTO users (user_id, first_seen, last_seen, interactions) "
            "VALUES (?, ?, ?, 1) "
            "ON CONFLICT(user_id) DO UPDATE SET "
            "  last_seen = excluded.last_seen, interactions = interactions + 1",
            (user_id, now, now),
        )
        self._conn.commit()

    def record_member_change(
        self,
        chat_id: int,
        title: str,
        old_status: str,
        new_status: str,
        actor_id: int | None,
        ts: str | None = None,
    ) -> None:
        now = ts or _now()
        self._conn.execute(
            "INSERT INTO member_events "
            "(ts, chat_id, title, old_status, new_status, actor_id) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (now, chat_id, title, old_status, new_status, actor_id),
        )
        self._conn.execute(
            "INSERT INTO chats (chat_id, title, status, first_seen, last_seen) "
            "VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(chat_id) DO UPDATE SET "
            "  title = excluded.title, status = excluded.status, "
            "  last_seen = excluded.last_seen",
            (chat_id, title, new_status, now, now),
        )
        self._conn.commit()

    def summary(self) -> dict:
        def one(sql: str) -> int:
            return int(self._conn.execute(sql).fetchone()[0])

        return {
            "users": one("SELECT COUNT(*) FROM users"),
            "interactions": one(
                "SELECT COALESCE(SUM(interactions), 0) FROM users"
            ),
            "active_chats": one(
                f"SELECT COUNT(*) FROM chats WHERE status IN {_ACTIVE}"
            ),
            "added": one(
                "SELECT COUNT(*) FROM member_events WHERE "
                "new_status IN ('member','administrator') "
                "AND old_status IN ('left','kicked')"
            ),
            "removed": one(
                "SELECT COUNT(*) FROM member_events WHERE "
                "new_status IN ('left','kicked')"
            ),
        }

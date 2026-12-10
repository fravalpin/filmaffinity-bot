"""Configuración: carga el token desde .env (no versionado)."""

from __future__ import annotations

import os
from pathlib import Path


def _load_env() -> None:
    path = Path(__file__).parent / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())


_load_env()

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
BOT_USERNAME = os.environ.get("TELEGRAM_BOT_USERNAME", "filmaffinity_search_bot")

# Ruta del SQLite de estadísticas (usuarios y altas/bajas).
# Vacío = usa el fichero por defecto (./data.db junto al código).
STATS_DB = os.environ.get("STATS_DB", "").strip() or str(
    Path(__file__).parent / "data.db"
)

# Usuario (id de Telegram) autorizado para /stats. Vacío = sin restricción.
_admin = os.environ.get("TELEGRAM_ADMIN_ID", "").strip()
ADMIN_USER_ID = int(_admin) if _admin else 0

"""Modelos de datos del bot de FilmAffinity."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class SearchResult:
    """Un resultado de la búsqueda por título."""

    title: str
    year: str | None = None
    rating: str | None = None  # ej. "8,0" (server-side, en la búsqueda)
    votes: str | None = None  # ej. "161.960"
    url: str | None = None


@dataclass
class Film:
    """Ficha de una película (datos disponibles en el HTML servidor)."""

    title: str | None = None
    original_title: str | None = None
    year: str | None = None
    duration: str | None = None
    country: str | None = None
    directors: list[str] = field(default_factory=list)
    cast: list[str] = field(default_factory=list)
    genres: list[str] = field(default_factory=list)
    synopsis: str | None = None
    poster: str | None = None
    url: str | None = None

"""Cliente de scraping de FilmAffinity.

FilmAffinity no expone API pública, así que parseamos el HTML que sirve
(server-side). Nota importante: en la página de ficha la *nota* se rellena
por JavaScript (el `<div class="avg">` llega vacío) y su endpoint JS está
protegido por Cloudflare (403). Por eso la nota se obtiene de la página de
búsqueda, donde sí viene renderizada en servidor, y no de la ficha.
"""

from __future__ import annotations

from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from models import Film, SearchResult

BASE_URL = "https://www.filmaffinity.com"
SEARCH_URL = f"{BASE_URL}/es/search.php"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

DEFAULT_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept-Language": "es-ES,es;q=0.9",
    "Accept": "text/html,application/xhtml+xml,text/html;q=0.9,*/*;q=0.8",
}


class FilmAffinityError(Exception):
    """Error base del cliente."""


def _text(el) -> str | None:
    """Texto limpio de un elemento, o None si está vacío/ausente."""
    if el is None:
        return None
    s = el.get_text(" ", strip=True)
    return s or None


def _normalize(s: str | None) -> str | None:
    """Elimina espacios no separables y colapsa espacios."""
    if s is None:
        return None
    return " ".join(s.replace("\xa0", " ").split()) or None


def parse_search(html: str, limit: int = 3) -> list[SearchResult]:
    """Extrae los resultados de la página de búsqueda.

    Cada resultado es un `<div class="item-search">` con título (`mc-title`),
    año (`mc-year`), nota (`avg`), votos (`count`) y enlace a la ficha.
    Se saltan los bloques de plantilla/modales que no llevan título.
    """
    soup = BeautifulSoup(html, "html.parser")
    results: list[SearchResult] = []
    for item in soup.select("div.item-search"):
        link = item.select_one(".mc-title a")
        if link is None:
            continue
        href = link.get("href")
        results.append(
            SearchResult(
                title=_text(link) or "",
                year=_text(item.select_one(".mc-year")),
                rating=_text(item.select_one(".avg")),
                votes=_text(item.select_one(".count")),
                url=urljoin(BASE_URL, href) if href else None,
            )
        )
        if len(results) >= limit:
            break
    return results


def _meta_table(soup: BeautifulSoup) -> dict[str, BeautifulSoup]:
    """Diccionario {etiqueta: dd} de los pares <dt>/<dd> de la ficha."""
    table: dict[str, BeautifulSoup] = {}
    for dt in soup.find_all("dt"):
        dd = dt.find_next_sibling("dd")
        if dd is not None:
            table[dt.get_text(" ", strip=True)] = dd
    return table


def _split_names(text: str | None) -> list[str]:
    """Divide nombres por coma (fallback cuando no hay itemprops)."""
    if not text:
        return []
    return [n.strip() for n in text.split(",") if n.strip()]


def parse_film(html: str, url: str | None = None) -> Film:
    """Extrae la ficha de una película.

    Título, director, reparto, año, duración, país, género y sinopsis están
    renderizados en servidor. El póster sale de `og:image` (lo mismo que usa
    Telegram para la previsualización del enlace).
    """
    soup = BeautifulSoup(html, "html.parser")

    title_el = soup.select_one("#main-title span[itemprop='name']")
    title = _text(title_el)

    meta = _meta_table(soup)

    directors = [
        _text(n) or ""
        for n in soup.select("dd.directors span[itemprop='director'] span[itemprop='name']")
    ]
    cast = [
        _text(n) or ""
        for n in soup.select("dd.card-cast-debug li[itemprop='actor'] [itemprop='name']")
    ]
    genres = [_text(g) or "" for g in soup.select("dd.card-genres span[itemprop='genre']")]

    # Fallbacks por si cambian las clases CSS.
    if not directors:
        directors = _split_names(_meta_text(meta, "Dirección"))
    if not cast:
        cast = _split_names(_meta_text(meta, "Reparto"))
    if not genres:
        genres = _split_names(_meta_text(meta, "Género"))

    og_image = soup.find("meta", property="og:image")
    poster = og_image.get("content") if og_image else None

    return Film(
        title=title,
        original_title=_normalize(_meta_text(meta, "Título original")),
        year=_normalize(_meta_text(meta, "Año")),
        duration=_normalize(_meta_text(meta, "Duración")),
        country=_normalize(_meta_text(meta, "País")),
        directors=directors,
        cast=cast,
        genres=genres,
        synopsis=_normalize(_meta_text(meta, "Sinopsis")),
        poster=poster,
        url=url,
    )


def _meta_text(meta: dict[str, BeautifulSoup], label: str) -> str | None:
    dd = meta.get(label)
    return _text(dd) if dd is not None else None


class FilmAffinityClient:
    """Cliente HTTP con métodos `search` y `film`."""

    def __init__(self, timeout: float = 15.0, headers: dict | None = None):
        self._client = httpx.Client(
            headers=headers or DEFAULT_HEADERS,
            timeout=timeout,
            follow_redirects=True,
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "FilmAffinityClient":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def search(self, query: str, limit: int = 3) -> list[SearchResult]:
        resp = self._client.get(SEARCH_URL, params={"stext": query, "stype": "title"})
        resp.raise_for_status()
        return parse_search(resp.text, limit=limit)

    def film(self, url: str) -> Film:
        resp = self._client.get(url)
        resp.raise_for_status()
        return parse_film(resp.text, url=url)

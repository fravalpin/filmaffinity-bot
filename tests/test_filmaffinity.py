"""Tests de los parsers contra HTML real de FilmAffinity (guardado como fixture).

No tocan la red: los fixtures son páginas reales descargadas una vez, de modo
que si FilmAffinity cambia el HTML, estos tests lo detectan al actualizar el
fixture.
"""

from filmaffinity import parse_film, parse_search


def test_parse_search_extrae_el_primer_resultado(read_fixture):
    results = parse_search(read_fixture("search_inception.html"))
    assert results, "no se extrajo ningún resultado de búsqueda"

    first = results[0]
    assert first.title == "Origen"
    assert first.year == "2010"
    assert first.rating == "8,0"
    assert first.votes == "161.960"
    assert first.url is not None and first.url.endswith("/film971380.html")


def test_parse_search_respeta_el_limite(read_fixture):
    results = parse_search(read_fixture("search_inception.html"), limit=3)
    assert 1 <= len(results) <= 3


def test_parse_search_sin_limite_devuelve_todos(read_fixture):
    results = parse_search(read_fixture("search_inception.html"), limit=50)
    assert len(results) > 1  # "inception" devuelve varios títulos


def test_parse_film_extrae_la_ficha_completa(read_fixture):
    film = parse_film(
        read_fixture("film_inception.html"),
        url="https://www.filmaffinity.com/es/film971380.html",
    )

    assert film.title == "Origen"
    assert film.original_title == "Inception"
    assert film.year == "2010"
    assert film.duration == "148 min."
    assert film.country == "Estados Unidos"
    assert "Christopher Nolan" in film.directors
    assert "Leonardo DiCaprio" in film.cast
    assert "Ciencia ficción" in film.genres
    assert film.synopsis and "Dom Cobb" in film.synopsis
    assert film.poster and film.poster.startswith("https://pics.filmaffinity.com/")
    assert film.url and film.url.endswith("/film971380.html")

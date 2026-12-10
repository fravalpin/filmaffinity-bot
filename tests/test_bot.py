"""Tests de las funciones puras del bot (sin red ni Telegram)."""

from types import SimpleNamespace

from bot import _ficha_text, extract_query
from models import Film


def _entity(type_: str, offset: int, length: int, username: str | None = None):
    user = SimpleNamespace(username=username) if username else None
    return SimpleNamespace(type=type_, offset=offset, length=length, user=user)


def _msg(text: str, entities):
    return SimpleNamespace(text=text, caption=None, entities=entities)


def test_extract_query_mencion_al_inicio():
    msg = _msg(
        "@filmaffinity_search_bot Inception",
        [_entity("mention", 0, len("@filmaffinity_search_bot"))],
    )
    assert extract_query(msg) == "Inception"


def test_extract_query_mencion_con_resto_de_texto():
    text = "mira @filmaffinity_search_bot El padrino"
    off = text.index("@filmaffinity_search_bot")
    msg = _msg(text, [_entity("mention", off, len("@filmaffinity_search_bot"))])
    assert extract_query(msg) == "mira El padrino"


def test_extract_query_ignora_otro_bot():
    msg = _msg(
        "@otro_bot Inception",
        [_entity("mention", 0, len("@otro_bot"))],
    )
    assert extract_query(msg) is None


def test_extract_query_sin_mencion():
    msg = _msg("Inception", [])
    assert extract_query(msg) is None


def test_extract_query_text_mention():
    text = "hola Inception"
    # text_mention: el texto real de la mención se decide por la entidad (aquí
    # cubre "hola" simulando que esa zona era la mención al bot).
    msg = _msg(text, [_entity("text_mention", 0, 4, username="filmaffinity_search_bot")])
    assert extract_query(msg) == "Inception"


def test_ficha_text_completa():
    film = Film(
        title="El padrino",
        year="1972",
        directors=["Francis Ford Coppola"],
        url="https://www.filmaffinity.com/es/film809297.html",
    )
    text = _ficha_text(film, "9,0", "179.208")
    assert "El padrino" in text
    assert "1972" in text
    assert "9,0" in text
    assert "179.208 votos" in text
    assert "Francis Ford Coppola" in text
    assert "film809297.html" in text


def test_ficha_text_sin_nota_ni_director():
    film = Film(title="X", url="https://www.filmaffinity.com/es/film1.html")
    text = _ficha_text(film, None, None)
    assert "⭐" not in text
    assert "🎥" not in text
    assert "film1.html" in text

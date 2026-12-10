"""Bot de Telegram: busca películas en FilmAffinity y devuelve su ficha.

Flujo:
- En privado, cualquier texto es el título a buscar.
- En grupo, solo reacciona cuando lo mencionan (`@bot Título`) o con `/buscar`.
- Un resultado -> ficha directa; varios -> hasta 3 botones inline.
- La nota (rating) viene del resultado de búsqueda: en la ficha se carga por
  JS detrás de Cloudflare (ver filmaffinity.py).
"""

from __future__ import annotations

import asyncio
import logging
import time
from itertools import count

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatType, MessageEntityType, ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    ChatMemberHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    TypeHandler,
    filters,
)

from config import ADMIN_USER_ID, BOT_USERNAME, STATS_DB, TELEGRAM_BOT_TOKEN
from filmaffinity import FilmAffinityClient
from models import SearchResult
from stats import Stats

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO
)
logger = logging.getLogger("filmaffinity_bot")

client = FilmAffinityClient()

_stats: Stats | None = None


def stats() -> Stats:
    """Singleton del registro de estadísticas (inicialización perezosa)."""
    global _stats
    if _stats is None:
        _stats = Stats(STATS_DB)
    return _stats

_search_counter = count()
SEARCH_TTL = 60 * 60  # 1 hora
MAX_CACHED = 100


# ---------- utilidades ----------

def _strip_entity(text: str, offset: int, length: int) -> str | None:
    raw = text[:offset] + text[offset + length:]
    return " ".join(raw.split()) or None


def extract_query(message) -> str | None:
    """Devuelve el texto de un mensaje de grupo que menciona al bot, o None."""
    text = message.text or message.caption or ""
    if not text:
        return None
    for ent in message.entities or []:
        if ent.type == MessageEntityType.MENTION:
            mention = text[ent.offset:ent.offset + ent.length].lstrip("@")
            if mention.lower() == BOT_USERNAME.lower():
                return _strip_entity(text, ent.offset, ent.length)
        elif ent.type == MessageEntityType.TEXT_MENTION:
            if (
                ent.user
                and ent.user.username
                and ent.user.username.lower() == BOT_USERNAME.lower()
            ):
                return _strip_entity(text, ent.offset, ent.length)
    return None


def store_results(
    context: ContextTypes.DEFAULT_TYPE, results: list[SearchResult]
) -> str:
    """Guarda resultados para resolver el callback; devuelve un id corto."""
    sid = str(next(_search_counter))
    cache = context.bot_data.setdefault("searches", {})
    now = time.time()
    cache[sid] = (now, results)
    for key in [k for k, (ts, _) in cache.items() if now - ts > SEARCH_TTL]:
        cache.pop(key, None)
    while len(cache) > MAX_CACHED:
        oldest = min(cache, key=lambda k: cache[k][0])
        cache.pop(oldest, None)
    return sid


def get_results(
    context: ContextTypes.DEFAULT_TYPE, sid: str
) -> list[SearchResult] | None:
    entry = context.bot_data.get("searches", {}).get(sid)
    if entry is None:
        return None
    ts, results = entry
    if time.time() - ts > SEARCH_TTL:
        context.bot_data["searches"].pop(sid, None)
        return None
    return results


# ---------- ficha ----------

def _ficha_text(film, rating: str | None, votes: str | None) -> str:
    lines = []
    title = film.title or film.original_title or ""
    header = f"🎬 *{title}*"
    if film.year:
        header += f" ({film.year})"
    lines.append(header)
    if rating:
        line = f"⭐ *{rating}*"
        if votes:
            line += f" · {votes} votos"
        lines.append(line)
    if film.directors:
        lines.append("🎥 " + ", ".join(film.directors))
    if film.url:
        lines.append(film.url)
    return "\n".join(lines)


async def send_ficha(
    chat_id: int, context: ContextTypes.DEFAULT_TYPE, result: SearchResult
) -> None:
    if not result.url:
        return
    film = await asyncio.to_thread(client.film, result.url)
    text = _ficha_text(film, result.rating, result.votes)
    # El enlace en el mensaje activa la previsualización de Telegram (póster,
    # título y descripción vía og: tags), igual que al pegar la URL.
    await context.bot.send_message(
        chat_id=chat_id, text=text, parse_mode=ParseMode.MARKDOWN
    )


async def handle_query(
    update: Update, context: ContextTypes.DEFAULT_TYPE, query: str
) -> None:
    query = query.strip()
    if not query:
        await update.effective_message.reply_text("¿Qué película buscas?")
        return
    try:
        results = await asyncio.to_thread(client.search, query, 3)
    except Exception:
        logger.exception("Error buscando %r", query)
        await update.effective_message.reply_text(
            "No pude consultar FilmAffinity ahora. Prueba en un momento."
        )
        return
    if not results:
        await update.effective_message.reply_text(f"No encontré nada para “{query}”.")
        return
    if len(results) == 1:
        await send_ficha(update.effective_chat.id, context, results[0])
        return
    sid = store_results(context, results)
    keyboard = [
        [InlineKeyboardButton(f"{r.title} ({r.year})", callback_data=f"pick:{sid}:{i}")]
        for i, r in enumerate(results)
    ]
    await update.effective_message.reply_text(
        "Varios resultados. ¿Cuál quieres?", reply_markup=InlineKeyboardMarkup(keyboard)
    )


# ---------- handlers ----------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "Busco películas en FilmAffinity.\n\n"
        "• En privado: escríbeme el título.\n"
        "• En un grupo: mencióname + título (ej. @filmaffinity_search_bot Inception).\n"
        "• O usa /buscar <título>."
    )


async def track_update(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Cuenta cada interacción (mensaje, comando, click) como usuario activo."""
    if update.effective_user is not None:
        stats().record_interaction(update.effective_user.id)


async def on_member_update(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Registra altas/bajas/cambios de rol del bot en chats."""
    cu = update.my_chat_member
    old = cu.old_chat_member.status
    new = cu.new_chat_member.status
    chat = cu.chat
    title = chat.title or chat.first_name or str(chat.id)
    actor = cu.from_user.id if cu.from_user else None
    stats().record_member_change(chat.id, title, old, new, actor)
    logger.info("ChatMember %s (%s): %s -> %s", chat.id, title, old, new)


async def stats_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if ADMIN_USER_ID and update.effective_user.id != ADMIN_USER_ID:
        await update.effective_message.reply_text(
            "No tienes permiso para ver las estadísticas."
        )
        return
    s = stats().summary()
    text = (
        "📊 *Estadísticas del bot*\n"
        f"• Usuarios únicos: {s['users']}\n"
        f"• Interacciones: {s['interactions']}\n"
        f"• Chats activos: {s['active_chats']}\n"
        f"• Añadido a chats: {s['added']}\n"
        f"• Eliminado de chats: {s['removed']}"
    )
    await update.effective_message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


async def buscar(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = " ".join(context.args).strip()
    if not query:
        await update.effective_message.reply_text("Uso: /buscar <título>")
        return
    await handle_query(update, context, query)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.effective_message
    if msg.chat.type == ChatType.PRIVATE:
        query = (msg.text or msg.caption or "").strip()
    else:
        query = extract_query(msg)
        if query is None:
            return  # no nos mencionan
    if query:
        await handle_query(update, context, query)


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    cb = update.callback_query
    await cb.answer()
    data = cb.data or ""
    parts = data.split(":")
    if len(parts) != 3 or parts[0] != "pick":
        return
    _, sid, idx = parts
    results = get_results(context, sid)
    if results is None:
        await cb.edit_message_text("Esa búsqueda ha caducado. Vuelve a intentarlo.")
        return
    try:
        result = results[int(idx)]
    except (ValueError, IndexError):
        return
    await cb.edit_message_reply_markup(reply_markup=None)
    await send_ficha(update.effective_chat.id, context, result)


async def post_shutdown(application: Application) -> None:
    client.close()
    if _stats is not None:
        _stats.close()


def main() -> None:
    if not TELEGRAM_BOT_TOKEN:
        raise SystemExit("Falta TELEGRAM_BOT_TOKEN en .env")
    app = (
        Application.builder()
        .token(TELEGRAM_BOT_TOKEN)
        .post_shutdown(post_shutdown)
        .build()
    )
    app.add_handler(TypeHandler(Update, track_update), group=-1)
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("buscar", buscar))
    app.add_handler(CommandHandler("stats", stats_cmd))
    app.add_handler(
        ChatMemberHandler(on_member_update, ChatMemberHandler.MY_CHAT_MEMBER)
    )
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    logger.info("Arrancando bot @%s", BOT_USERNAME)
    app.run_polling()


if __name__ == "__main__":
    main()

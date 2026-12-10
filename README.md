# filmaffinity-bot

Bot de Telegram que, al ser mencionado junto al título de una película,
la busca en [FilmAffinity](https://www.filmaffinity.com) y devuelve una ficha
(nombre, nota, director y enlace). Si la búsqueda devuelve varios resultados,
muestra hasta 3 opciones para elegir.

> FilmAffinity no tiene API pública: el bot hace scraping del HTML que sirve
> en servidor. Sin afiliación con FilmAffinity.

🤖 **Probar el bot:** [t.me/filmaffinity_search_bot](https://t.me/filmaffinity_search_bot) — funciona desde el móvil y desde el ordenador.

## Estado

- ✅ Scraper (`filmaffinity.py` + `models.py`) con tests sobre HTML real.
- ✅ Bot de Telegram: `/buscar`, mención en grupos, selección por botones y ficha.
- ✅ Estadísticas de uso (SQLite): usuarios únicos y altas/bajas en chats (`/stats`).
- 🚧 Robustez: rate limiting, reintentos y persistencia (systemd).

## Flujo previsto

1. En un chat o grupo se menciona al bot seguido del título: `@tu_bot Inception`.
2. El bot busca en FilmAffinity.
   - 0 resultados → avisa de que no encontró nada.
   - 1 resultado → envía la ficha directamente.
   - Varios → muestra hasta 3 botones inline para elegir.
3. Al elegir, envía la ficha: póster, nombre, nota, director y enlace
   (el enlace activa la previsualización de Telegram, igual que al pegar la URL).

## Estructura

```
filmaffinity-bot/
  filmaffinity.py   # cliente de scraping (search + film)
  models.py         # dataclasses SearchResult / Film
  tests/            # tests con fixtures de HTML real
    fixtures/       # páginas reales guardadas
  requirements.txt
```

## Desarrollo

```bash
uv venv .venv
uv pip install -p .venv/bin/python -r requirements.txt -r requirements-dev.txt
.venv/bin/python -m pytest
```

Para refrescar los fixtures (solo cuando cambie el HTML de FilmAffinity):

```bash
curl -sL -A "Mozilla/5.0 ..." "https://www.filmaffinity.com/es/search.php?stext=inception&stype=title" -o tests/fixtures/search_inception.html
curl -sL -A "Mozilla/5.0 ..." "https://www.filmaffinity.com/es/film971380.html" -o tests/fixtures/film_inception.html
```

## Ejecutar el bot

1. Copia `.env.example` a `.env` y pon tu token (de @BotFather):

   ```
   TELEGRAM_BOT_TOKEN=123456:ABC-DEF...
   TELEGRAM_BOT_USERNAME=tu_bot
   ```

2. Instala y arranca:

   ```bash
   uv venv .venv
   uv pip install -p .venv/bin/python -r requirements.txt
   .venv/bin/python bot.py
   ```

Uso:

- `/start` → ayuda.
- `/buscar <título>` → busca en cualquier chat.
- En privado: escribe directamente el título.
- En grupo: `@tu_bot <título>` (el bot solo ve los mensajes donde lo mencionan).

## Estadísticas de uso

El bot registra en un SQLite local (`data.db`, no versionado):

- **Usuarios únicos** y nº de interacciones (mensajes, comandos, clicks).
- **Altas/bajas en chats** (update `my_chat_member`): cuándo añaden o quitan al
  bot de un grupo, y su estado actual.

Comando `/stats` (solo el administrador definido por `TELEGRAM_ADMIN_ID`):
usuarios únicos, interacciones, chats activos y nº de altas/bajas.

Telegram no guarda estos datos: viven en el fichero SQLite del servidor donde
corre el bot.

## Limitaciones y riesgos

- **Nota (rating):** en la página de ficha se rellena por JavaScript y su
  endpoint está protegido por Cloudflare (403). Por eso la nota se toma de la
  página de búsqueda (renderizada en servidor) y no de la ficha.
- **HTML cambiante:** los parsers están aislados en `filmaffinity.py` y
  cubiertos por tests con fixtures reales; ante un rediseño, se refrescan los
  fixtures y se ajustan los selectores.
- **Rate limits / bloqueos:** FilmAffinity puede limitar o bloquear peticiones
  agresivas. Pendiente de añadir: caché, rate limiting y reintentos con
  backoff (milestone de robustez).

## Roadmap

1. ✅ Scraper + tests.
2. Bot mínimo en DM (`/buscar <título>`).
3. Mención en grupos + selección por botones inline.
4. Ficha + enlace.
5. Robustez: caché, rate limiting, reintentos, logging.

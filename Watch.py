"""Watchtower: هشدار قیمت، تغییر صفحه و پیدا شدن کلمه."""
import asyncio
import hashlib
import ipaddress
import logging
import re
from urllib.parse import urljoin, urlsplit

import httpx
from telegram import InlineKeyboardButton as Btn, InlineKeyboardMarkup as Kb, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

log = logging.getLogger("watch")
COINS = {"btc": "bitcoin", "eth": "ethereum", "ton": "the-open-network", "sol": "solana",
         "doge": "dogecoin", "gold": "pax-gold"}  # gold: توکن هم‌ارز اونس طلا
LIMIT = 10  # حداکثر دیده‌بان هر نفر
run = None  # تابع دیتابیس از bot.py


async def is_public(url: str) -> bool:
    """آدرس‌های داخلی سرور نباید خوانده شوند."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return False
    try:
        found = await asyncio.get_running_loop().getaddrinfo(parts.hostname, None)
        return all(ipaddress.ip_address(f[4][0]).is_global for f in found)
    except (OSError, ValueError):
        return False


async def page_text(url: str) -> str:
    async with httpx.AsyncClient(timeout=20, headers={"User-Agent": "Mozilla/5.0"}) as client:
        for _ in range(5):
            if not await is_public(url):
                raise ValueError("blocked address")
            async with client.stream("GET", url) as r:
                if r.is_redirect:
                    url = urljoin(url, r.headers["location"])
                    continue
                r.raise_for_status()
                body = b""
                async for chunk in r.aiter_bytes():
                    body += chunk
                    if len(body) > 2_000_000:
                        break
            html = body.decode(r.encoding or "utf-8", errors="ignore")
            html = re.sub(r"(?is)<(script|style).*?</\1>", " ", html)
            return " ".join(re.sub(r"<[^>]+>", " ", html).split())
    raise ValueError("too many redirects")


async def prices(ids: set) -> dict:
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get("https://api.coingecko.com/api/v3/simple/price",
                             params={"ids": ",".join(ids), "vs_currencies": "usd"})
        r.raise_for_status()
    return {k: v["usd"] for k, v in r.json().items()}


def page_state(text: str, word: str) -> str:
    if word:
        return "1" if word.lower() in text.lower() else "0"
    return hashlib.sha256(text.encode()).hexdigest()


def full(user: int) -> bool:
    return run("SELECT COUNT(*) FROM watches WHERE user = ?", user)[0][0] >= LIMIT


def add(user: int, kind: str, target: str, word: str, state: str):
    run("INSERT INTO watches (user, kind, target, word, state) VALUES (?, ?, ?, ?, ?)",
        user, kind, target, word, state)


async def watch(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg, user = update.message, update.effective_user.id
    if not context.args or full(user):
        await msg.reply_text(f"مثال: /watch https://example.com کلمه\n(حداکثر {LIMIT} تا)")
        return
    url, word = context.args[0], " ".join(context.args[1:])
    try:
        state = page_state(await page_text(url), word)
    except Exception as e:
        log.info("watch failed: %r", e)
        await msg.reply_text("❌ این صفحه رو نتونستم بخونم.")
        return
    add(user, "page", url, word, state)
    await msg.reply_text("👁 زیر نظر گرفتم. هر ۱۰ دقیقه چک می‌کنم.")


async def price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg, user = update.message, update.effective_user.id
    try:
        coin = COINS[context.args[0].lower()]
        target = float(context.args[1].replace(",", ""))
        now = (await prices({coin}))[coin]
    except Exception:
        await msg.reply_text(f"مثال: /price btc 100000\nموجود: {', '.join(COINS)}")
        return
    if full(user):
        await msg.reply_text(f"حداکثر {LIMIT} دیده‌بان.")
        return
    add(user, "price", coin, str(target), "up" if now < target else "down")
    await msg.reply_text(f"💰 الان {now:,}$ ـه. به {target:,}$ برسه خبرت می‌کنم.")


async def watches(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rows = run("SELECT id, kind, target, word FROM watches WHERE user = ?", update.effective_user.id)
    if not rows:
        await update.message.reply_text("دیده‌بانی نداری.")
        return
    keys = [[Btn(f"🗑 {target[:35]} {word[:15]}", callback_data=f"w:{wid}")]
            for wid, kind, target, word in rows]
    await update.message.reply_text("👁 برای حذف بزن:", reply_markup=Kb(keys))


async def remove(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    run("DELETE FROM watches WHERE id = ? AND user = ?", int(query.data[2:]), query.from_user.id)
    await query.answer("حذف شد")
    await query.edit_message_text("🗑 حذف شد. /watches")


async def check(context: ContextTypes.DEFAULT_TYPE):
    rows = run("SELECT id, user, kind, target, word, state FROM watches")
    coins = {r[3] for r in rows if r[2] == "price"}
    try:
        now = await prices(coins) if coins else {}
    except Exception as e:
        log.warning("price check failed: %r", e)
        now = {}
    for wid, user, kind, target, word, state in rows:
        try:
            if kind == "price":
                value, goal = now.get(target), float(word)
                if value is None or not (value >= goal if state == "up" else value <= goal):
                    continue
                await context.bot.send_message(user, f"🚨 {target}: {value:,}$")
                run("DELETE FROM watches WHERE id = ?", wid)  # هشدار قیمت یک‌باره است
            else:
                new = page_state(await page_text(target), word)
                if new == state:
                    continue
                if not word:
                    note = "صفحه تغییر کرد"
                else:
                    note = f"«{word}» " + ("پیدا شد" if new == "1" else "حذف شد")
                await context.bot.send_message(user, f"👁 {note}:\n{target}")
                run("UPDATE watches SET state = ? WHERE id = ?", new, wid)
        except Exception as e:
            log.warning("watch %s failed: %r", wid, type(e).__name__)


def setup(app: Application, db_run, only):
    global run
    run = db_run
    run("CREATE TABLE IF NOT EXISTS watches (id INTEGER PRIMARY KEY, user INTEGER, "
        "kind TEXT, target TEXT, word TEXT, state TEXT)")
    for name, handler in (("watch", watch), ("price", price), ("watches", watches)):
        app.add_handler(CommandHandler(name, handler, filters=only))
    app.add_handler(CallbackQueryHandler(remove, pattern=r"^w:"))
    app.job_queue.run_repeating(check, interval=600, first=60)

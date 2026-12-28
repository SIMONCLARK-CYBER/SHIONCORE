"""SHION: هسته + Memory (یادداشت و یادآور) + Vault (فایل‌ها)."""
import logging
import os
import sqlite3
import time

from telegram import InlineKeyboardButton as Btn, InlineKeyboardMarkup as Kb, Update
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler,
                          ContextTypes, MessageHandler, filters)

logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)  # توکن در لاگ چاپ نشود
log = logging.getLogger("shion")

# ---------- CORE: دیتابیس ----------
DATA = os.environ.get("DATA_DIR", ".")
db = sqlite3.connect(os.path.join(DATA, "shion.db"))
db.executescript("""
CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY, user INTEGER, text TEXT);
CREATE TABLE IF NOT EXISTS reminders (id INTEGER PRIMARY KEY, user INTEGER, text TEXT, due REAL);
CREATE TABLE IF NOT EXISTS vault (id INTEGER PRIMARY KEY, user INTEGER, kind TEXT, file TEXT, name TEXT);
""")


def run(sql: str, *args) -> list:
    with db:
        return db.execute(sql, args).fetchall()


# ---------- منو ----------
MODULES = {
    "memory": ("🧠 Memory", "/note متن ← ذخیره\n/notes ← یادداشت‌ها\n/find کلمه ← جستجو\n"
                           "/remind 30 متن ← یادآور ۳۰ دقیقه دیگه"),
    "vault": ("🔒 Vault", "هر فایل، عکس یا ویدیو بفرستی ذخیره می‌شه. کپشن = اسم فایل.\n/vault ← فایل‌ها\n\n"
                         "⚠️ رمز و مدارک حساس اینجا نذار."),
    "radar": ("📡 Radar", None), "flow": ("🔁 Flow", None), "download": ("📥 Download", None),
    "agents": ("🤖 Agents", None), "lab": ("🧪 Lab", None), "graph": ("🕸 Graph", None),
}


def main_menu() -> Kb:
    buttons = [Btn(title, callback_data=f"m:{key}") for key, (title, _) in MODULES.items()]
    return Kb([buttons[i:i + 2] for i in range(0, len(buttons), 2)])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("SHION CORE\nیه بخش رو انتخاب کن 👇", reply_markup=main_menu())


async def on_module(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    title, text = MODULES[query.data.split(":")[1]]
    await query.message.reply_text(f"{title}\n\n{text or 'به‌زودی ⏳'}")


# ---------- MEMORY ----------
async def note(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.partition(" ")[2].strip()
    if not text:
        await update.message.reply_text("مثال: /note خرید نان")
        return
    run("INSERT INTO notes (user, text) VALUES (?, ?)", update.effective_user.id, text[:1000])
    await update.message.reply_text("✅ ذخیره شد.")


async def show_notes(update: Update, rows: list):
    if not rows:
        await update.message.reply_text("چیزی پیدا نشد.")
        return
    for note_id, text in rows:
        await update.message.reply_text(
            f"📝 {text}", reply_markup=Kb([[Btn("🗑 حذف", callback_data=f"n:{note_id}")]]))


async def notes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await show_notes(update, run("SELECT id, text FROM notes WHERE user = ? ORDER BY id DESC LIMIT 10",
                                 update.effective_user.id))


async def find(update: Update, context: ContextTypes.DEFAULT_TYPE):
    word = " ".join(context.args)
    if not word:
        await update.message.reply_text("مثال: /find نان")
        return
    await show_notes(update, run(
        "SELECT id, text FROM notes WHERE user = ? AND instr(lower(text), lower(?)) > 0 LIMIT 10",
        update.effective_user.id, word))


async def delete_note(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    run("DELETE FROM notes WHERE id = ? AND user = ?", int(query.data[2:]), query.from_user.id)
    await query.answer("حذف شد")
    await query.edit_message_text("🗑 حذف شد.")


async def remind(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    try:
        minutes = int(args[0])
        text = " ".join(args[1:])
        if not (0 < minutes <= 525600 and text):
            raise ValueError
    except (IndexError, ValueError):
        await update.message.reply_text("مثال: /remind 30 زنگ به علی")
        return
    run("INSERT INTO reminders (user, text, due) VALUES (?, ?, ?)",
        update.effective_user.id, text[:1000], time.time() + minutes * 60)
    await update.message.reply_text(f"⏰ {minutes} دقیقه دیگه یادت میارم.")


async def check_reminders(context: ContextTypes.DEFAULT_TYPE):
    for rid, user, text in run("SELECT id, user, text FROM reminders WHERE due <= ?", time.time()):
        try:
            await context.bot.send_message(user, f"⏰ یادآوری: {text}")
        except Exception as e:
            log.warning("reminder failed: %r", e)
        run("DELETE FROM reminders WHERE id = ?", rid)


# ---------- VAULT ----------
async def save_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if msg.photo:
        kind, media = "photo", msg.photo[-1]
    else:
        kind = next(k for k in ("document", "video", "audio", "voice") if getattr(msg, k))
        media = getattr(msg, kind)
    name = msg.caption or getattr(media, "file_name", None) or f"{kind} {time.strftime('%m-%d %H:%M')}"
    run("INSERT INTO vault (user, kind, file, name) VALUES (?, ?, ?, ?)",
        msg.from_user.id, kind, media.file_id, name[:60])
    await msg.reply_text(f"🔒 ذخیره شد: {name[:60]}\n/vault")


async def vault(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rows = run("SELECT id, name FROM vault WHERE user = ? ORDER BY id DESC LIMIT 20",
               update.effective_user.id)
    if not rows:
        await update.message.reply_text("Vault خالیه. یه فایل بفرست.")
        return
    await update.message.reply_text("🔒 Vault", reply_markup=Kb(
        [[Btn(name, callback_data=f"v:{fid}"), Btn("🗑", callback_data=f"x:{fid}")] for fid, name in rows]))


async def on_vault(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    action, fid = query.data.split(":")
    user = query.from_user.id
    rows = run("SELECT kind, file, name FROM vault WHERE id = ? AND user = ?", int(fid), user)
    if not rows:
        await query.answer("پیدا نشد")
        return
    kind, file_id, name = rows[0]
    if action == "x":
        run("DELETE FROM vault WHERE id = ? AND user = ?", int(fid), user)
        await query.answer("حذف شد")
        await query.message.reply_text(f"🗑 {name} حذف شد.")
        return
    await query.answer()
    await getattr(context.bot, f"send_{kind}")(user, file_id, caption=name)


def main():
    app = Application.builder().token(os.environ["TELEGRAM_BOT_TOKEN"]).build()
    private = filters.ChatType.PRIVATE  # حافظه و Vault فقط در چت خصوصی
    for name, handler in (("start", start), ("note", note), ("notes", notes), ("find", find),
                          ("remind", remind), ("vault", vault)):
        app.add_handler(CommandHandler(name, handler, filters=private))
    for pattern, handler in ((r"^m:", on_module), (r"^n:", delete_note), (r"^[vx]:", on_vault)):
        app.add_handler(CallbackQueryHandler(handler, pattern=pattern))
    app.add_handler(MessageHandler(
        private & (filters.PHOTO | filters.Document.ALL | filters.VIDEO | filters.AUDIO | filters.VOICE),
        save_file))
    app.job_queue.run_repeating(check_reminders, interval=30, first=5)
    app.run_polling()


if __name__ == "__main__":
    main()


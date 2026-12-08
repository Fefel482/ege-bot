import json
import logging
from datetime import datetime, time as dt_time, timedelta
from pathlib import Path
import pytz
from flask import Flask
from threading import Thread

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import Application, CommandHandler, ContextTypes

# ======== НАСТРОЙКИ ========
TOKEN = "9233404057:AAFM2ZORNPICqtRkLGOyGgJNQ9J7326gEp4"
TZ = pytz.timezone("Europe/Moscow")
DATA_FILE = Path("subscribers.json")
REMIND_BEFORE_MIN = 5

SCHEDULE = {
    0: [("16:00", "📚 Домашние задания"), ("17:15", "📖 Обществознание"), ("19:15", "📜 История"), ("20:30", "🔁 Разбор ошибок")],
    1: [("16:00", "🏫 Занятия в школе"), ("18:00", "📚 Домашние задания"), ("19:30", "📖 Обществознание"), ("20:45", "🔁 Лёгкое повторение")],
    2: [("16:00", "🏫 Занятия в школе"), ("18:00", "📚 Домашние задания"), ("19:30", "📜 История"), ("20:45", "🔁 Лёгкое повторение")],
    3: [("16:00", "🏫 Занятия в школе"), ("18:00", "📚 Домашние задания"), ("19:30", "📖 Обществознание"), ("20:45", "🔁 Лёгкое повторение")],
    4: [("16:00", "📚 Домашние задания"), ("17:15", "📜 История"), ("19:15", "📖 Обществознание"), ("20:30", "🔁 Разбор ошибок")],
    5: [("10:00", "📚 Домашние задания"), ("11:15", "📖 Обществознание"), ("13:30", "📜 История"), ("15:30", "📐 Математика/русский"), ("16:30", "📝 Пробник")],
    6: [("10:00", "📚 Домашние задания"), ("11:00", "📖 Общество/История"), ("13:30", "🔁 Повторение"), ("15:30", "📐 Математика/русский")],
}
DAY_NAMES = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]

# ======== ВЕБ-СЕРВЕР (чтобы Render не засыпал) ========
app = Flask('')
@app.route('/')
def home(): return "Бот работает!"
import os
def run(): 
    port = int(os.environ.get('PORT', 8080))
    app.run(host='0.0.0.0', port=port)
def keep_alive():
    t = Thread(target=run)
    t.start()

# ======== ЛОГИКА БОТА ========
def load_subscribers() -> set[int]:
    if DATA_FILE.exists():
        return set(json.loads(DATA_FILE.read_text()))
    return set()

def save_subscribers(subs: set[int]) -> None:
    DATA_FILE.write_text(json.dumps(sorted(subs)))

def format_day(weekday: int) -> str:
    lines = [f"*{DAY_NAMES[weekday]}*\n"]
    for t, text in SCHEDULE[weekday]:
        lines.append(f"`{t}` — {text}")
    return "\n".join(lines)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    subs = load_subscribers()
    subs.add(update.effective_chat.id)
    save_subscribers(subs)
    await update.message.reply_text("Привет! Я буду напоминать про учёбу.\n\nКоманды:\n/today — на сегодня\n/tomorrow — на завтра\n/week — вся неделя\n/stop — выключить напоминания")

async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    subs = load_subscribers()
    subs.discard(update.effective_chat.id)
    save_subscribers(subs)
    await update.message.reply_text("Напоминания выключены. Вернуться: /start")

async def today(update: Update, context: ContextTypes.DEFAULT_TYPE):
    wd = datetime.now(TZ).weekday()
    await update.message.reply_text(format_day(wd), parse_mode=ParseMode.MARKDOWN)

async def tomorrow(update: Update, context: ContextTypes.DEFAULT_TYPE):
    wd = (datetime.now(TZ).weekday() + 1) % 7
    await update.message.reply_text(format_day(wd), parse_mode=ParseMode.MARKDOWN)

async def week(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = "\n\n".join(format_day(i) for i in range(7))
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)

async def send_reminder(context: ContextTypes.DEFAULT_TYPE):
    time_str, task = context.job.data
    message = f"⏰ Через {REMIND_BEFORE_MIN} мин по плану:\n`{time_str}` — {task}"
    for chat_id in load_subscribers():
        try:
            await context.bot.send_message(chat_id=chat_id, text=message, parse_mode=ParseMode.MARKDOWN)
        except Exception as e:
            logging.warning(f"Не отправлено {chat_id}: {e}")

def schedule_jobs(application: Application):
    for weekday, events in SCHEDULE.items():
        for time_str, task in events:
            h, m = map(int, time_str.split(":"))
            remind_at = (datetime.combine(datetime.today(), dt_time(h, m)) - timedelta(minutes=REMIND_BEFORE_MIN)).time()
            application.job_queue.run_daily(
                send_reminder,
                time=dt_time(remind_at.hour, remind_at.minute, tzinfo=TZ),
                days=(weekday,),
                data=(time_str, task),
                name=f"{weekday}_{time_str}",
            )

def main():
    logging.basicConfig(format="%(asctime)s [%(levelname)s] %(message)s", level=logging.INFO)
    keep_alive() # Запускаем веб-сервер
    application = Application.builder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("stop", stop))
    application.add_handler(CommandHandler("today", today))
    application.add_handler(CommandHandler("tomorrow", tomorrow))
    application.add_handler(CommandHandler("week", week))
    schedule_jobs(application)
    logging.info("Бот запущен")
    application.run_polling()

if __name__ == "__main__":
    main()

import json
import logging
import os
import random
from datetime import datetime, time as dt_time, timedelta
from pathlib import Path
import pytz
from flask import Flask
from threading import Thread

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import Application, CommandHandler, ContextTypes

# ======== НАСТРОЙКИ ========
TOKEN = "ВСТАВЬ_СЮДА_СВОЙ_ТОКЕН" 
TZ = pytz.timezone("Europe/Moscow")
DATA_FILE = Path("subscribers.json")
STATS_FILE = Path("stats.json")
DATES_FILE = Path("dates.json")
REMIND_BEFORE_MIN = 5

MOTIVATIONS = [
    "Ты не устал, ты просто делаешь шаг к своей цели. Продолжай!",
    "ЕГЭ — это просто тест. Ты сильнее, чем эти задания.",
    "История и общество сами себя не выучат. Погнали!",
    "Тот, кто сегодня пашет, завтра отдыхает с чистой совестью.",
    "Сложно в учебе — легко в бою. Вперед!",
    "Не бойся делать медленно, бойся стоять на месте."
]

# ТОЧНОЕ РАСПИСАНИЕ (текст как ты просил)
SCHEDULE = {
    0: [  # Понедельник
        ("16:00", "📚 16:00–17:00 — домашние задания"),
        ("17:00", "☕ 17:00–17:15 — перерыв"),
        ("17:15", "📖 17:15–18:45 — обществознание"),
        ("18:45", "🍽 18:45–19:15 — ужин"),
        ("19:15", "📜 19:15–20:30 — история"),
        ("20:30", "🔁 20:30–21:00 — разбор ошибок"),
        ("21:00", "🎮 21:00–23:00 — отдых"),
        ("23:30", "🌙 23:30 — сон"),
    ],
    1: [  # Вторник
        ("15:30", "🍎 15:30–15:50 — перекус"),
        ("16:00", "🏫 16:00–17:00 — занятия в школе"),
        ("18:00", "📚 18:00–19:00 — домашние задания"),
        ("19:00", "🍽 19:00–19:30 — ужин"),
        ("19:30", "📖 19:30–20:45 — обществознание"),
        ("20:45", "🔁 20:45–21:00 — лёгкое повторение"),
        ("21:00", "🎮 21:00–23:00 — отдых"),
        ("23:30", "🌙 23:30 — сон"),
    ],
    2: [  # Среда
        ("15:30", "🍎 15:30–15:50 — перекус"),
        ("16:00", "🏫 16:00–17:00 — занятия в школе"),
        ("18:00", "📚 18:00–19:00 — домашние задания"),
        ("19:00", "🍽 19:00–19:30 — ужин"),
        ("19:30", "📜 19:30–20:45 — история"),
        ("20:45", "🔁 20:45–21:00 — лёгкое повторение"),
        ("21:00", "🎮 21:00–23:00 — отдых"),
        ("23:30", "🌙 23:30 — сон"),
    ],
    3: [  # Четверг
        ("15:30", "🍎 15:30–15:50 — перекус"),
        ("16:00", "🏫 16:00–17:00 — занятия в школе"),
        ("18:00", "📚 18:00–19:00 — домашние задания"),
        ("19:00", "🍽 19:00–19:30 — ужин"),
        ("19:30", "📖 19:30–20:45 — обществознание"),
        ("20:45", "🔁 20:45–21:00 — лёгкое повторение"),
        ("21:00", "🎮 21:00–23:00 — отдых"),
        ("23:30", "🌙 23:30 — сон"),
    ],
    4: [  # Пятница
        ("16:00", "📚 16:00–17:00 — домашние задания"),
        ("17:00", "☕ 17:00–17:15 — перерыв"),
        ("17:15", "📜 17:15–18:45 — история"),
        ("18:45", "🍽 18:45–19:15 — ужин"),
        ("19:15", "📖 19:15–20:30 — обществознание"),
        ("20:30", "🔁 20:30–21:00 — разбор ошибок"),
        ("21:00", "🎮 21:00–23:00 — отдых"),
        ("23:30", "🌙 23:30 — сон"),
    ],
    5: [  # Суббота
        ("09:00", "☀️ 09:00–09:30 — подъём, завтрак"),
        ("10:00", "📚 10:00–11:00 — домашние задания"),
        ("11:00", "☕ 11:00–11:15 — перерыв"),
        ("11:15", "📖 11:15–12:45 — обществознание"),
        ("12:45", "🍽 12:45–13:30 — обед"),
        ("13:30", "📜 13:30–15:00 — история"),
        ("15:00", "☕ 15:00–15:30 — перерыв / прогулка"),
        ("15:30", "📐 15:30–16:30 — математика/русский"),
        ("16:30", "📝 16:30–18:00 — пробник / разбор ошибок"),
        ("18:00", "🎮 18:00 — отдых, прогулка"),
        ("00:00", "🌙 00:00 — сон"),
    ],
    6: [  # Воскресенье
        ("09:00", "☀️ 09:00–09:30 — подъём, завтрак"),
        ("10:00", "📚 10:00–11:00 — домашние задания"),
        ("11:00", "📖 11:00–12:30 — слабый предмет"),
        ("12:30", "🍽 12:30–13:30 — обед"),
        ("13:30", "🔁 13:30–15:00 — повторение терминов"),
        ("15:00", "☕ 15:00–15:30 — перерыв"),
        ("15:30", "📐 15:30–16:30 — математика/русский"),
        ("16:30", "🎮 16:30 — отдых / прогулка"),
        ("23:30", "🌙 23:30 — сон"),
    ],
}
DAY_NAMES = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]

# ======== ВЕБ-СЕРВЕР ========
app = Flask('')
@app.route('/')
def home(): return "Бот работает!"
def run(): 
    port = int(os.environ.get('PORT', 8080))
    app.run(host='0.0.0.0', port=port)
def keep_alive():
    t = Thread(target=run)
    t.start()

# ======== БАЗЫ ДАННЫХ ========
def load_subscribers() -> set[int]:
    if DATA_FILE.exists(): return set(json.loads(DATA_FILE.read_text()))
    return set()

def save_subscribers(subs: set[int]) -> None:
    DATA_FILE.write_text(json.dumps(sorted(subs)))

def load_stats() -> dict:
    if STATS_FILE.exists(): return json.loads(STATS_FILE.read_text())
    return {}

def save_stats(stats: dict) -> None:
    STATS_FILE.write_text(json.dumps(stats, ensure_ascii=False))

def load_dates() -> dict:
    if DATES_FILE.exists(): return json.loads(DATES_FILE.read_text())
    return {}

def save_dates(dates: dict) -> None:
    DATES_FILE.write_text(json.dumps(dates, ensure_ascii=False))

# ======== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ========
def format_day(weekday: int) -> str:
    lines = [f"*{DAY_NAMES[weekday]}*\n"]
    for t, text in SCHEDULE[weekday]:
        lines.append(f"{text}") # Теперь выводим полный текст, а не только время
    return "\n".join(lines)

def get_rank(total: int) -> str:
    if total >= 31: return "👑 Мастер ЕГЭ"
    if total >= 16: return "🧠 Знаток"
    if total >= 6: return "🚀 Ученик"
    return "🌱 Новичок"

# ======== КОМАНДЫ ========
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    subs = load_subscribers()
    subs.add(update.effective_chat.id)
    save_subscribers(subs)
    await update.message.reply_text("Привет! Твой личный ассистент на связи.\n\n"
                                    "🕒 Время: /time\n"
                                    "📅 Расписание: /today, /tomorrow, /week\n"
                                    "🏆 Прогресс: /done, /stats\n"
                                    "🗓 Даты: /add_date, /dates, /del_date\n"
                                    "🍅 Учеба: /pomodoro, /motivate\n"
                                    "/stop — выключить напоминания")

async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    subs = load_subscribers()
    subs.discard(update.effective_chat.id)
    save_subscribers(subs)
    await update.message.reply_text("Напоминания выключены. Вернуться: /start")

async def current_time(update: Update, context: ContextTypes.DEFAULT_TYPE):
    now = datetime.now(TZ)
    day_name = DAY_NAMES[now.weekday()]
    time_str = now.strftime("%H:%M:%S")
    date_str = now.strftime("%d.%m.%Y")
    await update.message.reply_text(
        f"🕒 **Точное время (МСК):**\n"
        f"📅 {date_str} ({day_name})\n"
        f"⏰ {time_str}", 
        parse_mode=ParseMode.MARKDOWN
    )

async def today(update: Update, context: ContextTypes.DEFAULT_TYPE):
    wd = datetime.now(TZ).weekday()
    await update.message.reply_text(format_day(wd), parse_mode=ParseMode.MARKDOWN)

async def tomorrow(update: Update, context: ContextTypes.DEFAULT_TYPE):
    wd = (datetime.now(TZ).weekday() + 1) % 7
    await update.message.reply_text(format_day(wd), parse_mode=ParseMode.MARKDOWN)

async def week(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = "\n\n".join(format_day(i) for i in range(7))
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)

async def done(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)
    stats = load_stats()
    today_str = datetime.now(TZ).date().isoformat()
    yesterday_str = (datetime.now(TZ).date() - timedelta(days=1)).isoformat()

    if chat_id not in stats:
        stats[chat_id] = {"total": 0, "streak": 0, "last_done": ""}

    user_stats = stats[chat_id]

    if user_stats["last_done"] == today_str:
        await update.message.reply_text("Ты уже отмечал этот день! Отдыхай, завтра продолжим 😉")
        return

    if user_stats["last_done"] == yesterday_str:
        user_stats["streak"] += 1
    else:
        user_stats["streak"] = 1

    user_stats["total"] += 1
    user_stats["last_done"] = today_str
    save_stats(stats)

    rank = get_rank(user_stats["total"])
    msg = (f"🎉 **День засчитан!**\n\n"
           f"🔥 Твоя серия: {user_stats['streak']} дн.\n"
           f"🏆 Всего выполнено: {user_stats['total']} дн.\n"
           f"Твой ранг: {rank}")
    await update.message.reply_text(msg, parse_mode=ParseMode.MARKDOWN)

async def stats_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)
    stats = load_stats()
    if chat_id not in stats or stats[chat_id]["total"] == 0:
        await update.message.reply_text("Ты пока не отмечал выполненные дни. Напиши /done, когда пройдешь день по плану!")
        return

    user_stats = stats[chat_id]
    rank = get_rank(user_stats["total"])
    
    msg = (f"📊 **Твоя статистика:**\n\n"
           f"🔥 Текущая серия: {user_stats['streak']} дн.\n"
           f"🏆 Всего выполнено: {user_stats['total']} дн.\n"
           f"Звание: {rank}")
    await update.message.reply_text(msg, parse_mode=ParseMode.MARKDOWN)

async def add_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args or len(context.args) < 2:
        await update.message.reply_text("⚠️ Напиши так: `/add_date 2024-12-15 Пробник по русскому`", parse_mode=ParseMode.MARKDOWN)
        return
    
    date_str = context.args[0]
    event_text = " ".join(context.args[1:])
    
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        await update.message.reply_text("⚠️ Неверный формат даты! Нужно: ГГГГ-ММ-ДД (например, 2024-12-15).")
        return

    chat_id = str(update.effective_chat.id)
    all_dates = load_dates()
    
    if chat_id not in all_dates:
        all_dates[chat_id] = {}
    
    all_dates[chat_id][date_str] = event_text
    save_dates(all_dates)
    
    await update.message.reply_text(f"✅ Дата сохранена:\n📅 {date_str} — {event_text}")

async def list_dates(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)
    all_dates = load_dates()
    
    if chat_id not in all_dates or not all_dates[chat_id]:
        await update.message.reply_text("У тебя пока нет сохраненных дат. Добавь через /add_date!")
        return

    today = datetime.now(TZ).date()
    lines = ["🗓 **Твои важные даты:**\n"]
    
    sorted_dates = sorted(all_dates[chat_id].items())
    
    for date_str, event_text in sorted_dates:
        event_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        days_left = (event_date - today).days
        
        if days_left > 0:
            lines.append(f"📅 `{date_str}` — {event_text} (через {days_left} дн.)")
        elif days_left == 0:
            lines.append(f"🔥 `{date_str}` — {event_text} (**СЕГОДНЯ!**)")
        else:
            lines.append(f"✅ `{date_str}` — {event_text} (прошло)")
            
    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN)

async def del_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("⚠️ Напиши так: `/del_date 2024-12-15`", parse_mode=ParseMode.MARKDOWN)
        return
        
    date_str = context.args[0]
    chat_id = str(update.effective_chat.id)
    all_dates = load_dates()
    
    if chat_id in all_dates and date_str in all_dates[chat_id]:
        del all_dates[chat_id][date_str]
        save_dates(all_dates)
        await update.message.reply_text(f"🗑 Дата {date_str} удалена.")
    else:
        await update.message.reply_text("Я не нашел такую дату в твоем списке.")

async def check_today_dates(context: ContextTypes.DEFAULT_TYPE):
    today_str = datetime.now(TZ).date().isoformat()
    all_dates = load_dates()
    
    for chat_id, user_dates in all_dates.items():
        if today_str in user_dates:
            event_text = user_dates[today_str]
            try:
                await context.bot.send_message(
                    chat_id=chat_id, 
                    text=f"🔔 **Напоминание на сегодня!**\n📅 `{today_str}` — {event_text}", 
                    parse_mode=ParseMode.MARKDOWN
                )
            except Exception as e:
                logging.warning(f"Не отправлено {chat_id}: {e}")

async def motivate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    phrase = random.choice(MOTIVATIONS)
    await update.message.reply_text(f"💪 {phrase}")

async def pomodoro_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    await update.message.reply_text("🍅 **Помидор запущен!**\nУчись 25 минут, не отвлекаясь на телефон. Я напишу, когда можно будет отдохнуть.", parse_mode=ParseMode.MARKDOWN)
    context.job_queue.run_once(pomodoro_end, when=1500, chat_id=chat_id, name=f"pomodoro_{chat_id}")

async def pomodoro_end(context: ContextTypes.DEFAULT_TYPE):
    job = context.job
    await context.bot.send_message(job.chat_id, text="⏰ **25 минут вышли!**\nСделай перерыв на 5 минут: отойди от стола, попей воды, разомнись. Потом можно запустить еще один помидор командой /pomodoro.")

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
            # ИСПОЛЬЗУЕМ МОСКОВСКОЕ ВРЕМЯ ДЛЯ РАСЧЕТА, ЧТОБЫ НЕ БЫЛО СДВИГА ДНЕЙ
            remind_at = (datetime.combine(datetime.now(TZ).date(), dt_time(h, m)) - timedelta(minutes=REMIND_BEFORE_MIN)).time()
            application.job_queue.run_daily(
                send_reminder,
                time=dt_time(remind_at.hour, remind_at.minute, tzinfo=TZ),
                days=(weekday,),
                data=(time_str, task),
                name=f"{weekday}_{time_str}",
            )
            
    application.job_queue.run_daily(
        check_today_dates,
        time=dt_time(8, 0, tzinfo=TZ),
        name="daily_dates_check"
    )

def main():
    logging.basicConfig(format="%(asctime)s [%(levelname)s] %(message)s", level=logging.INFO)
    keep_alive()
    application = Application.builder().token(TOKEN).build()
    
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("stop", stop))
    application.add_handler(CommandHandler("time", current_time))
    application.add_handler(CommandHandler("today", today))
    application.add_handler(CommandHandler("tomorrow", tomorrow))
    application.add_handler(CommandHandler("week", week))
    application.add_handler(CommandHandler("done", done))
    application.add_handler(CommandHandler("stats", stats_cmd))
    application.add_handler(CommandHandler("add_date", add_date))
    application.add_handler(CommandHandler("dates", list_dates))
    application.add_handler(CommandHandler("del_date", del_date))
    application.add_handler(CommandHandler("motivate", motivate))
    application.add_handler(CommandHandler("pomodoro", pomodoro_start))
    
    schedule_jobs(application)
    logging.info("Бот запущен")
    application.run_polling()

if __name__ == "__main__":
    main()

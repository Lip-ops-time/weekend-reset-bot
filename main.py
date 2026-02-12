import os
import json
from datetime import datetime, timedelta
from pathlib import Path

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ConversationHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

# =========================
# CONFIG
# =========================
TOKEN = os.environ["BOT_TOKEN"]
ALLOWED_USERS = {int(os.environ["USER_ID_1"]), int(os.environ["USER_ID_2"])}

STATE_PATH = Path("state.json")

DAY_FRIDAY = "friday"
DAY_SATURDAY = "saturday"
DAY_SUNDAY = "sunday"

ADD_EVENT_TEXT, ADD_EVENT_TIME, MENU_CUSTOM, SET_NAME, SET_SELF_HOUR = range(5)

# =========================
# CONTENT
# =========================
MORNING_ROUTINE = [
    ("stretch", "🧘 Потягушки"),
    ("window_5", "👀 5 минут смотреть в окно"),
    ("electrolytes", "💧 Вода + электролиты"),
]

FRIDAY_TASKS = [
    ("no_coffee_sweets", "☕🚫 День без кофе и сладкого"),
    ("evening_rituals", "🌙 Вечерний ритуал (на выбор)"),
    ("hugs", "🤍 Обнимашки 2 минуты"),
    ("early_sleep", "🌙 Ранний отход ко сну"),
]

SATURDAY_TASKS = [
    *MORNING_ROUTINE,
    ("no_news_social", "📵 Без соцсетей и новостей"),
    ("hour_for_self", "🧩 Час для себя (выбери любимое)"),
    ("hour_reading", "📖 Час чтения"),
    ("hour_work", "💼 Час работы"),
    ("planned_spa", "💆 Массаж / баня / бассейн (запланировано)"),
    ("walk", "🐶 Прогулка обязательно"),
    ("hugs", "🤍 Обнимашки 2 минуты"),
]

SUNDAY_TASKS = [
    *MORNING_ROUTINE,
    ("no_news_social", "📵 Без соцсетей и новостей"),
    ("hour_for_self", "🧩 Час для себя (выбери любимое)"),
    ("hour_reading", "📖 Час чтения"),
    ("light_plan", "🗺 Лёгкое планирование недели (15–20 минут)"),
    ("walk", "🐶 Прогулка обязательно"),
    ("warm_evening", "🕯 Тёплый вечер без экранов"),
    ("hugs", "🤍 Обнимашки 2 минуты"),
    ("early_sleep", "🌙 Ранний сон"),
]

EVENING_OPTIONS = [
    ("ev_herbs", "🌿 Мешочек травы"),
    ("ev_oats", "🌾 Овсяный мешочек"),
    ("ev_candles", "🕯 Свечи"),
    ("ev_shower", "🚿 Тёплый душ"),
    ("ev_tea", "🫖 Травяной чай"),
    ("ev_selfmassage", "🤲 Самомассаж"),
    ("ev_ice_feet", "🧊 Лёд для ног (если хочется бодрости)"),
    ("ev_hugs", "🤍 Обнимашки"),
]

MENU_PRESETS = {
    "set1": (
        "🥣 Набор 1. Лёгкое восстановление\n"
        "Завтрак: шакшука. Или яйца + авокадо + тост + сырник\n"
        "Обед: салат (руккола + помидоры + страчателла)\n"
        "Ужин: запеканка. Или ванильный пудинг + солёный попкорн (но выбери одно, а то лопнем)\n\n"
        "🤍 С заботой о тебе. Не соблюдай идеально. Насладись пельмешкой."
    ),
    "set2": (
        "🥚 Набор 2. Белок и устойчивость\n"
        "Завтрак: яйца + авокадо + тост. Плюс сырник\n"
        "Обед: паста с курицей и брокколи\n"
        "Ужин: пюре + рыбное филе\n\n"
        "🤍 С заботой о тебе. Не соблюдай идеально. Насладись пельмешкой."
    ),
    "set3": (
        "🌿 Набор 3. Тепло и простота\n"
        "Завтрак: овсянка с шафраном и ванилью на молоке. Плюс тост с паштетом\n"
        "Обед: паста с курицей и брокколи. Или салат (руккола + помидоры + страчателла)\n"
        "Ужин: шаурма (лёгкая). Или пюре + рыбное филе\n\n"
        "🤍 С заботой о тебе. Не соблюдай идеально. Насладись пельмешкой."
    ),
}

# =========================
# STATE
# =========================
def load_state() -> dict:
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"active_day": None, "days": {}, "profiles": {}}

def save_state(state: dict) -> None:
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

def is_allowed(update: Update) -> bool:
    user = update.effective_user
    return bool(user and user.id in ALLOWED_USERS)

def today_key() -> str:
    return datetime.now().strftime("%Y-%m-%d")

def tasks_for(day_name: str):
    if day_name == DAY_FRIDAY:
        return FRIDAY_TASKS
    if day_name == DAY_SATURDAY:
        return SATURDAY_TASKS
    return SUNDAY_TASKS

def day_label(day_name: str) -> str:
    return {DAY_FRIDAY: "🌙 Пятница", DAY_SATURDAY: "☀️ Суббота", DAY_SUNDAY: "🌿 Воскресенье"}.get(day_name, day_name)

def get_day_state(state: dict, day_name: str) -> dict:
    days = state.setdefault("days", {})
    dk = f"{today_key()}:{day_name}"
    day_state = days.get(dk)
    if not day_state:
        day_state = {
            "name": day_name,
            "date": today_key(),
            "events": [],
            "done": {},              # user_id -> {task_key: bool}
            "self_hour": {},         # user_id -> text
            "evening_choices": [],   # shared list
            "menu": None,
            "started_by": None,
            "finished": False,
        }
        days[dk] = day_state
    return day_state

def ensure_user_bucket(day_state: dict, user_id: int) -> dict:
    done = day_state.setdefault("done", {})
    bucket = done.get(str(user_id))
    if bucket is None:
        bucket = {}
        done[str(user_id)] = bucket
    return bucket

def remember_profile_name(state: dict, user_id: int, first_name: str | None):
    profiles = state.setdefault("profiles", {})
    p = profiles.get(str(user_id), {})
    # если пользователь уже задавал имя вручную, не перетираем
    if p.get("custom_name"):
        profiles[str(user_id)] = p
        return
    if first_name:
        p["name"] = first_name
    profiles[str(user_id)] = p

def set_custom_name(state: dict, user_id: int, name: str):
    profiles = state.setdefault("profiles", {})
    profiles[str(user_id)] = {"name": name, "custom_name": True}

def display_name(state: dict, user_id: int) -> str:
    p = state.get("profiles", {}).get(str(user_id), {})
    return p.get("name") or f"Пользователь"

# =========================
# UI
# =========================
def main_menu_kb(active_day: str | None) -> InlineKeyboardMarkup:
    label = "▶️ Начать день" if not active_day else f"▶️ Начать день ({day_label(active_day)})"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(label, callback_data="menu_start")],
        [InlineKeyboardButton("✍️ Моё имя", callback_data="menu_set_name")],
        [InlineKeyboardButton("🌙 Вечерний ритуал", callback_data="menu_evening")],
        [InlineKeyboardButton("🍽 Меню", callback_data="menu_food")],
        [InlineKeyboardButton("🧩 Час для себя (вписать)", callback_data="menu_self_write")],
        [InlineKeyboardButton("➕ Добавить событие", callback_data="menu_add_event")],
        [InlineKeyboardButton("📌 Наш фокус сегодня", callback_data="menu_focus")],
        [InlineKeyboardButton("📅 План дня", callback_data="menu_plan")],
        [InlineKeyboardButton("✅ Завершить день", callback_data="menu_finish")],
        [InlineKeyboardButton("🧾 Отчёт (день)", callback_data="menu_report")],
        [InlineKeyboardButton("🗓 Отчёт выходных", callback_data="menu_weekend_report")],
    ])

def day_picker_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🌙 Пятница", callback_data="pick_friday"),
            InlineKeyboardButton("☀️ Суббота", callback_data="pick_saturday"),
            InlineKeyboardButton("🌿 Воскресенье", callback_data="pick_sunday"),
        ],
        [InlineKeyboardButton("⬅️ Меню", callback_data="back_menu")],
    ])

def tasks_kb(state: dict, day_state: dict, user_id: int) -> InlineKeyboardMarkup:
    day_name = day_state["name"]
    bucket = day_state.get("done", {}).get(str(user_id), {})
    btns = []
    for key, text in tasks_for(day_name):
        mark = "✅ " if bucket.get(key) else "☐ "
        btns.append([InlineKeyboardButton(mark + text, callback_data=f"toggle:{day_name}:{key}")])
    btns.append([InlineKeyboardButton("🧩 Час для себя (вписать любимое)", callback_data="menu_self_write")])
    btns.append([InlineKeyboardButton("📌 Наш фокус сегодня", callback_data="menu_focus")])
    btns.append([InlineKeyboardButton("📅 План дня", callback_data="menu_plan")])
    btns.append([InlineKeyboardButton("⬅️ Меню", callback_data="back_menu")])
    return InlineKeyboardMarkup(btns)

def evening_kb(selected: set[str]) -> InlineKeyboardMarkup:
    btns = []
    for k, text in EVENING_OPTIONS:
        mark = "✅ " if k in selected else "☐ "
        btns.append([InlineKeyboardButton(mark + text, callback_data=f"even_toggle:{k}")])
    btns.append([InlineKeyboardButton("✅ Готово", callback_data="even_done")])
    btns.append([InlineKeyboardButton("⬅️ Меню", callback_data="back_menu")])
    return InlineKeyboardMarkup(btns)

def menu_presets_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🥣 Набор 1. Лёгкое восстановление", callback_data="menu_set:set1")],
        [InlineKeyboardButton("🥚 Набор 2. Белок и устойчивость", callback_data="menu_set:set2")],
        [InlineKeyboardButton("🌿 Набор 3. Тепло и простота", callback_data="menu_set:set3")],
        [InlineKeyboardButton("✍️ Вписать своё меню", callback_data="menu_custom")],
        [InlineKeyboardButton("⬅️ Меню", callback_data="back_menu")],
    ])

def format_plan(state: dict, day_state: dict) -> str:
    lines = [f"📅 План: {day_label(day_state['name'])} ({day_state['date']})", ""]

    if day_state.get("menu"):
        lines.append("🍽 Меню:")
        lines.append(day_state["menu"])
        lines.append("")

    if day_state.get("evening_choices"):
        pretty = [t for k, t in EVENING_OPTIONS if k in set(day_state["evening_choices"])]
        lines.append("🌙 Вечерний ритуал:")
        lines.append("• " + ", ".join(pretty))
        lines.append("")

    if day_state.get("self_hour"):
        lines.append("🧩 Час для себя (что выбрали):")
        for uid in sorted(ALLOWED_USERS):
            name = display_name(state, uid)
            text = day_state["self_hour"].get(str(uid))
            if text:
                lines.append(f"• {name}: {text}")
            else:
                lines.append(f"• {name}: пока не выбрано")
        lines.append("")

    if day_state["events"]:
        lines.append("📌 События:")
        for e in day_state["events"]:
            t = e.get("time") or "время не указано"
            lines.append(f"• {t} — {e['text']}")
        lines.append("")
    else:
        lines.append("📌 Событий пока нет. Можно добавить через ➕ Добавить событие.")
        lines.append("")

    lines.append("✅ Задачи отмечаются в режиме дня (после ▶️ Начать день).")
    return "\n".join(lines)

def focus_text(state: dict, day_state: dict) -> str:
    lines = [f"📌 Наш фокус: {day_label(day_state['name'])}", ""]
    tasks = tasks_for(day_state["name"])

    for uid in sorted(ALLOWED_USERS):
        name = display_name(state, uid)
        bucket = day_state.get("done", {}).get(str(uid), {})
        chosen = [t for k, t in tasks if bucket.get(k)]
        self_t = day_state.get("self_hour", {}).get(str(uid))
        if self_t:
            chosen.append(f"🧩 Час для себя: {self_t}")

        if chosen:
            lines.append(f"{name} выбрал(а):")
            for c in chosen:
                lines.append(f"• {c}")
        else:
            lines.append(f"{name}: пока ничего не выбрано. И это тоже нормально.")
        lines.append("")

    lines.append("🤍 С заботой о тебе. Не соблюдай идеально. Насладись пельмешкой.")
    return "\n".join(lines)

def format_report(state: dict, day_state: dict) -> str:
    tasks = tasks_for(day_state["name"])
    lines = [f"🧾 Отчёт: {day_label(day_state['name'])} ({day_state['date']})", ""]

    if day_state.get("menu"):
        lines.append("🍽 Меню:")
        lines.append(day_state["menu"])
        lines.append("")

    if day_state.get("evening_choices"):
        pretty = [t for k, t in EVENING_OPTIONS if k in set(day_state["evening_choices"])]
        lines.append("🌙 Вечерний ритуал:")
        lines.append("• " + ", ".join(pretty))
        lines.append("")

    if day_state.get("self_hour"):
        lines.append("🧩 Час для себя:")
        for uid in sorted(ALLOWED_USERS):
            name = display_name(state, uid)
            text = day_state["self_hour"].get(str(uid))
            if text:
                lines.append(f"• {name}: {text}")
        lines.append("")

    if day_state["events"]:
        lines.append("📌 События:")
        for e in day_state["events"]:
            t = e.get("time") or "—"
            lines.append(f"• {t} {e['text']}")
        lines.append("")

    lines.append("✅ Отмечено:")
    for uid in sorted(ALLOWED_USERS):
        name = display_name(state, uid)
        bucket = day_state.get("done", {}).get(str(uid), {})
        done_items = [text for key, text in tasks if bucket.get(key)]
        if done_items:
            lines.append(f"• {name}:")
            for item in done_items:
                lines.append(f"   - {item}")
        else:
            lines.append(f"• {name}: без отметок")

    lines.append("")
    lines.append("🤍 С заботой о тебе. Не соблюдай идеально. Насладись пельмешкой.")
    return "\n".join(lines)

def weekend_report(state: dict) -> str:
    today = datetime.now().date()
    window = {today - timedelta(days=d) for d in range(0, 4)}

    day_states = []
    for ds in state.get("days", {}).values():
        try:
            d = datetime.strptime(ds["date"], "%Y-%m-%d").date()
        except Exception:
            continue
        if d in window and ds.get("name") in {DAY_FRIDAY, DAY_SATURDAY, DAY_SUNDAY}:
            day_states.append(ds)

    day_states.sort(key=lambda x: (x["date"], x["name"]))

    if not day_states:
        return "🗓 Отчёт выходных\n\nПока нет данных. Запустите день через ▶️ Начать день и отмечайте пункты."

    lines = ["🗓 Отчёт выходных (последние дни)", ""]
    for ds in day_states:
        lines.append(f"{day_label(ds['name'])} ({ds['date']})")
        if ds.get("menu"):
            lines.append("  🍽 Меню: да")
        if ds.get("evening_choices"):
            lines.append("  🌙 Ритуал: да")
        # немного “по делу”, без перегруза
        lines.append("  📌 Можно открыть подробный отчёт через 🧾 Отчёт (день)")
        lines.append("")
    lines.append("🤍 Мы провели вместе эти выходные в любви и тепле.")
    return "\n".join(lines)

# =========================
# HANDLERS
# =========================
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return
    state = load_state()
    remember_profile_name(state, update.effective_user.id, update.effective_user.first_name)
    save_state(state)
    await update.message.reply_text(
        "🤍 Weekend Reset Bot\n"
        "Тёплая структура для двоих.\n"
        "Можно делать мягко. Можно не идеально.\n\n"
        "Выбирай действие 👇",
        reply_markup=main_menu_kb(state.get("active_day"))
    )

async def cmd_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return ConversationHandler.END
    state = load_state()
    await update.message.reply_text("Ок, отменили.", reply_markup=main_menu_kb(state.get("active_day")))
    return ConversationHandler.END

async def on_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return
    query = update.callback_query
    await query.answer()

    state = load_state()
    remember_profile_name(state, update.effective_user.id, update.effective_user.first_name)
    data = query.data

    if data == "menu_start":
        save_state(state)
        await query.edit_message_text("Выберите день:", reply_markup=day_picker_kb())
        return

    if data == "menu_set_name":
        await query.edit_message_text(
            "✍️ Как тебя называть в отчётах?\n"
            "Напиши имя одним сообщением. Например: «Лиза» или «Андрей».",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Меню", callback_data="back_menu")]])
        )
        return SET_NAME

    if data == "menu_evening":
        active = state.get("active_day") or DAY_FRIDAY
        state["active_day"] = active
        day_state = get_day_state(state, active)
        save_state(state)
        selected = set(day_state.get("evening_choices", []))
        await query.edit_message_text(
            "🌙 Вечерний ритуал. Выбери 1–3 пункта.",
            reply_markup=evening_kb(selected)
        )
        return

    if data == "menu_food":
        await query.edit_message_text(
            "🍽 Меню на день. Выбери набор или впиши своё.\n"
            "Можно мягко. Можно вообще съесть чипсиков.",
            reply_markup=menu_presets_kb()
        )
        return

    if data.startswith("menu_set:"):
        preset = data.split(":", 1)[1]
        active = state.get("active_day") or DAY_SATURDAY
        state["active_day"] = active
        day_state = get_day_state(state, active)
        day_state["menu"] = MENU_PRESETS.get(preset)
        save_state(state)
        await query.edit_message_text("🍽 Меню сохранено.\n\n" + (day_state["menu"] or ""), reply_markup=main_menu_kb(active))
        return

    if data == "menu_custom":
        await query.edit_message_text(
            "✍️ Впиши ваше меню одним сообщением.\n"
            "Например:\n"
            "Завтрак: ...\nОбед: ...\nУжин: ...\nПерекус: ...\n\n"
            "Можно не идеально. Это ориентир.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Меню", callback_data="back_menu")]])
        )
        return MENU_CUSTOM

    if data == "menu_self_write":
        await query.edit_message_text(
            "🧩 Час для себя.\n"
            "Что ты выбираешь для себя сегодня?\n"
            "Напиши одним сообщением. Например: «Чтение 30 минут», «Озеро и тишина», «Рисовать».",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Меню", callback_data="back_menu")]])
        )
        return SET_SELF_HOUR

    if data == "menu_focus":
        active = state.get("active_day")
        if not active:
            await query.edit_message_text(
                "Сначала выбери день через ▶️ Начать день.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Меню", callback_data="back_menu")]])
            )
            return
        day_state = get_day_state(state, active)
        save_state(state)
        await query.edit_message_text(
            focus_text(state, day_state),
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Меню", callback_data="back_menu")]])
        )
        return

    if data == "menu_plan":
        active = state.get("active_day")
        if not active:
            await query.edit_message_text(
                "📅 План дня\n\nСначала выбери день через ▶️ Начать день.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Меню", callback_data="back_menu")]])
            )
            return
        day_state = get_day_state(state, active)
        save_state(state)
        await query.edit_message_text(
            format_plan(state, day_state),
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Меню", callback_data="back_menu")]])
        )
        return

    if data == "menu_report":
        active = state.get("active_day")
        if not active:
            await query.edit_message_text(
                "🧾 Отчёт\n\nСначала выбери день через ▶️ Начать день.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Меню", callback_data="back_menu")]])
            )
            return
        day_state = get_day_state(state, active)
        save_state(state)
        await query.edit_message_text(
            format_report(state, day_state),
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Меню", callback_data="back_menu")]])
        )
        return

    if data == "menu_weekend_report":
        save_state(state)
        await query.edit_message_text(
            weekend_report(state),
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Меню", callback_data="back_menu")]])
        )
        return

    if data == "menu_add_event":
        await query.edit_message_text(
            "➕ Добавить событие\n\n"
            "Напиши одним сообщением, что запланировано.\n"
            "Пример: «Массаж», «Баня», «Озеро», «Кафе».\n\n"
            "Дальше спрошу время (можно пропустить)."
        )
        return ADD_EVENT_TEXT

    if data == "menu_finish":
        active = state.get("active_day")
        if not active:
            await query.edit_message_text(
                "Сначала выбери день через ▶️ Начать день.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Меню", callback_data="back_menu")]])
            )
            return
        day_state = get_day_state(state, active)
        day_state["finished"] = True
        save_state(state)

        report = format_report(state, day_state)
        for uid in ALLOWED_USERS:
            try:
                await context.bot.send_message(chat_id=uid, text=report)
            except Exception:
                pass

        await query.edit_message_text(
            "✅ День завершён. Отчёт отправлен нам обоим.\n"
            "С заботой о нас. Не забудь обнять Лилитку.",
            reply_markup=main_menu_kb(state.get("active_day"))
        )
        return

    if data == "back_menu":
        save_state(state)
        await query.edit_message_text("Выбирайте действие 👇", reply_markup=main_menu_kb(state.get("active_day")))
        return

    # ---- day picker ----
    if data == "pick_friday":
        state["active_day"] = DAY_FRIDAY
        day_state = get_day_state(state, DAY_FRIDAY)
        day_state["started_by"] = update.effective_user.id
        save_state(state)
        await query.edit_message_text(
            "🌙 Пятница запущена. Отмечай пункты (чекбоксы будут сохраняться лично для тебя):",
            reply_markup=tasks_kb(state, day_state, update.effective_user.id)
        )
        return

    if data == "pick_saturday":
        state["active_day"] = DAY_SATURDAY
        day_state = get_day_state(state, DAY_SATURDAY)
        day_state["started_by"] = update.effective_user.id
        save_state(state)
        await query.edit_message_text(
            "☀️ Суббота запущена. Отмечай пункты:",
            reply_markup=tasks_kb(state, day_state, update.effective_user.id)
        )
        return

    if data == "pick_sunday":
        state["active_day"] = DAY_SUNDAY
        day_state = get_day_state(state, DAY_SUNDAY)
        day_state["started_by"] = update.effective_user.id
        save_state(state)
        await query.edit_message_text(
            "🌿 Воскресенье запущено. Отмечай пункты:",
            reply_markup=tasks_kb(state, day_state, update.effective_user.id)
        )
        return

    # ---- task toggles with checkboxes ----
    if data.startswith("toggle:"):
        _, day_name, task_key = data.split(":", 2)
        if state.get("active_day") != day_name:
            await query.answer("Сначала запусти этот день через ▶️ Начать день.", show_alert=True)
            return
        day_state = get_day_state(state, day_name)
        bucket = ensure_user_bucket(day_state, update.effective_user.id)
        bucket[task_key] = not bool(bucket.get(task_key))
        save_state(state)

        await query.edit_message_text(
            f"{day_label(day_name)}. Отмечай пункты:",
            reply_markup=tasks_kb(state, day_state, update.effective_user.id)
        )
        return

    # ---- evening ritual toggles ----
    if data.startswith("even_toggle:"):
        key = data.split(":", 1)[1]
        active = state.get("active_day") or DAY_FRIDAY
        state["active_day"] = active
        day_state = get_day_state(state, active)

        chosen = set(day_state.get("evening_choices", []))
        if key in chosen:
            chosen.remove(key)
        else:
            chosen.add(key)

        day_state["evening_choices"] = sorted(chosen)
        save_state(state)
        await query.edit_message_text("🌙 Вечерний ритуал. Выбери 1–3 пункта.", reply_markup=evening_kb(chosen))
        return

    if data == "even_done":
        await query.edit_message_text(
            "🤍 Принято. Вечер выбран.",
            reply_markup=main_menu_kb(state.get("active_day"))
        )
        return

async def add_event_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return ConversationHandler.END
    state = load_state()
    remember_profile_name(state, update.effective_user.id, update.effective_user.first_name)
    save_state(state)

    text = (update.message.text or "").strip()
    if not text:
        await update.message.reply_text("Напиши название события текстом.")
        return ADD_EVENT_TEXT
    context.user_data["new_event_text"] = text
    await update.message.reply_text("Во сколько? Например 14:00. Или напиши «-» если без времени.")
    return ADD_EVENT_TIME

async def add_event_time(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return ConversationHandler.END

    time_text = (update.message.text or "").strip()
    if time_text == "-" or time_text.lower() in {"нет", "без времени"}:
        time_text = ""

    state = load_state()
    active = state.get("active_day") or DAY_SATURDAY
    state["active_day"] = active

    day_state = get_day_state(state, active)
    day_state["events"].append({
        "time": time_text,
        "text": context.user_data.get("new_event_text", ""),
        "by": update.effective_user.id
    })
    save_state(state)

    await update.message.reply_text(
        "✅ Событие добавлено.\n\n" + format_plan(state, day_state),
        reply_markup=main_menu_kb(active)
    )
    return ConversationHandler.END

async def set_menu_custom(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return ConversationHandler.END
    text = (update.message.text or "").strip()
    if not text:
        await update.message.reply_text("Напиши меню текстом.")
        return MENU_CUSTOM

    state = load_state()
    active = state.get("active_day") or DAY_SATURDAY
    state["active_day"] = active
    day_state = get_day_state(state, active)
    day_state["menu"] = text
    save_state(state)

    await update.message.reply_text("🍽 Меню сохранено.\n\n" + text, reply_markup=main_menu_kb(active))
    return ConversationHandler.END

async def set_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return ConversationHandler.END
    name = (update.message.text or "").strip()
    if not name:
        await update.message.reply_text("Напиши имя одним словом или коротко.")
        return SET_NAME

    state = load_state()
    set_custom_name(state, update.effective_user.id, name)
    save_state(state)

    await update.message.reply_text(
        f"🤍 Запомнил. В отчётах будет: {name}",
        reply_markup=main_menu_kb(state.get("active_day"))
    )
    return ConversationHandler.END

async def set_self_hour(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return ConversationHandler.END
    text = (update.message.text or "").strip()
    if not text:
        await update.message.reply_text("Напиши, что именно ты выбираешь для себя.")
        return SET_SELF_HOUR

    state = load_state()
    active = state.get("active_day") or DAY_SATURDAY
    state["active_day"] = active
    day_state = get_day_state(state, active)
    day_state.setdefault("self_hour", {})[str(update.effective_user.id)] = text
    save_state(state)

    await update.message.reply_text(
        "🧩 Принято. Записал.\n\n" + focus_text(state, day_state),
        reply_markup=main_menu_kb(active)
    )
    return ConversationHandler.END

def main():
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("cancel", cmd_cancel))

    add_event_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(on_menu, pattern="^menu_add_event$")],
        states={
            ADD_EVENT_TEXT: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_event_text)],
            ADD_EVENT_TIME: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_event_time)],
        },
        fallbacks=[CommandHandler("cancel", cmd_cancel)],
        per_user=True,
        per_chat=True,
    )
    app.add_handler(add_event_conv)

    menu_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(on_menu, pattern="^menu_custom$")],
        states={MENU_CUSTOM: [MessageHandler(filters.TEXT & ~filters.COMMAND, set_menu_custom)]},
        fallbacks=[CommandHandler("cancel", cmd_cancel)],
        per_user=True,
        per_chat=True,
    )
    app.add_handler(menu_conv)

    name_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(on_menu, pattern="^menu_set_name$")],
        states={SET_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, set_name)]},
        fallbacks=[CommandHandler("cancel", cmd_cancel)],
        per_user=True,
        per_chat=True,
    )
    app.add_handler(name_conv)

    self_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(on_menu, pattern="^menu_self_write$")],
        states={SET_SELF_HOUR: [MessageHandler(filters.TEXT & ~filters.COMMAND, set_self_hour)]},
        fallbacks=[CommandHandler("cancel", cmd_cancel)],
        per_user=True,
        per_chat=True,
    )
    app.add_handler(self_conv)

    app.add_handler(CallbackQueryHandler(on_menu))
    app.run_polling()

if __name__ == "__main__":
    main()

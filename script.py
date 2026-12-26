import asyncio
import random
import re
import os
import time
from collections import Counter
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import requests
from telethon import TelegramClient
from telethon.sessions import StringSession

# Берем данные из Secrets
API_ID = int(os.environ["API_ID"])
API_HASH = os.environ["API_HASH"]
SESSION_STRING = os.environ["TELEGRAM_SESSION"].strip()

GITHUB_TOKEN = os.getenv("MY_GITHUB_TOKEN", "").strip()
REPO = os.getenv("GITHUB_REPOSITORY", "").strip()

MAIN_BOT = '@deltarune_cases_bot'
COMMAND_MAIN_CASES = "Дельтакейсики"
LOCAL_TZ = ZoneInfo("Europe/Berlin")

# Настройки автопереработки выполненных целей из /wishlist
RECYCLE_ENABLED = True
RECYCLE_DRY_RUN = True      # True = только лог; False = реально отправлять /recycle и подтверждать
RECYCLE_KEEP_BELOW = 1      # Сколько оставлять ниже цели (1 = для цели 100 оставит 99)

# Словарь для задания "Выбери символ по слову «...»"
# Пополняй его, если в логах появятся незнакомые слова
EMOJI_WORDS = {
    "сова": "🦉",
    "арбуз": "🍉",
    "яблоко": "🍎",
    "банан": "🍌",
    "вишня": "🍒",
    "клубника": "🍓",
    "лимон": "🍋",
    "кот": "🐱",
    "кошка": "🐱",
    "собака": "🐶",
    "лиса": "🦊",
    "медведь": "🐻",
    "пингвин": "🐧",
    "рыба": "🐟",
    "дерево": "🌲",
    "цветок": "🌸",
    "огонь": "🔥",
    "вода": "💧",
    "звезда": "⭐",
    "солнце": "☀️",
    "луна": "🌙",
    "сердце": "❤️",
    "дом": "🏠",
    "машина": "🚗",
    "ракета": "🚀",
    "мяч": "⚽",
    "пицца": "🍕",
    "торт": "🎂",
    "ключ": "🔑",
    "замок": "🔒",
    "книга": "📚",
    "часы": "⏰",
    "подарок": "🎁",
    "зонт": "☂️",
    "гитара": "🎸",
    "виноград": "🍇",
    "велосипед": "🚲",
}


def get_sleep_until_active():
    """
    Возвращает 0, если сейчас рабочее время.
    Если сейчас 'тихий час', возвращает количество секунд до следующего разрешения.
    Будни: активно 10:30 - 21:00
    Выходные: активно 08:30 - 22:00
    """
    now = datetime.now(LOCAL_TZ)
    weekday = now.weekday()  # 0 = пн ... 4 = пт, 5 = сб, 6 = вс
    current_minutes = now.hour * 60 + now.minute

    if weekday < 5:
        start_min, end_min = 10 * 60 + 30, 21 * 60
    else:
        start_min, end_min = 8 * 60 + 30, 22 * 60

    if start_min <= current_minutes < end_min:
        return 0

    if current_minutes < start_min:
        next_start = now.replace(hour=start_min // 60, minute=start_min % 60, second=0, microsecond=0)
    else:
        tomorrow = now + timedelta(days=1)
        next_start_min = (10 * 60 + 30) if tomorrow.weekday() < 5 else (8 * 60 + 30)
        next_start = tomorrow.replace(hour=next_start_min // 60, minute=next_start_min % 60, second=0, microsecond=0)

    seconds_to_wait = int((next_start - now).total_seconds())
    return max(seconds_to_wait, 60)


def restart_workflow():
    print("Время сессии подошло к концу. Отправляем запрос на перезапуск...", flush=True)
    if not REPO or not GITHUB_TOKEN:
        print("Ошибка: REPO или MY_GITHUB_TOKEN не заданы.", flush=True)
        return

    url = f"https://api.github.com/repos/{REPO}/dispatches"
    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json"
    }
    data = {"event_type": "restart_bot"}

    response = requests.post(url, headers=headers, json=data)
    if response.status_code == 204:
        print("✅ Новый Workflow успешно запущен!", flush=True)
    else:
        print(f"❌ Не удалось перезапустить: {response.status_code}, {response.text}", flush=True)


def parse_cooldown_time(text: str) -> int:
    """Парсит текст вида 'Попробуй через 13м 16с' или 'через 60 с'."""
    if not text:
        return 0

    minutes_match = re.search(r'(\d+)\s*м', text)
    seconds_match = re.search(r'(\d+)\s*с', text)

    if not minutes_match and not seconds_match:
        return 0

    minutes = int(minutes_match.group(1)) if minutes_match else 0
    seconds = int(seconds_match.group(1)) if seconds_match else 0

    return (minutes * 60) + seconds


def find_captcha_button(message):
    """Анализирует текст капчи и возвращает (кнопка, причина) или (None, None)."""
    if not message.text or not message.buttons:
        return None, None

    text = message.text
    text_lower = text.lower()

    buttons = [btn for row in message.buttons for btn in row]
    if len(buttons) < 2:
        return None, None

    # 1. Вариация: "Найди 🍉"
    match_find = re.search(r"найди\s+(\S+)", text_lower)
    if match_find and "лишний" not in text_lower:
        orig_match = re.search(r"[Нн]айди\s+(\S+)", text)
        target = orig_match.group(1).strip() if orig_match else ""
        for btn in buttons:
            if btn.text.strip() == target or target in btn.text:
                return btn, f"поиск символа {target}"

    # 2. Вариация: "Найди лишний символ"
    if "лишний символ" in text_lower:
        texts = [btn.text.strip() for btn in buttons]
        counts = Counter(texts)
        for btn in buttons:
            if counts[btn.text.strip()] == 1:
                return btn, f"лишний символ {btn.text.strip()}"

    # 3. Вариация: "Выбери символ по слову «сова»"
    match_word = re.search(r"«([^»]+)»", text)
    if "по слову" in text_lower and match_word:
        word = match_word.group(1).strip().lower()
        target_emoji = EMOJI_WORDS.get(word)
        if target_emoji:
            for btn in buttons:
                if target_emoji in btn.text:
                    return btn, f"слово «{word}» -> {target_emoji}"
        else:
            print(
                f"[КАПЧА] ⚠️ Незнакомое слово: «{word}». Кнопки: {[b.text for b in buttons]}",
                flush=True
            )
            return None, None

    return None, None


def parse_wishlist_page(text: str):
    """
    Парсит страницу /wishlist и возвращает список словарей:
    [{"name": "Jevil", "have": 44, "goal": 100}, ...]
    """
    if not text:
        return []

    results = []
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for i, line in enumerate(lines):
        m_stats = re.search(r"есть\s*/\s*цель\s*:\s*(\d+)\s*/\s*(\d+)", line.lower())
        if not m_stats or i == 0:
            continue

        have = int(m_stats.group(1))
        goal = int(m_stats.group(2))

        title_line = lines[i - 1]
        title_clean = re.sub(r"\s*\[[^\]]+\]\s*$", "", title_line)
        title_clean = re.sub(r"^[^A-Za-zА-Яа-яЁё0-9]+", "", title_clean).strip()

        if title_clean:
            results.append({"name": title_clean, "have": have, "goal": goal})

    return results


def parse_page_indicator(text: str):
    """Ищет индикатор страницы вида '2/10' и возвращает (текущая, всего) или (None, None)."""
    if not text:
        return None, None
    for line in text.splitlines():
        m = re.search(r"(?<!\d)(\d{1,2})/(\d{1,2})(?!\d)", line.strip())
        if m and "есть / цель" not in line.lower():
            cur, total = int(m.group(1)), int(m.group(2))
            if 1 <= cur <= total <= 50:
                return cur, total
    return None, None


async def check_and_recycle_completed(client):
    """Проходит по всем страницам /wishlist и перерабатывает выполненные цели."""
    if not RECYCLE_ENABLED:
        return

    print(f"\n[{MAIN_BOT}] ♻️ Проверяем /wishlist на выполненные цели...", flush=True)
    try:
        sent = await client.send_message(MAIN_BOT, "/wishlist", silent=True)
    except Exception as e:
        print(f"[{MAIN_BOT}] ❌ Ошибка отправки /wishlist: {e}", flush=True)
        return

    wl_msg = None
    for _ in range(15):
        await asyncio.sleep(random.uniform(1.0, 1.8))
        async for msg in client.iter_messages(MAIN_BOT, limit=5, min_id=sent.id):
            if msg.text and "wishlist" in msg.text.lower() and msg.buttons:
                wl_msg = msg
                break
        if wl_msg:
            break

    if not wl_msg:
        print(f"[{MAIN_BOT}] ⚠️ Не удалось получить ответ на /wishlist.", flush=True)
        return

    to_recycle = []
    seen_pages = set()

    for _ in range(25):
        cur_page, total_pages = parse_page_indicator(wl_msg.text)
        page_key = (cur_page, total_pages) if cur_page else wl_msg.text[:80]

        if page_key not in seen_pages:
            seen_pages.add(page_key)
            cards = parse_wishlist_page(wl_msg.text)
            for c in cards:
                if c["have"] >= c["goal"] and c["goal"] > RECYCLE_KEEP_BELOW:
                    target_left = c["goal"] - RECYCLE_KEEP_BELOW
                    amount = c["have"] - target_left
                    if amount > 0:
                        to_recycle.append((c["name"], amount, c["have"], c["goal"]))

        if cur_page and total_pages and cur_page >= total_pages:
            break

        next_btn = None
        if wl_msg.buttons:
            for row in wl_msg.buttons:
                for btn in row:
                    if "далее" in btn.text.lower():
                        next_btn = btn
                        break
                if next_btn:
                    break

        if not next_btn:
            break

        old_text = wl_msg.text
        try:
            await asyncio.sleep(random.uniform(1.0, 2.0))
            await next_btn.click()
        except Exception as e:
            print(f"[{MAIN_BOT}] ❌ Ошибка листания /wishlist: {e}", flush=True)
            break

        updated = False

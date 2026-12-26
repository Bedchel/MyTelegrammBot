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
        for _ in range(10):
            await asyncio.sleep(random.uniform(0.8, 1.4))
            refreshed = await client.get_messages(MAIN_BOT, ids=wl_msg.id)
            if refreshed and refreshed.text and refreshed.text != old_text:
                wl_msg = refreshed
                updated = True
                break
        if not updated:
            break

    if wl_msg.buttons:
        for row in wl_msg.buttons:
            for btn in row:
                if "закрыть" in btn.text.lower():
                    try:
                        await btn.click()
                    except Exception:
                        pass
                    break

    if not to_recycle:
        print(f"[{MAIN_BOT}] ♻️ Выполненных целей в /wishlist нет.", flush=True)
        return

    print(f"[{MAIN_BOT}] ♻️ Найдено выполненных целей: {len(to_recycle)}", flush=True)
    for name, amount, have, goal in to_recycle:
        cmd = f"/recycle {name} {amount}"
        if RECYCLE_DRY_RUN:
            print(
                f"[{MAIN_BOT}] [DRY_RUN] Переработал бы: '{cmd}' (было {have}/{goal}, останется {have - amount})",
                flush=True
            )
            continue

        try:
            r_sent = await client.send_message(MAIN_BOT, cmd, silent=True)
            print(
                f"[{MAIN_BOT}] ♻️ Отправлено: '{cmd}' (было {have}/{goal}, останется {have - amount})",
                flush=True
            )
            await asyncio.sleep(random.uniform(1.5, 2.5))

            # Подтверждаем переработку в сообщении "Подтверждение переработки"
            async for msg in client.iter_messages(MAIN_BOT, limit=4, min_id=r_sent.id):
                if msg.text and "подтверждение переработки" in msg.text.lower() and msg.buttons:
                    for row in msg.buttons:
                        for btn in row:
                            if "подтвердить" in btn.text.lower():
                                await asyncio.sleep(random.uniform(0.8, 1.8))
                                await btn.click()
                                print(f"[{MAIN_BOT}] ✅ Нажата кнопка: '{btn.text}'", flush=True)
                                break
            await asyncio.sleep(random.uniform(2.0, 4.0))
        except Exception as e:
            print(f"[{MAIN_BOT}] ❌ Ошибка при переработке '{name}': {e}", flush=True)


async def send_command_to_bot(client):
    """Шлет Дельтакейсики в ЛС боту, проходит капчу и возвращает (кулдаун, была_ли_кнопка)."""
    try:
        sent_msg = await client.send_message(MAIN_BOT, COMMAND_MAIN_CASES, silent=True)
        print(f"[{MAIN_BOT}] Отправлена команда: '{COMMAND_MAIN_CASES}'", flush=True)
    except Exception as e:
        print(f"[{MAIN_BOT}] Ошибка при отправке: {e}", flush=True)
        return 0, False

    cooldown_time = 0
    button_clicked = False
    captcha_active = False
    last_captcha_state = None
    attempts = 0
    max_attempts = 6

    for _ in range(30):
        await asyncio.sleep(random.uniform(1.2, 2.2))
        async for message in client.iter_messages(MAIN_BOT, limit=5, min_id=sent_msg.id):
            if not message.text:
                continue

            text_lower = message.text.lower()

            # --- Обработка блокировки: "Слишком много ошибок. Запроси кейс через 60 с." ---
            if "слишком много ошибок" in text_lower or "запроси кейс через" in text_lower:
                parsed = parse_cooldown_time(message.text)
                cooldown_time = parsed if parsed > 0 else 60
                print(
                    f"[{MAIN_BOT}] ⚠️ Слишком много ошибок! Ждём {cooldown_time} сек. перед повторной попыткой.",
                    flush=True
                )
                return cooldown_time, False

            # --- Обработка капчи (любой шаг, включая откат к 1/2) ---
            if message.buttons and (
                "шаг " in text_lower
                or "найди лишний" in text_lower
                or "по слову" in text_lower
                or ("найди " in text_lower and len([b for r in message.buttons for b in r]) >= 6)
            ):
                captcha_active = True
                btn_texts = tuple(b.text.strip() for r in message.buttons for b in r)
                current_state = (message.text.strip(), btn_texts)

                if current_state == last_captcha_state:
                    break

                if attempts >= max_attempts:
                    print(f"[{MAIN_BOT}] ⚠️ Достигнут лимит попыток капчи ({max_attempts}).", flush=True)
                    return random.randint(62, 75), False

                btn, reason = find_captcha_button(message)
                if btn:
                    try:
                        # Имитируем время на чтение и поиск кнопки
                        think_time = random.uniform(1.2, 3.2)
                        await asyncio.sleep(think_time)

                        await btn.click()
                        last_captcha_state = current_state
                        attempts += 1
                        button_clicked = True
                        step_info = "шаг 1" if "шаг 1" in text_lower else ("шаг 2" if "шаг 2" in text_lower else "капча")
                        print(
                            f"[{MAIN_BOT}] 🧩 {step_info} (попытка {attempts}): нажал '{btn.text}' ({reason}) через {think_time:.1f}с",
                            flush=True
                        )
                        await asyncio.sleep(random.uniform(1.2, 2.5))
                        break
                    except Exception as e:
                        print(f"[{MAIN_BOT}] ❌ Ошибка нажатия кнопки капчи: {e}", flush=True)
                else:
                    return 0, button_clicked

            # --- Обычное подтверждение открытия кейса кнопкой ---
            if "подтверди открытие кейса" in text_lower and message.buttons:
                try:
                    for row in message.buttons:
                        for button in row:
                            if "открыть кейс" in button.text.lower():
                                await asyncio.sleep(random.uniform(1.0, 2.5))
                                await button.click()
                                button_clicked = True
                                print(f"[{MAIN_BOT}] ✅ Кнопка 'Открыть кейс' нажата!", flush=True)
                                break
                except Exception as e:
                    print(f"[{MAIN_BOT}] ❌ Ошибка нажатия кнопки: {e}", flush=True)

            # --- Чтение обычного кулдауна ---
            if "на кулдауне" in text_lower or "попробуй через" in text_lower:
                cooldown = parse_cooldown_time(message.text)
                if cooldown > 0:
                    cooldown_time = cooldown
                    break

        if cooldown_time > 0:
            break
        if button_clicked and not captcha_active:
            break

    return cooldown_time, button_clicked


async def process_full_cycle(client):
    """Первый запрос открывает кейс, второй — узнаёт точный таймер до следующего."""
    cooldown, button_clicked = await send_command_to_bot(client)

    if button_clicked or cooldown == 0:
        await asyncio.sleep(random.uniform(2.5, 5.5))
        print(f"[{MAIN_BOT}] Запрашиваем таймер до следующего кейса...", flush=True)
        second_cooldown, _ = await send_command_to_bot(client)
        if second_cooldown > 0:
            cooldown = second_cooldown

    return cooldown


async def main():
    if not SESSION_STRING:
        raise ValueError("Секрет TELEGRAM_SESSION пустой!")

    client = TelegramClient(StringSession(SESSION_STRING), API_ID, API_HASH)
    print("Подключаемся к Telegram...", flush=True)
    await asyncio.wait_for(client.connect(), timeout=15)

    if not await client.is_user_authorized():
        raise RuntimeError("Сессия недействительна! Обновите TELEGRAM_SESSION.")

    print("Юзербот успешно авторизован!", flush=True)

    session_start = time.monotonic()
    MAX_SESSION_SECONDS = int(4.5 * 3600)  # жёсткий потолок: 4.5 часа (с запасом до лимита 6ч)

    recycled_this_session = False
    
    try:
        for circle in range(7):
            print(f"\n--- Круг {circle + 1}/7 ---", flush=True)

            # Проверяем, можно ли сейчас писать по расписанию
            quiet_sleep = get_sleep_until_active()
            if quiet_sleep > 0:
                extra = random.randint(60, 720)
                total_quiet = quiet_sleep + extra
                elapsed = time.monotonic() - session_start
                remaining_budget = MAX_SESSION_SECONDS - elapsed

                # Если осталось меньше 5 минут бюджета — сразу перезапускаемся
                if remaining_budget < 300:
                    print("⏱️ Лимит сессии почти исчерпан перед тихим часом. Перезапускаемся...", flush=True)
                    break

                # Спим не дольше остатка бюджета сессии (максимум 4 часа)
                chunk = int(min(total_quiet, 14400, remaining_budget))
                now_str = datetime.now(LOCAL_TZ).strftime("%H:%M")
                print(
                    f"🌙 Сейчас тихий час ({now_str} по Берлину). "
                    f"Спим {chunk // 60} мин. и перезапускаем сессию.",
                    flush=True
                )
                await asyncio.sleep(chunk)
                break  # ← гарантированно выходим в finally -> restart_workflow()

            # Случайный пропуск кейса (~4% шанс = примерно 1 пропуск в 2–3 дня)
            if random.random() < 0.04:
                skip_sleep = random.randint(1800, 2700)  # спим 30–45 минут, пропуская этот кейс
                print(
                    f"🎲 Случайный пропуск кейса для реалистичности! "
                    f"Спим {skip_sleep // 60}м {skip_sleep % 60}с.",
                    flush=True
                )
                if (time.monotonic() - session_start) + skip_sleep >= MAX_SESSION_SECONDS:
                    print("⏱️ Сон пропуска превысил бы лимит 4.5 ч. Перезапускаемся...", flush=True)
                    break
                await asyncio.sleep(skip_sleep)
                continue

            if not client.is_connected():
                await client.connect()
                
            cooldown = await process_full_cycle(client)

            if not recycled_this_session:
                await check_and_recycle_completed(client)
                recycled_this_session = True

            if cooldown > 0:
                if cooldown <= 120:
                    # Короткий таймер от ошибки ("Слишком много ошибок"): спим от 1.3 до 2.7 минут (78–160 с)
                    sleep_time = max(cooldown, 0) + random.randint(18, 100)
                    sleep_time = max(78, min(sleep_time, 180))
                    print(f"⚠️ Ошибка/короткий кулдаун: {cooldown} сек", flush=True)
                    print(f"😴 Повторим через: {sleep_time} сек ({sleep_time // 60}м {sleep_time % 60}с)", flush=True)
                else:
                    # Обычный кулдаун кейса: твоя стандартная пауза + 0,3–10.9 минут
                    extra_delay = random.randint(20, 650)
                    sleep_time = cooldown + extra_delay
                    print(f"⏱️ Кулдаун: {cooldown} сек ({cooldown // 60}м {cooldown % 60}с)", flush=True)
                    print(f"😴 Спим: {sleep_time} сек ({sleep_time // 60}м {sleep_time % 60}с) [+{extra_delay}с рандом]", flush=True)
            else:
                sleep_time = random.randint(1830, 2420)
                print(f"😴 Таймер не найден. Спим рандомно: {sleep_time} сек ({sleep_time // 60}м {sleep_time % 60}с)", flush=True)

            print(f"Круг {circle + 1} завершен.", flush=True)
            if (time.monotonic() - session_start) + sleep_time >= MAX_SESSION_SECONDS:
                print("⏱️ Следующий сон превысил бы лимит 4.5 ч. Завершаем сессию и перезапускаемся...", flush=True)
                break
            await asyncio.sleep(sleep_time)
    finally:
        await client.disconnect()

    restart_workflow()


if __name__ == '__main__':
    asyncio.run(main())

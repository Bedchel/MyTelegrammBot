
import asyncio
import re
import os
import requests

from telethon import TelegramClient
from telethon.sessions import StringSessionСкинь просто весь код:
import asyncio
import re
import os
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
COMMAND_MAIN_CASES = "/open DELTARUNE"
DEFAULT_SLEEP_TIME = 2130  # 35.5 минут, если кулдаун не распознан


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
    """Парсит текст вида 'Попробуй через 13м 16с' или 'через 59с'."""
    if not text:
        return 0

    minutes_match = re.search(r'(\d+)\s*м', text)
    seconds_match = re.search(r'(\d+)\s*с', text)

    if not minutes_match and not seconds_match:
        return 0

    minutes = int(minutes_match.group(1)) if minutes_match else 0
    seconds = int(seconds_match.group(1)) if seconds_match else 0

    return (minutes * 60) + seconds


async def send_command_to_bot(client):
    """Шлет /open DELTARUNE в ЛС боту, нажимает кнопку или возвращает кулдаун."""
    try:
        sent_msg = await client.send_message(MAIN_BOT, COMMAND_MAIN_CASES, silent=True)
        print(f"[{MAIN_BOT}] Отправлена команда: '{COMMAND_MAIN_CASES}'", flush=True)
    except Exception as e:
        print(f"[{MAIN_BOT}] Ошибка при отправке: {e}", flush=True)
        return 0, False

    cooldown_time = 0
    button_clicked = False

    for _ in range(10):
        await asyncio.sleep(1)
        async for message in client.iter_messages(MAIN_BOT, limit=5, min_id=sent_msg.id):
            if not message.text:
                continue

            text_lower = message.text.lower()

            # Подтверждение открытия кейса кнопкой
            if "подтверди открытие кейса" in text_lower and message.buttons:
                try:
                    for row in message.buttons:
                        for button in row:
                            if "открыть кейс" in button.text.lower():
                                await button.click()
                                button_clicked = True
                                print(f"[{MAIN_BOT}] ✅ Кнопка 'Открыть кейс' нажата!", flush=True)
                                break
                except Exception as e:
                    print(f"[{MAIN_BOT}] ❌ Ошибка нажатия кнопки: {e}", flush=True)

            # Чтение кулдауна
            if "на кулдауне" in text_lower or "попробуй через" in text_lower:
                cooldown = parse_cooldown_time(message.text)
                if cooldown > 0:
                    cooldown_time = cooldown
                    break

        if cooldown_time > 0 or button_clicked:
            break

    return cooldown_time, button_clicked


async def process_full_cycle(client):
    """Первый запрос открывает кейс, второй — узнаёт точный таймер до следующего."""
    cooldown, button_clicked = await send_command_to_bot(client)

    if button_clicked or cooldown == 0:
        await asyncio.sleep(3)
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

    try:
        for circle in range(10):
            print(f"\n--- Круг {circle + 1}/10 ---", flush=True)

            if not client.is_connected():
                await client.connect()

            cooldown = await process_full_cycle(client)

            if cooldown > 0:
                sleep_time = cooldown + 330
                print(f"⏱️ Кулдаун: {cooldown} сек ({cooldown // 60}м {cooldown % 60}с)", flush=True)
                print(f"😴 Спим: {sleep_time} сек ({sleep_time // 60}м {sleep_time % 60}с)", flush=True)
            else:
                sleep_time = DEFAULT_SLEEP_TIME
                print(f"😴 Таймер не найден. Спим стандартно: {sleep_time} сек ({sleep_time // 60}м)", flush=True)

            print(f"Круг {circle + 1} завершен.", flush=True)
            await asyncio.sleep(sleep_time)
    finally:
        await client.disconnect()

    restart_workflow()


if __name__ == '__main__':
    asyncio.run(main())
from telethon.tl.functions.messages import (
    ImportChatInviteRequest,
    CheckChatInviteRequest
)
from telethon.tl.types import ChatInviteAlready


# ==========================================
# НАСТРОЙКИ
# ==========================================

API_ID = int(os.environ["API_ID"])
API_HASH = os.environ["API_HASH"]
SESSION_STRING = os.environ["TELEGRAM_SESSION"].strip()

GITHUB_TOKEN = os.getenv("MY_GITHUB_TOKEN", "").strip()
REPO = os.getenv("GITHUB_REPOSITORY", "").strip()

GROUP_LINK = "https://t.me/+zqmGxySBGZg4ZmQy"

COMMAND_MAIN_CASES = "/open DELTARUNE"

DEFAULT_SLEEP_TIME = 2130  # 35.5 минут

TARGET_CHAT = None


# ==========================================
# ПОДКЛЮЧЕНИЕ К ГРУППЕ
# ==========================================

async def get_target_chat(client):
    invite_hash = GROUP_LINK.split("+")[-1]

    invite = await client(
        CheckChatInviteRequest(invite_hash)
    )

    if isinstance(invite, ChatInviteAlready):
        print("Уже состоим в группе!", flush=True)
        return invite.chat

    updates = await client(
        ImportChatInviteRequest(invite_hash)
    )

    if not updates.chats:
        raise RuntimeError("Не удалось получить группу.")

    print("Успешно вступили в группу!", flush=True)

    return updates.chats[0]


# ==========================================
# ПЕРЕЗАПУСК GITHUB WORKFLOW
# ==========================================

def restart_workflow():
    print(
        "Время сессии подошло к концу. "
        "Отправляем запрос на перезапуск...",
        flush=True
    )

    if not REPO or not GITHUB_TOKEN:
        print("Ошибка: REPO или MY_GITHUB_TOKEN не заданы.", flush=True)
        return

    url = f"https://api.github.com/repos/{REPO}/dispatches"

    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json"
    }

    data = {"event_type": "restart_bot"}

    response = requests.post(
        url,
        headers=headers,
        json=data,
        timeout=20
    )

    if response.status_code == 204:
        print("✅ Новый Workflow успешно запущен!", flush=True)
    else:
        print(
            f"❌ Не удалось перезапустить: "
            f"{response.status_code}, {response.text}",
            flush=True
        )


# ==========================================
# ПАРСИНГ КУЛДАУНА
# ==========================================

def parse_cooldown_time(text: str) -> int:
    if not text:
        return 0

    minutes_match = re.search(r'(\d+)\s*м', text)
    seconds_match = re.search(r'(\d+)\s*с', text)

    if not minutes_match and not seconds_match:
        return 0

    minutes = int(minutes_match.group(1)) if minutes_match else 0
    seconds = int(seconds_match.group(1)) if seconds_match else 0

    return minutes * 60 + seconds


# ==========================================
# ОТПРАВКА КОМАНДЫ
# ==========================================

async def send_command_to_bot(client):
    try:
        sent_msg = await client.send_message(
            TARGET_CHAT,
            COMMAND_MAIN_CASES,
            silent=True
        )

        print(
            f"[GROUP] Отправлена команда: "
            f"'{COMMAND_MAIN_CASES}'",
            flush=True
        )

    except Exception as e:
        print(f"[GROUP] Ошибка при отправке: {e}", flush=True)
        return 0, False

    cooldown_time = 0
    button_clicked = False

    for _ in range(10):
        await asyncio.sleep(1)

        async for message in client.iter_messages(
            TARGET_CHAT,
            limit=5,
            min_id=sent_msg.id
        ):

            if not message.text:
                continue

            text_lower = message.text.lower()

            # Подтверждение открытия кейса
            if (
                "подтверди открытие кейса" in text_lower
                and message.buttons
            ):
                try:
                    for row in message.buttons:
                        for button in row:
                            if (
                                button.text
                                and "открыть кейс" in button.text.lower()
                            ):
                                await button.click()
                                button_clicked = True

                                print(
                                    "[GROUP] Кнопка подтверждения нажата!",
                                    flush=True
                                )
                                break

                except Exception as e:
                    print(
                        f"[GROUP] Ошибка нажатия кнопки: {e}",
                        flush=True
                    )

            # Чтение кулдауна
            if (
                "на кулдауне" in text_lower
                or "попробуй через" in text_lower
            ):
                cooldown = parse_cooldown_time(message.text)

                if cooldown > 0:
                    cooldown_time = cooldown
                    break

        if cooldown_time > 0 or button_clicked:
            break

    return cooldown_time, button_clicked


# ==========================================
# ПОЛНЫЙ ЦИКЛ
# ==========================================

async def process_full_cycle(client):
    cooldown, button_clicked = await send_command_to_bot(client)

    if button_clicked or cooldown == 0:
        await asyncio.sleep(3)

        print(
            "[GROUP] Запрашиваем таймер до следующего кейса...",
            flush=True
        )

        second_cooldown, _ = await send_command_to_bot(client)

        if second_cooldown > 0:
            cooldown = second_cooldown

    return cooldown


# ==========================================
# MAIN
# ==========================================

async def main():
    if not SESSION_STRING:
        raise ValueError("Секрет TELEGRAM_SESSION пустой!")

    global TARGET_CHAT

    client = TelegramClient(
        StringSession(SESSION_STRING),
        API_ID,
        API_HASH
    )

    print("Подключаемся к Telegram...", flush=True)

    await asyncio.wait_for(
        client.connect(),
        timeout=15
    )

    if not await client.is_user_authorized():
        raise RuntimeError(
            "Сессия недействительна! Обновите TELEGRAM_SESSION."
        )

    print("Юзербот успешно авторизован!", flush=True)

    try:
        TARGET_CHAT = await get_target_chat(client)

        print(
            f"Целевая группа: {TARGET_CHAT.title}",
            flush=True
        )

        for circle in range(10):
            print(
                f"\n--- Круг {circle + 1}/10 ---",
                flush=True
            )

            if not client.is_connected():
                await client.connect()

            cooldown = await process_full_cycle(client)

            if cooldown > 0:
                sleep_time = cooldown + 330

                print(
                    f"⏱️ Кулдаун: {cooldown} сек "
                    f"({cooldown // 60}м {cooldown % 60}с)",
                    flush=True
                )

                print(
                    f"😴 Спим: {sleep_time} сек "
                    f"({sleep_time // 60}м {sleep_time % 60}с)",
                    flush=True
                )

            else:
                sleep_time = DEFAULT_SLEEP_TIME

                print(
                    f"😴 Таймер не найден. "
                    f"Спим стандартно: {sleep_time} сек "
                    f"({sleep_time // 60}м)",
                    flush=True
                )

            print(
                f"Круг {circle + 1} завершен.",
                flush=True
            )

            await asyncio.sleep(sleep_time)

    finally:
        await client.disconnect()

    restart_workflow()


if __name__ == '__main__':
    asyncio.run(main())

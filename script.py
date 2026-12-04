import asyncio
import os
from telethon import TelegramClient
from telethon.sessions import StringSession

API_ID = int(os.environ["API_ID"])
API_HASH = os.environ["API_HASH"]
SESSION = os.environ["TELEGRAM_SESSION"].strip()

CHATS = ['@deltarune_cases_bot']
COMMAND = "/open DELTARUNE"


async def process_chat(client, chat):
    try:
        sent_msg = await client.send_message(chat, COMMAND, silent=True)
        print(f"[{chat}] Команда '{COMMAND}' отправлена.", flush=True)
    except Exception as e:
        print(f"[{chat}] Ошибка при отправке: {e}", flush=True)
        return

    for _ in range(10):
        await asyncio.sleep(1)
        async for message in client.iter_messages(chat, limit=5, min_id=sent_msg.id):
            if not message.text:
                continue

            text_lower = message.text.lower()

            if "подтверди открытие кейса" in text_lower and message.buttons:
                for row in message.buttons:
                    for button in row:
                        if "открыть кейс" in button.text.lower():
                            await button.click()
                            print(f"[{chat}] ✅ Кнопка 'Открыть кейс' нажата!", flush=True)
                            return

            if "на кулдауне" in text_lower or "попробуй через" in text_lower:
                print(f"[{chat}] ⏳ Кейс на кулдауне: {message.text.splitlines()[0]}", flush=True)
                return


async def main():
    if not SESSION:
        raise ValueError("Секрет TELEGRAM_SESSION пустой!")

    client = TelegramClient(StringSession(SESSION), API_ID, API_HASH)
    print("Подключаемся к Telegram...", flush=True)
    
    # Таймаут 15 секунд на подключение, чтобы не висеть вечно
    await asyncio.wait_for(client.connect(), timeout=15)

    # Проверяем, авторизована ли сессия (вместо зависания на вводе номера)
    if not await client.is_user_authorized():
        raise RuntimeError("Сессия недействительна или слетела! Сгенерируйте новую TELEGRAM_SESSION.")

    print("Юзербот успешно авторизован!", flush=True)

    try:
        for chat in CHATS:
            await process_chat(client, chat)
            await asyncio.sleep(3)
    finally:
        await client.disconnect()
        print("Работа завершена.", flush=True)


if __name__ == '__main__':
    asyncio.run(main())

import asyncio
import os
from telethon import TelegramClient
from telethon.sessions import StringSession

# Берем данные из переменных окружения
API_ID = int(os.environ["API_ID"])
API_HASH = os.environ["API_HASH"]
SESSION = os.environ["TELEGRAM_SESSION"].strip()

# Список чатов или бот (например, ['@deltarune_cases_bot'])
CHATS = ['@deltarune_cases_bot']
COMMAND = "/open DELTARUNE"


async def process_chat(client, chat):
    try:
        sent_msg = await client.send_message(chat, COMMAND, silent=True)
        print(f"[{chat}] Команда '{COMMAND}' отправлена.", flush=True)
    except Exception as e:
        print(f"[{chat}] Ошибка при отправке: {e}", flush=True)
        return

    # Ждем ответ от бота (до 10 секунд)
    for _ in range(10):
        await asyncio.sleep(1)
        async for message in client.iter_messages(chat, limit=5, min_id=sent_msg.id):
            if not message.text:
                continue

            text_lower = message.text.lower()

            # Если нужно подтвердить открытие кнопкой
            if "подтверди открытие кейса" in text_lower and message.buttons:
                for row in message.buttons:
                    for button in row:
                        if "открыть кейс" in button.text.lower():
                            await button.click()
                            print(f"[{chat}] ✅ Кнопка 'Открыть кейс' нажата!", flush=True)
                            return

            # Если кейс уже на кулдауне
            if "на кулдауне" in text_lower or "попробуй через" in text_lower:
                print(f"[{chat}] ⏳ Кейс на кулдауне: {message.text.splitlines()[0]}", flush=True)
                return


async def main():
    async with TelegramClient(StringSession(SESSION), API_ID, API_HASH) as client:
        print("Юзербот запущен для разовой проверки!", flush=True)

        for chat in CHATS:
            await process_chat(client, chat)
            await asyncio.sleep(3)

        print("Работа завершена. Ожидаем следующего запуска по расписанию.", flush=True)


if __name__ == '__main__':
    asyncio.run(main())

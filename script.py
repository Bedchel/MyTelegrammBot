import asyncio
import random
import os

from telethon import TelegramClient
from telethon.sessions import StringSession

api_id = int(os.environ["API_ID"])
api_hash = os.environ["API_HASH"]
session = os.environ["TELEGRAM_SESSION"]

CHATS = ['@chat_one_username', '@chat_two_username']
COMMAND = "/open DELTARUNE"


async def main():
    async with TelegramClient(
        StringSession(session),
        api_id,
        api_hash
    ) as client:

        print("Юзербот запущен!")

        while True:
            for chat in CHATS:
                try:
                    await client.send_message(chat, COMMAND)
                    print(f"Сообщение отправлено в {chat}")
                    await asyncio.sleep(5)

                except Exception as e:
                    print(f"Ошибка при отправке в {chat}: {e}")

            sleep_time = random.randint(1860, 2100)

            print(
                f"Ожидание: {sleep_time // 60} мин. "
                f"{sleep_time % 60} сек."
            )

            await asyncio.sleep(sleep_time)


if __name__ == '__main__':
    asyncio.run(main())

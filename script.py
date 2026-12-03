import asyncio
import random
from telethon import TelegramClient

# Ваши данные из my.telegram.org
import os

api_id = int(os.environ["TELEGRAM_API_ID"])
api_hash = os.environ["TELEGRAM_API_HASH"]
# Список чатов (username или ID)
CHATS = ['@chat_one_username', '@chat_two_username']
COMMAND = "/open DELTARUNE"


async def main():
    async with TelegramClient('my_session', api_id, api_hash) as client:
        print("Юзербот запущен и начинает работу...")

        while True:
            for chat in CHATS:
                try:
                    await client.send_message(chat, COMMAND)
                    print(f"Сообщение успешно отправлено в {chat}")
                    # Короткая пауза между отправкой в разные чаты (например, 5 секунд)
                    await asyncio.sleep(5)
                except Exception as e:
                    print(f"Не удалось отправить в {chat}: {e}")

            # Генерируем случайное время ожидания от 31 до 35 минут.
            # 31 минута = 1860 секунд, 35 минут = 2100 секунд
            sleep_time = random.randint(1860, 2100)

            print(f"Ждем {sleep_time // 60} мин. и {sleep_time % 60} сек. перед следующим кругом...")
            await asyncio.sleep(sleep_time)


if __name__ == '__main__':
    asyncio.run(main())

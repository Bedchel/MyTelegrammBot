import asyncio
import random
from telethon import TelegramClient

# Ваши данные из my.telegram.org
api_id = 14915416750443
api_hash = 'MIIBCgKCAQEA6LszBcC1LGzyr992NzE0ieY+BSaOW622Aa9Bd4ZHLl+TuFQ4lo4g5nKaMBwK/BIb9xUfg0Q29/2mgIR6Zr9krM7HjuIcCzFvDtr+L0GQjae9H0pRB2OO62cECs5HKhT5DZ98K33vmWiLowc621dQuwKWSQKjWf50XYFw42h21P2KXUGyp2y/+aEyZ+uVgLLQbRA1dEjSDZ2iGRy12Mk5gpYc397aYp438fsJoHIgJ2lgMv5h7WY9t6N/byY9Nw9p21Og3AoXSL2q/2IJ1WRUhebgAdGVMlV1fkuOQoEzR7EdpqtQD9Cs5+bfo3Nhmcyvk5ftB0WkJ9z6bNZ7yxrP8wIDAQAB'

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
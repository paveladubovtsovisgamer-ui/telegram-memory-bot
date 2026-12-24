import asyncio
import logging
import os

from collections import defaultdict

from aiogram import Bot, Dispatcher, F, BaseMiddleware
from aiogram.enums import ChatType
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, BotCommand
from dotenv import load_dotenv

# Загружаем настройки
load_dotenv()

from database import (
    create_tables,
    save_message,
    clear_history,
    search_facts
)

from memory import remember, show_memory, forget
from ai import ask_ai


# НАСТРОЙКА БОТА

BOT_TOKEN = os.getenv("NEW_BOT_TOKEN")

if not BOT_TOKEN:
    raise ValueError("Не найден BOT_TOKEN в файле .env")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


# ПОСЛЕДОВАТЕЛЬНАЯ ОБРАБОТКА СООБЩЕНИЙ

class UserLockMiddleware(BaseMiddleware):

    def __init__(self):
        self.locks = defaultdict(asyncio.Lock)

    async def __call__(self, handler, event, data):

        user = getattr(event, "from_user", None)

        if user is None:
            return await handler(event, data)

        async with self.locks[user.id]:
            return await handler(event, data)


# Подключаем middleware
dp.message.outer_middleware(UserLockMiddleware())


# Пользователи, завершившие диалог
ended_users = set()


# ОТПРАВКА ДЛИННЫХ СООБЩЕНИЙ

async def send_long_message(message: Message, text: str):

    MAX_LENGTH = 4000

    for i in range(0, len(text), MAX_LENGTH):
        part = text[i:i + MAX_LENGTH]
        await message.answer(part)


# РЕГИСТРАЦИЯ КОМАНД

async def set_bot_commands():

    commands = [
        BotCommand(command="start", description="Запустить бота"),
        BotCommand(command="help", description="Показать инструкцию"),
        BotCommand(command="remember", description="Сохранить факт"),
        BotCommand(command="memory", description="Посмотреть память"),
        BotCommand(command="search", description="Найти информацию в памяти"),
        BotCommand(command="forget", description="Удалить факт"),
        BotCommand(command="restart", description="Начать новый диалог"),
        BotCommand(command="end", description="Завершить диалог")
    ]

    await bot.set_my_commands(commands)


# КОМАНДА /start

@dp.message(CommandStart(), F.chat.type == ChatType.PRIVATE)
async def start_command(message: Message):

    user_id = message.from_user.id

    # Разрешаем пользователю снова общаться
    ended_users.discard(user_id)

    greeting = (
        "Привет! 👋\n\n"
        "Я твой персональный ИИ-ассистент!\n\n"
        "Я умею отвечать на вопросы, "
        "помнить важную информацию о тебе "
        "и использовать её в дальнейшей работе.\n\n"
        "Рад знакомству! 😊"
    )

    instructions = (
        "📚 ИНСТРУКЦИЯ ПО ИСПОЛЬЗОВАНИЮ БОТА\n\n"

        "🤖 ОСНОВНЫЕ ВОЗМОЖНОСТИ\n"
        "Отправляй мне обычные сообщения, и я отвечу "
        "с помощью искусственного интеллекта.\n\n"

        "📌 ДОСТУПНЫЕ КОМАНДЫ\n\n"

        "/start — запустить бота и получить инструкцию.\n\n"
        "/help — посмотреть список команд.\n\n"

        "/remember — сохранить информацию в памяти.\n"
        "Пример: /remember Я изучаю Python\n\n"

        "/memory — посмотреть сохранённую информацию.\n\n"

        "/search — найти информацию в сохранённой памяти.\n"
        "Пример: /search Как называется мой проект?\n\n"

        "/forget — удалить факт по его номеру.\n"
        "Пример: /forget 1\n\n"

        "/restart — начать новый диалог без старой истории.\n\n"

        "/end — завершить диалог.\n\n"

        "💡 КАК РАБОТАТЬ СО МНОЙ?\n\n"
        "1. Задавай вопросы обычными сообщениями.\n"
        "2. Сохраняй важные факты через /remember.\n"
        "3. Просматривай факты через /memory.\n"
        "4. Ищи информацию через /search.\n"
        "5. Удаляй ненужные факты через /forget.\n"
        "6. Используй /restart для начала новой темы.\n"
        "7. Используй /end для завершения общения.\n\n"

        "🚀 Можешь начинать!"
    )

    await save_message(user_id, "user", message.text)

    await message.answer(greeting)
    await message.answer(instructions)

    await save_message(user_id, "assistant", greeting)
    await save_message(user_id, "assistant", instructions)


# КОМАНДА /help

@dp.message(Command("help"), F.chat.type == ChatType.PRIVATE)
async def help_command(message: Message):

    answer = (
        "📌 ДОСТУПНЫЕ КОМАНДЫ\n\n"
        "/start — запуск бота\n"
        "/help — инструкция\n"
        "/remember — сохранить информацию\n"
        "/memory — посмотреть память\n"
        "/search — найти информацию в памяти\n"
        "/forget — удалить факт\n"
        "/restart — начать новый диалог\n"
        "/end — завершить диалог\n\n"

        "Просто отправь обычное сообщение, "
        "чтобы пообщаться с ИИ."
    )

    await message.answer(answer)


# КОМАНДА /remember

@dp.message(Command("remember"), F.chat.type == ChatType.PRIVATE)
async def remember_command(message: Message):

    user_id = message.from_user.id
    parts = message.text.split(maxsplit=1)

    if len(parts) < 2 or not parts[1].strip():
        await message.answer(
            "Укажи информацию, которую нужно запомнить.\n\n"
            "Пример:\n"
            "/remember Я изучаю Python"
        )
        return

    fact = parts[1].strip()

    await remember(user_id, fact)

    answer = "✅ Хорошо! Я сохранил эту информацию в памяти."

    await message.answer(answer)

    await save_message(user_id, "user", message.text)
    await save_message(user_id, "assistant", answer)


# КОМАНДА /memory

@dp.message(Command("memory"), F.chat.type == ChatType.PRIVATE)
async def memory_command(message: Message):

    user_id = message.from_user.id

    facts = await show_memory(user_id)

    if not facts:
        await message.answer(
            "Твоя память пока пуста.\n\n"
            "Используй /remember, чтобы сохранить информацию."
        )
        return

    answer = "🧠 Вот что я помню о тебе:\n\n"

    for fact_id, fact in facts:
        answer += f"{fact_id}. {fact}\n"

    await send_long_message(message, answer)


# КОМАНДА /search

@dp.message(Command("search"), F.chat.type == ChatType.PRIVATE)
async def search_command(message: Message):

    user_id = message.from_user.id
    parts = message.text.split(maxsplit=1)

    if len(parts) < 2 or not parts[1].strip():
        await message.answer(
            "Укажи, что нужно найти в памяти.\n\n"
            "Пример:\n"
            "/search Как называется мой проект?"
        )
        return

    query = parts[1].strip()

    # Ищем подходящие факты в базе данных
    results = await search_facts(user_id, query)

    if not results:
        await message.answer(
            "🔎 По твоему запросу ничего не найдено."
        )
        return

    answer = "🔎 Результаты поиска:\n\n"

    for number, fact in enumerate(results, start=1):
        answer += f"{number}. {fact}\n"

    await send_long_message(message, answer)


# КОМАНДА /forget

@dp.message(Command("forget"), F.chat.type == ChatType.PRIVATE)
async def forget_command(message: Message):

    user_id = message.from_user.id
    parts = message.text.split(maxsplit=1)

    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer(
            "Укажи номер факта, который нужно удалить.\n\n"
            "Пример:\n"
            "/forget 1"
        )
        return

    fact_id = int(parts[1])

    deleted = await forget(user_id, fact_id)

    if deleted:
        answer = "✅ Факт успешно удалён!"
    else:
        answer = "❌ Факт с таким номером не найден."

    await message.answer(answer)


# КОМАНДА /restart

@dp.message(Command("restart"), F.chat.type == ChatType.PRIVATE)
async def restart_command(message: Message):
    user_id = message.from_user.id

    # Очищаем историю предыдущего диалога
    await clear_history(user_id)

    # Снимаем блокировку после команды /end
    ended_users.discard(user_id)

    # Сохраняем команду /restart в новой истории
    await save_message(user_id, "user", message.text)

    answer = (
        "🔄 Мы начали новый диалог!\n\n"
        "История предыдущей переписки очищена.\n"
        "Но сохранённые факты о тебе остались.\n\n"
        "Можешь задавать новый вопрос!"
    )

    # Отправляем ответ пользователю
    await message.answer(answer)

    # Сохраняем ответ бота в новой истории
    await save_message(user_id, "assistant", answer)



# КОМАНДА /end
@dp.message(Command("end"), F.chat.type == ChatType.PRIVATE)
async def end_command(message: Message):

    user_id = message.from_user.id

    # Завершаем общение
    ended_users.add(user_id)

    await message.answer(
        "👋 Диалог завершён!\n\n"
        "Спасибо за общение.\n"
        "Чтобы продолжить, введи /start.\n"
        "Чтобы начать с чистой истории, введи /restart."
    )


# ОБРАБОТКА ОБЫЧНЫХ СООБЩЕНИЙ ЧЕРЕЗ ИИ

@dp.message(F.chat.type == ChatType.PRIVATE)
async def handle_message(message: Message):

    user_id = message.from_user.id
    user_text = message.text

    # Если диалог завершён, не отвечаем на обычный текст
    if user_id in ended_users:
        return

    if not user_text:
        await message.answer(
            "Пока я умею обрабатывать только текстовые сообщения."
        )
        return

    # Сохраняем сообщение пользователя
    await save_message(user_id, "user", user_text)

    # Получаем ответ от ИИ
    try:
        answer = await ask_ai(user_id)

        if not answer:
            answer = "ИИ не вернул ответ. Попробуй ещё раз."

    except Exception:
        logging.exception("Ошибка при обращении к ИИ")

        answer = (
            "Не удалось получить ответ от ИИ. "
            "Попробуй немного позже."
        )

    # Отправляем ответ
    await send_long_message(message, answer)

    # Сохраняем ответ ИИ
    await save_message(user_id, "assistant", answer)


# ЗАПУСК БОТА

async def main():

    logging.basicConfig(level=logging.INFO)

    await create_tables()

    # Регистрируем команды Telegram
    await set_bot_commands()

    print("Бот успешно запущен!")
    print("База данных подключена!")
    print("Долговременная память подключена!")
    print("Поиск по памяти подключён!")
    print("Искусственный интеллект подключён!")
    print("Команды Telegram зарегистрированы!")

    await dp.start_polling(bot)


# ТОЧКА ВХОДА

if __name__ == "__main__":

    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        print("Бот остановлен.")

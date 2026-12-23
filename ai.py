
import os

from dotenv import load_dotenv
from openai import AsyncOpenAI

from database import get_history, search_facts


# Загружаем настройки
load_dotenv()

API_KEY = os.getenv("OPENROUTER_API_KEY")

if not API_KEY:
    raise ValueError(
        "Не найден OPENROUTER_API_KEY в файле .env"
    )


# Создаём подключение к OpenRouter
client = AsyncOpenAI(
    api_key=API_KEY,
    base_url="https://openrouter.ai/api/v1"
)

MODEL = "openrouter/auto"


# Функция общения с ИИ
async def ask_ai(user_id):

    # Получаем историю переписки
    history = await get_history(user_id)

    # Находим последний вопрос пользователя
    last_question = ""

    for role, content in reversed(history):
        if role == "user":
            last_question = content
            break

    # Ищем подходящие факты в долговременной памяти
    relevant_facts = await search_facts(
        user_id,
        last_question
    )

    # Формируем контекст из найденных фактов
    if relevant_facts:
        facts_context = "\n".join(
            f"- {fact}" for fact in relevant_facts
        )
    else:
        facts_context = "Подходящих сохранённых фактов нет."

    # Создаём системную инструкцию
    messages = [
        {
            "role": "system",
            "content": (
                "Ты дружелюбный персональный ИИ-ассистент. "
                "Учитывай предыдущие сообщения пользователя. "
                "Отвечай понятно, последовательно и по существу.\n\n"

                "Сохранённые факты пользователя:\n"
                f"{facts_context}\n\n"

                "Используй сохранённые факты, если они помогают "
                "ответить на вопрос. Не выдумывай сведения о пользователе. "
                "Если нужной информации нет в памяти, честно сообщи об этом."
            )
        }
    ]

    # Добавляем историю переписки
    for role, content in history:

        if role in ("user", "assistant"):
            messages.append({
                "role": role,
                "content": content
            })

    # Отправляем данные в ИИ
    response = await client.chat.completions.create(
        model=MODEL,
        messages=messages
    )

    # Возвращаем ответ ИИ
    return response.choices[0].message.content

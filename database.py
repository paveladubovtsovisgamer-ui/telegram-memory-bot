import re
import aiosqlite


# Название файла базы данных
DB_NAME = "database.db"


# Создание таблиц
async def create_tables():
    async with aiosqlite.connect(DB_NAME) as db:

        # Таблица истории сообщений
        await db.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Таблица сохранённых фактов
        await db.execute("""
            CREATE TABLE IF NOT EXISTS facts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                fact TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await db.commit()


# Сохранение сообщения
async def save_message(user_id, role, content):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            """
            INSERT INTO messages (user_id, role, content)
            VALUES (?, ?, ?)
            """,
            (user_id, role, content)
        )

        await db.commit()


# Получение истории сообщений
async def get_history(user_id, limit=20):
    async with aiosqlite.connect(DB_NAME) as db:

        cursor = await db.execute(
            """
            SELECT role, content
            FROM messages
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, limit)
        )

        rows = await cursor.fetchall()

        # Возвращаем сообщения в правильном порядке
        return rows[::-1]


# Сохранение факта
async def save_fact(user_id, fact):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            """
            INSERT INTO facts (user_id, fact)
            VALUES (?, ?)
            """,
            (user_id, fact)
        )

        await db.commit()


# Получение сохранённых фактов
async def get_facts(user_id):
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            """
            SELECT id, fact
            FROM facts
            WHERE user_id = ?
            ORDER BY id
            """,
            (user_id,)
        )

        return await cursor.fetchall()


# Удаление факта

async def delete_fact(user_id, fact_id):
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute("""
            DELETE FROM facts
            WHERE user_id = ? AND id = ?""",
            (user_id, fact_id)
        )

        await db.commit()

        # Проверяем, была ли удалена запись
        return cursor.rowcount > 0




# Удаление истории переписки пользователя
async def clear_history(user_id):

    async with aiosqlite.connect(DB_NAME) as db:

        await db.execute(
            """
            DELETE FROM messages
            WHERE user_id = ?
            """,
            (user_id,)
        )

        await db.commit()


async def search_facts(user_id, query, limit=5):
    facts = await get_facts(user_id)

    # Извлекаем слова из вопроса
    query_words = re.findall(r"[а-яёa-z0-9]+", query.lower())

    # Убираем короткие и малозначимые слова
    stop_words = {
        "как", "что", "где", "когда", "мне", "мой",
        "моя", "мое", "это", "для", "над", "или",
        "есть", "был", "была", "были"
    }

    query_words = {
        word for word in query_words
        if len(word) >= 3 and word not in stop_words
    }

    results = []

    for fact_id, fact in facts:
        fact_words = re.findall(r"[а-яёa-z0-9]+", fact.lower())

        score = 0

        for query_word in query_words:
            for fact_word in fact_words:
                # Учитываем некоторые окончания русских слов
                if (
                    query_word == fact_word
                    or query_word.startswith(fact_word)
                    or fact_word.startswith(query_word)
                ):
                    score += 1
                    break

        if score > 0:
            results.append((score, fact))

    # Сначала наиболее подходящие факты
    results.sort(key=lambda item: item[0], reverse=True)

    return [fact for score, fact in results[:limit]]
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

    # Приводим запрос к нижнему регистру
    query = query.lower().strip()

    # Извлекаем слова из запроса
    query_words = re.findall(r"[а-яёa-z0-9]+", query)

    # Слова, которые обычно не помогают при поиске
    stop_words = {
        "как", "что", "где", "когда", "мне", "мой",
        "моя", "мое", "это", "для", "над", "или",
        "есть", "был", "была", "были", "кто",
        "меня", "зовут"
    }

    query_words = {
        word for word in query_words
        if len(word) >= 3 and word not in stop_words
    }

    # Определяем, спрашивает ли пользователь о себе
    identity_questions = (
        "кто я",
        "как меня зовут",
        "мое имя",
        "моё имя",
        "назови мое имя",
        "назови моё имя"
    )

    asks_about_identity = any(
        phrase in query
        for phrase in identity_questions
    )

    results = []

    for fact_id, fact in facts:
        fact_lower = fact.lower()

        fact_words = re.findall(
            r"[а-яёa-z0-9]+",
            fact_lower
        )

        score = 0

        # Обычный поиск по словам
        for query_word in query_words:
            for fact_word in fact_words:

                if (
                    query_word == fact_word
                    or query_word.startswith(fact_word)
                    or fact_word.startswith(query_word)
                ):
                    score += 1
                    break

        # Дополнительная проверка вопросов об имени пользователя
        if asks_about_identity:
            identity_markers = (
                "я ",
                "меня зовут",
                "мое имя",
                "моё имя"
            )

            if any(
                marker in fact_lower
                for marker in identity_markers
            ):
                score += 3

        if score > 0:
            results.append((score, fact_id, fact))

    # Сначала наиболее подходящие факты
    results.sort(key=lambda item: item[0], reverse=True)

    return [
        fact
        for score, fact_id, fact in results[:limit]
    ]

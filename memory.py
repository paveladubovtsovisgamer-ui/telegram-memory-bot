from database import save_fact, get_facts, delete_fact


# Запоминание информации
async def remember(user_id, fact):
    await save_fact(user_id, fact)


# Получение всей памяти пользователя
async def show_memory(user_id):
    facts = await get_facts(user_id)
    return facts


# Удаление информации из памяти

# Удаление информации из памяти
async def forget(user_id, fact_id):
    return await delete_fact(user_id, fact_id)

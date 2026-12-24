import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing


# Путь к проекту
BASE_DIR = Path(__file__).resolve().parent

# Папка с резервными копиями
BACKUP_DIR = BASE_DIR / "backups"


def check_backup():

    print("=" * 50)
    print("ПРОВЕРКА РЕЗЕРВНОЙ КОПИИ")
    print("=" * 50)

    # Проверяем существование папки
    if not BACKUP_DIR.exists():
        print("ОШИБКА: Папка backups не найдена!")
        return

    # Ищем резервные копии
    files = sorted(
        BACKUP_DIR.glob("database_*.db"),
        key=lambda file: file.stat().st_mtime,
        reverse=True
    )

    if not files:
        print("Резервные копии не найдены!")
        return

    # Выбираем последнюю копию
    backup_path = files[0]

    print(f"\nНайдена копия: {backup_path.name}")

    try:
        # Открываем резервную копию
        with closing(sqlite3.connect(backup_path)) as db:

            # Проверяем целостность базы
            integrity = db.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0]

            print("\nЦелостность базы:", integrity)

            if integrity != "ok":
                print("ОШИБКА: База данных повреждена!")
                return

            # Проверяем наличие таблиц
            tables = {
                row[0]
                for row in db.execute(
                    """
                    SELECT name
                    FROM sqlite_master
                    WHERE type='table'
                    """
                ).fetchall()
            }

            print("Найденные таблицы:", tables)

            required_tables = {"messages", "facts"}

            if not required_tables.issubset(tables):
                print("ОШИБКА: Не все необходимые таблицы найдены!")
                return

            # Получаем данные из таблиц
            original_messages = db.execute(
                """
                SELECT user_id, role, content, created_at
                FROM messages
                ORDER BY id
                """
            ).fetchall()

            original_facts = db.execute(
                """
                SELECT user_id, fact, created_at
                FROM facts
                ORDER BY id
                """
            ).fetchall()

            print("\nКоличество сообщений:", len(original_messages))
            print("Количество фактов:", len(original_facts))

        # Проверяем возможность восстановления
        print("\nПроверяем восстановление...")

        with TemporaryDirectory(dir=BACKUP_DIR) as temp_dir:

            restored_path = Path(temp_dir) / "restored.db"

            # Создаём тестовую восстановленную базу
            with closing(sqlite3.connect(backup_path)) as source:
                with closing(sqlite3.connect(restored_path)) as destination:
                    source.backup(destination)

            # Проверяем восстановленную базу
            with closing(sqlite3.connect(restored_path)) as restored:

                restored_integrity = restored.execute(
                    "PRAGMA integrity_check"
                ).fetchone()[0]

                restored_messages = restored.execute(
                    """
                    SELECT user_id, role, content, created_at
                    FROM messages
                    ORDER BY id
                    """
                ).fetchall()

                restored_facts = restored.execute(
                    """
                    SELECT user_id, fact, created_at
                    FROM facts
                    ORDER BY id
                    """
                ).fetchall()

            # Сравниваем данные
            messages_match = original_messages == restored_messages
            facts_match = original_facts == restored_facts

            print("Целостность восстановленной базы:", restored_integrity)
            print("Сообщения совпадают:", messages_match)
            print("Факты совпадают:", facts_match)

            if (
                restored_integrity == "ok"
                and messages_match
                and facts_match
            ):
                print("\nУСПЕХ!")
                print("Резервная копия исправна.")
                print("Все данные успешно восстановлены.")
            else:
                print("\nОШИБКА!")
                print("Проверка восстановления не пройдена.")

    except sqlite3.Error as error:
        print("\nОшибка SQLite:", error)


if __name__ == "__main__":
    check_backup()

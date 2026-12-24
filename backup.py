import sqlite3
from datetime import datetime
from pathlib import Path
from contextlib import closing


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "database.db"
BACKUP_DIR = BASE_DIR / "backups"

# Сколько последних резервных копий хранить
MAX_BACKUPS = 14

BACKUP_DIR.mkdir(exist_ok=True)


def create_backup():
    if not DB_PATH.exists():
        raise FileNotFoundError("Основная база данных не найдена!")

    backup_name = datetime.now().strftime(
        "database_%Y-%m-%d_%H-%M-%S.db"
    )

    backup_path = BACKUP_DIR / backup_name
    temp_path = backup_path.with_suffix(".tmp")

    try:
        # Создаём резервную копию
        with closing(sqlite3.connect(DB_PATH)) as source:
            with closing(sqlite3.connect(temp_path)) as destination:
                source.backup(destination)

                # Проверяем целостность копии
                result = destination.execute(
                    "PRAGMA integrity_check"
                ).fetchone()

                if result[0] != "ok":
                    raise RuntimeError(
                        "Резервная копия повреждена!"
                    )

        # Переименовываем временный файл в готовую копию
        temp_path.replace(backup_path)

    except Exception:
        if temp_path.exists():
            temp_path.unlink()
        raise

    print("Резервная копия успешно создана!")
    print(f"Файл: {backup_path}")

    # Удаляем старые копии
    backups = sorted(
        BACKUP_DIR.glob("database_*.db"),
        key=lambda file: file.stat().st_mtime,
        reverse=True
    )

    for old_backup in backups[MAX_BACKUPS:]:
        old_backup.unlink()
        print(f"Удалена старая копия: {old_backup.name}")


if __name__ == "__main__":
    create_backup()

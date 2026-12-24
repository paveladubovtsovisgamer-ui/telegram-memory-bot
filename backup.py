import sqlite3
from datetime import datetime
from pathlib import Path

# Папка, в которой находится этот файл
BASE_DIR = Path(__file__).resolve().parent

# Основная база данных
DB_PATH = BASE_DIR / "database.db"

# Папка для резервных копий
BACKUP_DIR = BASE_DIR / "backups"

BACKUP_DIR.mkdir(exist_ok=True)

if not DB_PATH.exists():
    raise FileNotFoundError("База данных не найдена!")

# Формируем имя копии с датой и временем
backup_name = datetime.now().strftime(
    "database_%Y-%m-%d_%H-%M-%S.db"
)

backup_path = BACKUP_DIR / backup_name

# Создаём согласованную копию SQLite
with sqlite3.connect(DB_PATH) as source:
    with sqlite3.connect(backup_path) as destination:
        source.backup(destination)

print("Резервная копия успешно создана!")
print(f"Файл: {backup_path}")

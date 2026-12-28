
from pathlib import Path

ROOT = Path(".")

folders = [
    "app",
    "core",
    "modules",
    "database",
    "webapp",
    "storage",
    "logs",
]

files = [
    "app/__init__.py",
    "app/main.py",
    "app/config.py",
    "app/bot.py",

    "core/__init__.py",
    "core/router.py",
    "core/database.py",
    "core/security.py",
    "core/logger.py",

    "modules/__init__.py",
    "modules/graph.py",
    "modules/download.py",
    "modules/memory.py",
    "modules/flow.py",
    "modules/vault.py",
    "modules/radar.py",
    "modules/lab.py",
    "modules/agents.py",

    "database/__init__.py",
    "database/models.py",

    "webapp/index.html",
    "webapp/style.css",
    "webapp/app.js",

    "requirements.txt",
    "Dockerfile",
    ".gitignore",
    ".env.example",
]

for folder in folders:
    (ROOT / folder).mkdir(parents=True, exist_ok=True)

for filename in files:
    path = ROOT / filename
    path.parent.mkdir(parents=True, exist_ok=True)

    if not path.exists():
        path.write_text("", encoding="utf-8")

print("SHION CORE structure created successfully!")
print(f"Folders: {len(folders)}")
print(f"Files: {len(files)}")


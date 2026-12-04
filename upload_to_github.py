# -*- coding: utf-8 -*-
"""Загружает проект в GitHub без токена, ключа, реквизитов и базы. Запуск: python upload_to_github.py"""
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

REPO = sys.argv[1] if len(sys.argv) > 1 else "https://github.com/oaova1331-ui/nbvb.git"
BRANCH = "main"
SRC = pathlib.Path(__file__).resolve().parent
TOKEN = re.compile(r"\d{8,}:AA[A-Za-z0-9_-]{33}")


def example_config(text):
    """config.py без секретов -> config.example.py"""
    rules = [
        (r'^BOT_TOKEN = "[^"]*"', 'BOT_TOKEN = "PASTE_BOT_TOKEN"'),
        (r'^ADMIN_IDS = \[[^\]]*\]', 'ADMIN_IDS = [0]'),
        (r'^SUBSCRIPTION_KEYS = \[.*?^\]', 'SUBSCRIPTION_KEYS = [\n    "PASTE_KEY_URL",\n]'),
        (r'^MANUAL_REQUISITES = \(.*?^\)', 'MANUAL_REQUISITES = "Впишите реквизиты"'),
        (r'^CRYPTOBOT_TOKEN = "[^"]*"', 'CRYPTOBOT_TOKEN = ""'),
    ]
    for pattern, new in rules:
        text, n = re.subn(pattern, lambda m: new, text, flags=re.M | re.S)
        if not n:
            sys.exit(f"Не нашёл в config.py строку для очистки: {pattern}. Загрузка отменена.")
    return text


def main():
    if not shutil.which("git"):
        sys.exit("Установите Git: https://git-scm.com/downloads")
    with tempfile.TemporaryDirectory() as tmp:
        out = pathlib.Path(tmp) / "repo"
        shutil.copytree(SRC, out, ignore=shutil.ignore_patterns(
            ".git", ".venv", "config.py", "*.db", "*.db-*", "__pycache__", ".env", "*.zip", "*.log"))
        cfg = (SRC / "config.py").read_text(encoding="utf-8")
        (out / "config.example.py").write_text(example_config(cfg), encoding="utf-8")
        for p in out.rglob("*"):
            if p.is_file() and TOKEN.search(p.read_text(encoding="utf-8", errors="ignore")):
                sys.exit(f"В файле {p.name} найден токен. Загрузка отменена.")

        print(f"\nРепозиторий {REPO}, ветка {BRANCH}, будет ПЕРЕЗАПИСАН.")
        print("Старые файлы и история этой ветки будут заменены одним новым коммитом.")
        if input("Напишите ДА для продолжения: ").strip().upper() not in ("ДА", "YES"):
            sys.exit("Отменено.")

        def git(*args):
            subprocess.run(["git", *args], cwd=out, check=True)

        git("init", "-q")
        git("checkout", "-q", "-b", BRANCH)
        git("config", "user.name", "Astra VPN")
        git("config", "user.email", "astra@users.noreply.github.com")
        git("add", "-A")
        git("commit", "-q", "-m", "Astra VPN bot")
        try:
            git("push", "--force", REPO, BRANCH)
        except subprocess.CalledProcessError:
            sys.exit("Не удалось загрузить. Проверьте вход в GitHub и права на репозиторий.")
    print("Готово! На сервере скопируйте config.example.py в config.py и заполните его.")


if __name__ == "__main__":
    main()

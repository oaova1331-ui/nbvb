#!/usr/bin/env bash
# Установка и круглосуточный запуск Astra VPN на Ubuntu/Debian: sudo bash install.sh
set -euo pipefail

[ "$(id -u)" -eq 0 ] || { echo "Запустите так: sudo bash install.sh"; exit 1; }
command -v apt-get >/dev/null && command -v systemctl >/dev/null || { echo "Нужен сервер Ubuntu или Debian"; exit 1; }

DIR="$(cd "$(dirname "$0")" && pwd)"
RUN_USER="${SUDO_USER:-root}"
NAME=astra-vpn

[ -f "$DIR/config.py" ] || { echo "Нет config.py (скопируйте config.example.py и заполните)"; exit 1; }
if grep -q 'PASTE_BOT_TOKEN' "$DIR/config.py"; then echo "Впишите BOT_TOKEN в config.py"; exit 1; fi

echo "1/4 Устанавливаю Python..."
apt-get update -qq
apt-get install -y -qq python3 python3-venv python3-pip >/dev/null

echo "2/4 Устанавливаю библиотеки..."
python3 -m venv "$DIR/.venv"
"$DIR/.venv/bin/pip" install -q -r "$DIR/requirements.txt"
chown -R "$RUN_USER" "$DIR"
chmod 600 "$DIR/config.py"

echo "3/4 Настраиваю автозапуск..."
# старый бот не должен работать одновременно с новым
systemctl disable --now borsh-vpn 2>/dev/null || true
cat > "/etc/systemd/system/$NAME.service" <<UNIT
[Unit]
Description=Astra VPN Telegram bot
After=network-online.target
Wants=network-online.target

[Service]
User=$RUN_USER
WorkingDirectory=$DIR
ExecStart="$DIR/.venv/bin/python" "$DIR/main.py"
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable -q "$NAME"

echo "4/4 Запускаю бота..."
systemctl restart "$NAME"
sleep 8
if systemctl is-active -q "$NAME" && [ "$(systemctl show -p NRestarts --value "$NAME")" = "0" ]; then
    echo "Готово! Бот работает. Напишите ему /start"
    echo "Логи:       journalctl -u $NAME -f"
    echo "Перезапуск: sudo systemctl restart $NAME"
    echo "Остановка:  sudo systemctl stop $NAME"
else
    echo "Бот не запустился. Причина:"
    journalctl -u "$NAME" -n 30 --no-pager
    exit 1
fi

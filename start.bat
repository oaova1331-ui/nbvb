@echo off
cd /d "%~dp0"
pip install -r requirements.txt
:loop
python main.py
timeout /t 5
goto loop

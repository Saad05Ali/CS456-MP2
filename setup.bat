@echo off
REM Windows setup
cd /d "%~dp0"
py -3 -m venv .venv || python -m venv .venv
call .venv\Scripts\activate.bat
pip install -r requirements.txt
python app.py

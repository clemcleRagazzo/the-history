
@echo off
cd /d "%~dp0"

if not exist ".venv" (
    py -m venv .venv
)

call .venv\Scripts\activate.bat

python.exe -m pip install --upgrade pip

python -m pip install --quiet markdown-it-py

python convertir_pdf.py

pause

@echo off
cd /d "%~dp0"
if not exist .venv (
  echo Preparando PokeSearch por primera vez...
  python -m venv .venv || goto :error
)
.venv\Scripts\python -m pip install -q --disable-pip-version-check -r requirements.txt || goto :error
.venv\Scripts\python manage.py preparar || goto :error
start "" http://localhost:8000
.venv\Scripts\python manage.py runserver 8000
goto :eof
:error
echo.
echo No se pudo iniciar. Revisa que Python 3.12 o superior este instalado y que haya internet.
pause

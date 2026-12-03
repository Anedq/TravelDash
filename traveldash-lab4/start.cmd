@echo off
setlocal
cd /d "%~dp0"
if not exist .env copy /y .env.example .env >nul
if not exist .venv\Scripts\python.exe (
  where py >nul 2>&1
  if not errorlevel 1 (
    py -3 -m venv .venv
  ) else (
    python -m venv .venv
  )
  if errorlevel 1 goto failed
)
set "TD_PY=.venv\Scripts\python.exe"
"%TD_PY%" -c "import django, psycopg, argon2, dotenv, PIL, dj_database_url, whitenoise" >nul 2>&1
if errorlevel 1 (
  "%TD_PY%" -m pip install -r requirements.txt
  if errorlevel 1 goto failed
)
"%TD_PY%" manage.py check_db >nul 2>&1
if errorlevel 1 (
  docker info --format "{{.ServerVersion}}" >nul 2>&1
  if errorlevel 1 (
    echo Start Docker Desktop or configure a local PostgreSQL server in .env.
    goto failed
  )
  docker compose up -d --wait db
  if errorlevel 1 goto failed
)
"%TD_PY%" manage.py check_db
if errorlevel 1 goto failed
"%TD_PY%" manage.py migrate --noinput
if errorlevel 1 goto failed
"%TD_PY%" manage.py seed_demo
if errorlevel 1 goto failed
echo.
echo Open http://127.0.0.1:8000/ in your browser. Press Ctrl+C here to stop Django.
"%TD_PY%" manage.py runserver 127.0.0.1:8000
if errorlevel 1 goto failed
exit /b 0

:failed
echo.
echo Could not start TravelDash. See the message above and README.md.
pause
exit /b 1

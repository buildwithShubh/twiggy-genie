@echo off
REM One-time setup for Windows: double-click or run  setup.bat
cd /d "%~dp0"
where python >nul 2>nul || (echo Python 3.11+ not found. Install it from python.org and tick "Add to PATH" & exit /b 1)
where node >nul 2>nul || (echo Node.js 20+ not found. Install it from nodejs.org & exit /b 1)

echo.
echo ==^> Python virtual environment
if not exist .venv python -m venv .venv || exit /b 1
.venv\Scripts\python -m pip install --quiet --upgrade pip
.venv\Scripts\python -m pip install --quiet -r backend\requirements-dev.txt || exit /b 1

echo.
echo ==^> Settings file
if not exist .env (copy .env.example .env >nul & echo created .env) else echo .env already exists, keeping it
.venv\Scripts\python -c "import secrets,pathlib;p=pathlib.Path('.env');t=p.read_text();(('ADMIN_PASSWORD=\n' in t) and (p.write_text(t.replace('ADMIN_PASSWORD=\n','ADMIN_PASSWORD='+secrets.token_urlsafe(18)+'\n',1)) or print('A random admin password was written to .env (ADMIN_PASSWORD). Admin login: /admin/login')))"

echo.
echo ==^> Frontend packages
pushd frontend
call npm install --no-audit --no-fund || exit /b 1
popd

echo.
echo ==^> Database
docker info >nul 2>nul
if %errorlevel%==0 (
  docker compose up -d db
  echo waiting for PostgreSQL...
  timeout /t 12 /nobreak >nul
) else (
  echo Docker not running: using the PostgreSQL named in DATABASE_URL in .env. It must already exist.
)
.venv\Scripts\python -m alembic -c backend\alembic.ini upgrade head || exit /b 1
.venv\Scripts\python -m backend.app.services.dataset_import || exit /b 1

echo.
echo ==^> Done. In VS Code: Terminal ^> Run Task ^> "Start everything"

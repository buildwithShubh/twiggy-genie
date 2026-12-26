#!/usr/bin/env bash
# One-time setup for macOS / Linux / Git Bash:  bash setup.sh
set -e
cd "$(dirname "$0")"
say() { printf "\n\033[1m==> %s\033[0m\n" "$1"; }

PY=$(command -v python3 || command -v python || true)
[ -z "$PY" ] && { echo "Python 3.11+ not found. Install it from python.org"; exit 1; }
$PY -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' || { echo "Need Python 3.11 or newer."; exit 1; }
command -v node >/dev/null || { echo "Node.js 20+ not found. Install it from nodejs.org"; exit 1; }

say "Python virtual environment (.venv)"
[ -d .venv ] || $PY -m venv .venv
if [ -f .venv/Scripts/python.exe ]; then VPY=.venv/Scripts/python.exe; else VPY=.venv/bin/python; fi
$VPY -m pip install --quiet --upgrade pip
$VPY -m pip install --quiet -r backend/requirements-dev.txt

say "Settings file (.env)"
[ -f .env ] && echo ".env already exists, keeping it" || { cp .env.example .env; echo "created .env"; }

if grep -q '^ADMIN_PASSWORD=$' .env; then  # generate a random admin password; it is never printed
  PW=$($PY -c 'import secrets; print(secrets.token_urlsafe(18))')
  $PY - "$PW" <<'PYEOF'
import sys, pathlib
p = pathlib.Path(".env"); p.write_text(p.read_text().replace("ADMIN_PASSWORD=\n", "ADMIN_PASSWORD=" + sys.argv[1] + "\n", 1))
PYEOF
  echo "A random admin password was written to .env (ADMIN_PASSWORD). Admin login: ADMIN_EMAIL from .env at /admin/login"
fi

say "Frontend packages"
(cd frontend && npm install --no-audit --no-fund)

say "Database"
if command -v docker >/dev/null && docker info >/dev/null 2>&1; then
  docker compose up -d db
  echo "waiting for PostgreSQL..."
  for _ in $(seq 1 40); do docker compose exec -T db pg_isready -U twiggy >/dev/null 2>&1 && break; sleep 2; done
else
  echo "Docker not running: using the PostgreSQL named in DATABASE_URL (.env). It must already exist."
fi
$VPY -m alembic -c backend/alembic.ini upgrade head
$VPY -m backend.app.services.dataset_import

say "Done"
echo "Start backend :  $VPY -m uvicorn backend.app.main:app --port 8000 --reload"
echo "Start frontend:  cd frontend && npm run dev     then open http://localhost:5173"
echo "In VS Code: Terminal > Run Task > 'Start everything'"

#!/usr/bin/env bash
set -euo pipefail

if [[ "${DATABASE_URL:-}" == postgresql+asyncpg://* || "${DATABASE_URL:-}" == postgres://* ]]; then
  echo "⏳ Waiting for Postgres via pg_isready…"
  PGHOST="${PGHOST:-${DB_HOST:-db}}"
  PGPORT="${PGPORT:-${DB_PORT:-5432}}"
  PGUSER="${PGUSER:-${DB_USER:-postgres}}"
  PGDATABASE="${PGDATABASE:-${DB_NAME:-postgres}}"

  until pg_isready -h "$PGHOST" -p "$PGPORT" -U "$PGUSER" -d "$PGDATABASE" >/dev/null 2>&1; do
    sleep 1
  done
  echo "✅ Postgres is up"
fi

echo "🛠  Running alembic upgrade head…"
alembic upgrade head

echo "🚀 Starting app: $*"
exec "$@"

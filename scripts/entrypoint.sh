#!/bin/sh
set -e

echo "Waiting for PostgreSQL..."
until python -c "
import asyncio, os, sys
import asyncpg

async def check():
    url = os.environ.get('DATABASE_URL', '')
    # asyncpg wants postgresql:// without +asyncpg
    url = url.replace('postgresql+asyncpg://', 'postgresql://', 1)
    try:
        conn = await asyncpg.connect(url)
        await conn.close()
        return 0
    except Exception as e:
        print(e, file=sys.stderr)
        return 1

sys.exit(asyncio.run(check()))
" 2>/dev/null; do
  echo "PostgreSQL is unavailable - sleeping"
  sleep 2
done

echo "PostgreSQL is up â€” running migrations"
alembic upgrade head

echo "Starting API server"
exec "$@"

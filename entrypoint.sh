#!/bin/sh
set -e

echo "Running database migrations..."
alembic upgrade head

echo "Starting API server..."
exec fastapi run src/budget/entrypoints/app.py --host 0.0.0.0 --port 8000

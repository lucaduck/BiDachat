#!/bin/sh
set -eu

# Deployment streams this script into an already running database container.
exec psql -X --set ON_ERROR_STOP=1 --set embedding_dimensions="${EMBEDDING_DIMENSIONS:?}" \
    --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
    --file /migrations/001_bidachat_schema.sql

#!/bin/sh
set -eu

: "${GF_DATASOURCE_PASSWORD:?GF_DATASOURCE_PASSWORD is required}"
escaped_password=$(printf '%s' "$GF_DATASOURCE_PASSWORD" | sed "s/'/''/g")
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<SQL
CREATE ROLE grafana_reader LOGIN PASSWORD '${escaped_password}';
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO grafana_reader;
SQL

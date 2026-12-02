#!/bin/bash
# Least-privilege roles. Runs automatically on first boot and is safe to re-run:
#   docker compose -f infra/docker-compose.yml exec postgres bash /docker-entrypoint-initdb.d/init.sh
# No role owns application tables except arthalens_owner, and none bypasses RLS.
set -euo pipefail
psql -v ON_ERROR_STOP=1 -U postgres -d postgres \
  -v owner_pw="$ARTHALENS_OWNER_PASSWORD" -v app_pw="$ARTHALENS_APP_PASSWORD" \
  -v ingest_pw="$ARTHALENS_INGEST_PASSWORD" -v airflow_pw="$AIRFLOW_DB_PASSWORD" <<'SQL'
SELECT format('CREATE ROLE %I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS', name)
FROM (VALUES ('arthalens_owner'), ('arthalens_app'), ('arthalens_ingest'), ('airflow')) r(name)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = name)
\gexec
ALTER ROLE arthalens_owner PASSWORD :'owner_pw';
ALTER ROLE arthalens_app PASSWORD :'app_pw';
ALTER ROLE arthalens_ingest PASSWORD :'ingest_pw';
ALTER ROLE airflow PASSWORD :'airflow_pw';
SELECT 'CREATE DATABASE arthalens OWNER arthalens_owner'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'arthalens')
\gexec
SELECT 'CREATE DATABASE airflow OWNER airflow'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'airflow')
\gexec
REVOKE ALL ON DATABASE arthalens, airflow FROM PUBLIC;
GRANT CONNECT ON DATABASE arthalens TO arthalens_app, arthalens_ingest;
SQL

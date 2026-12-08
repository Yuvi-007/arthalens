#!/bin/bash
# Least-privilege roles. Runs automatically on first boot and is safe to re-run:
#   docker compose -f infra/docker-compose.yml exec postgres bash /docker-entrypoint-initdb.d/init.sh
# No role owns application tables except retailedge_owner, and none bypasses RLS.
set -euo pipefail
psql -v ON_ERROR_STOP=1 -U postgres -d postgres \
  -v owner_pw="$RETAILEDGE_OWNER_PASSWORD" -v app_pw="$RETAILEDGE_APP_PASSWORD" \
  -v ingest_pw="$RETAILEDGE_INGEST_PASSWORD" -v airflow_pw="$AIRFLOW_DB_PASSWORD" <<'SQL'
SELECT format('CREATE ROLE %I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS', name)
FROM (VALUES ('retailedge_owner'), ('retailedge_app'), ('retailedge_ingest'), ('airflow')) r(name)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = name)
\gexec
ALTER ROLE retailedge_owner PASSWORD :'owner_pw';
ALTER ROLE retailedge_app PASSWORD :'app_pw';
ALTER ROLE retailedge_ingest PASSWORD :'ingest_pw';
ALTER ROLE airflow PASSWORD :'airflow_pw';
SELECT 'CREATE DATABASE retailedge OWNER retailedge_owner'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'retailedge')
\gexec
SELECT 'CREATE DATABASE airflow OWNER airflow'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'airflow')
\gexec
REVOKE ALL ON DATABASE retailedge, airflow FROM PUBLIC;
GRANT CONNECT ON DATABASE retailedge TO retailedge_app, retailedge_ingest;
SQL

#!/bin/bash
# First-boot only: least-privilege roles. The app role never owns tables or bypasses RLS.
set -euo pipefail
psql -v ON_ERROR_STOP=1 -U postgres \
  -v owner_pw="$ARTHALENS_OWNER_PASSWORD" -v app_pw="$ARTHALENS_APP_PASSWORD" \
  -v airflow_pw="$AIRFLOW_DB_PASSWORD" <<'SQL'
CREATE ROLE arthalens_owner LOGIN PASSWORD :'owner_pw' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
CREATE ROLE arthalens_app LOGIN PASSWORD :'app_pw' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
CREATE ROLE airflow LOGIN PASSWORD :'airflow_pw' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
CREATE DATABASE arthalens OWNER arthalens_owner;
CREATE DATABASE airflow OWNER airflow;
REVOKE ALL ON DATABASE arthalens, airflow FROM PUBLIC;
GRANT CONNECT ON DATABASE arthalens TO arthalens_app;
SQL

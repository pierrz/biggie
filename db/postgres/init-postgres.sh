#!/bin/sh
# Creates the application's role and database. The image runs it once, on an empty data directory.
#
# From PostgreSQL 15 on, PUBLIC can no longer create in schema public, which belongs to the database owner:
# the application role has to own its database, privileges on it are not enough.
#
# Env: POSTGRES_USER and POSTGRES_DB (the image's own), APP_USER, APP_PASSWORD and APP_DB.
set -eu

psql -X -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'EOSQL'
-- Read the values from the environment (psql 15+), so the password never appears on a command line.
\getenv app_user APP_USER
\getenv app_password APP_PASSWORD
\getenv app_db APP_DB
-- If a statement fails, show neither its text in psql's message nor the statement in the server log:
-- the CREATE ROLE below carries the password.
\set VERBOSITY terse
SET log_min_error_statement = panic;

SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', :'app_user', :'app_password')
 WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = :'app_user') \gexec

SELECT format('CREATE DATABASE %I OWNER %I', :'app_db', :'app_user')
 WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = :'app_db') \gexec

-- Also covers APP_DB = POSTGRES_DB, which the image has already created with POSTGRES_USER as owner.
ALTER DATABASE :"app_db" OWNER TO :"app_user";
EOSQL

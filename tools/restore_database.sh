#!/bin/sh
# Restores one nightly copy into an EMPTY database:
#   pool-compose run --rm restore openpool-<time>.dump
# to the pool's own database login (owner.env), or, for a practice restore,
#   pool-compose run --rm -e RESTORE_DSN=postgresql://… restore openpool-<time>.dump
#
# It refuses a database that already holds the pool's tables, so it can never
# overwrite a running pool. It checks the copy's fingerprint against its
# proof first, restores everything in one transaction (all or nothing), then
# prints a short summary to compare with the pool it came from.
set -eu

DIR=/backups
stop() { echo "restore stopped: $*" >&2; exit 2; }

file=${1:-}
[ -n "$file" ] || stop "name the copy to restore, for example openpool-2026-12-05T033000Z.dump"
case "$file" in /*) ;; *) file=$DIR/$file ;; esac
proof=${file%.dump}.json
[ -f "$file" ] || stop "$file doesn't exist"
[ -f "$proof" ] || stop "$proof (the copy's proof) doesn't exist"
DSN=${RESTORE_DSN:-${OPENPOOL_DATABASE_DSN:?OPENPOOL_DATABASE_DSN is not set}}

query() {
    psql "$DSN" --no-psqlrc --quiet --tuples-only --no-align --set ON_ERROR_STOP=1 --command "$1"
}
field() { sed -n "s/.*\"$1\": *\"\{0,1\}\([^\",}]*\).*/\1/p" "$proof"; }

expected=$(field sha256)
actual=$(sha256sum "$file" | cut -d ' ' -f 1)
[ -n "$expected" ] && [ "$expected" = "$actual" ] || stop "the copy's fingerprint doesn't match its proof; it may be damaged"

[ "$(query "SELECT to_regclass('openpool.schema_migrations') IS NULL")" = t ] \
    || stop "that database already holds the pool's tables. Restore only into a new, empty database."

pg_restore --dbname="$DSN" --no-owner --no-privileges --exit-on-error --single-transaction "$file"

installation=$(query "SELECT to_char(min(applied_at) AT TIME ZONE 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS.US\"Z\"') FROM openpool.schema_migrations")
[ "$installation" = "$(field installation)" ] || stop "restored, but the database's identity doesn't match the proof's; check before using it"
echo "restored $(basename "$file") (taken $(field snapshot))"
query "SELECT (SELECT count(*) FROM openpool.schema_migrations) || ' migrations, '
           || (SELECT count(*) FROM openpool.members) || ' members, '
           || (SELECT count(*) FROM openpool.accounts) || ' accounts, '
           || (SELECT count(*) FROM openpool.journals) || ' journals'"

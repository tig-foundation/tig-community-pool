#!/bin/sh
# The pool's nightly database copy: `pool-compose run --rm backup`, which
# `pool-compose nightly` runs before evidence retention.
#
# Runs in the official PostgreSQL image, with the login that creates the
# tables in OPENPOOL_DATABASE_DSN (owner.env) and the backups folder mounted at
# /backups. It works the same for the practice database, a self-hosted one or
# a provider's: it only needs that login.
#
# It reads everything from one consistent snapshot, so the pool keeps reading
# and writing meanwhile. Before starting it checks there is room for the copy
# plus a margin, and refuses rather than risk filling the disk. It gives up
# after a minute rather than make an upgrade's migrations wait for its locks.
# It reads the finished copy back in full before publishing it, then writes
# the proof (latest.json) that evidence retention requires, naming which
# database the copy belongs to. It keeps the newest BACKUP_KEEP copies.
set -eu

DIR=/backups
KEEP=${BACKUP_KEEP:-3}
MARGIN_GB=${BACKUP_MIN_FREE_GB:-5}
DSN=${OPENPOOL_DATABASE_DSN:?OPENPOOL_DATABASE_DSN is not set}

stop() { echo "backup stopped: $*" >&2; exit 2; }

case "$KEEP" in ''|*[!0-9]*|0) stop "BACKUP_KEEP must be a whole number of copies, at least 1" ;; esac
case "$MARGIN_GB" in ''|*[!0-9]*) stop "BACKUP_MIN_FREE_GB must be a whole number" ;; esac

query() {
    psql "$DSN" --no-psqlrc --quiet --tuples-only --no-align --set ON_ERROR_STOP=1 --command "$1"
}

# Which pool database this is: when its first migration was applied. The same
# query as INSTALLATION_SQL in openpool/retention.py.
INSTALLATION_SQL=$(cat <<'SQL'
SELECT to_char(min(applied_at) AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"') FROM openpool.schema_migrations
SQL
)

umask 077
mkdir -p "$DIR"
chmod 0755 "$DIR"    # retention reads latest.json; the copies themselves stay 0600

[ "$(query "SELECT to_regclass('openpool.schema_migrations') IS NOT NULL")" = t ] \
    || stop "the database has no pool tables yet; start the pool once first"
installation=$(query "$INSTALLATION_SQL")
size=$(query "SELECT pg_database_size(current_database())")
free=$(df -Pk "$DIR" | awk 'NR == 2 { print $4 * 1024 }')
need=$(( size + size / 10 + MARGIN_GB * 1073741824 ))
if [ "$free" -lt "$need" ]; then
    stop "not enough free space in the backups folder: $(( free / 1048576 )) MiB free, $(( need / 1048576 )) MiB needed (the database plus 10% plus ${MARGIN_GB} GiB). Nothing was written."
fi

stamp=$(date -u +%Y-%m-%dT%H%M%SZ)
name=openpool-$stamp
partial=$DIR/.partial-$name.dump
trap 'rm -f "$partial" "$DIR/.latest.json"' EXIT

pg_dump --dbname="$DSN" --format=custom --no-owner --no-privileges \
    --lock-wait-timeout=60s --file="$partial"
pg_restore --file=/dev/null "$partial"    # reads every part of the copy back
sha=$(sha256sum "$partial" | cut -d ' ' -f 1)
bytes=$(stat -c %s "$partial")
completed=$(date -u +%Y-%m-%dT%H:%M:%SZ)
mv "$partial" "$DIR/$name.dump"
chmod 0600 "$DIR/$name.dump"

printf '{"kind": "logical-dump", "snapshot": "%s", "completed_at_utc": "%s", "verified": true, "installation": "%s", "file": "%s", "sha256": "%s", "bytes": %s, "database_bytes": %s}\n' \
    "$stamp" "$completed" "$installation" "$name.dump" "$sha" "$bytes" "$size" > "$DIR/.latest.json"
chmod 0644 "$DIR/.latest.json"
cp -p "$DIR/.latest.json" "$DIR/$name.json"
mv "$DIR/.latest.json" "$DIR/latest.json"

# Keep the newest copies; the names sort by time.
ls -1 "$DIR"/openpool-*.dump | sort -r | tail -n +$(( KEEP + 1 )) | while read -r old; do
    rm -f "$old" "${old%.dump}.json"
done

echo "backup written: $name.dump ($(( bytes / 1048576 )) MiB), read back and checked; keeping the newest $KEEP"

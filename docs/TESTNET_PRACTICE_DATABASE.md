# The practice database (testnet only)

> [!CAUTION]
> **Never use this database for a production pool.** It runs on the same
> server as the pool, with no backups, replication or monitoring, and with
> one all-powerful login. That's fine for a practice pool with test money in
> it. A production pool's database is its ledger of members' money, and how
> it is run is up to its operator; see the
> [deployment notes](MAINNET_DEPLOYMENT.md).

This page belongs to [Step 5 of the testnet guide](TESTNET_DOCKER_GUIDE.md#step-5-the-database).
It adds a database to the pool's stack for a practice pool on TIG testnet.

The database is the official **PostgreSQL 18** image, run as one more
container in the stack, called `db`:

- It has one login, `openpool`, which may do everything, with a random
  password that only root can read.
- On its very first start, while its storage is still empty, it creates the
  database `openpool`. The pool creates its tables in it when it starts
  (Step 9).
- Only the stack's own containers can reach it, by the name `db`. Nothing
  outside the server can.
- Its files are kept in a Docker volume, `openpool_db-data`, so they survive
  the container being restarted or replaced. You create the volume in
  Step 8, with the pool's other volumes.
- It refuses to start unless the stack is set to Base Sepolia (chain ID
  `84532`), so it can't end up in a mainnet pool by mistake.
- It has its own limit of 2 cores and 2 GB of memory, separate from the
  pool's programs.

## Part 1: the password and the login line

This makes the database's password at random and writes the line the pool
uses to reach the database, `database-dsn`, with that password in it. Both
files go in `/etc/openpool/`, readable by root only:

<!-- testnet-only -->
```sh
E=/etc/openpool
umask 077
[ -e $E/database-password ] || openssl rand -hex 24 > $E/database-password
echo "postgresql://openpool:$(cat $E/database-password)@db:5432/openpool" > $E/database-dsn
umask 022
```

`umask 077` makes the files created in between readable by root only;
`umask 022` sets it back. Running the block again is safe: it keeps the
password it already made.

The database takes its password only on its very first start. After that,
keep `database-password` as it is: a new password wouldn't match the
database any more.

## Part 2: add the database to the stack

The database comes in its own stack file, which `pool-compose` adds to the
pool's stack because your settings file names it (the `EXTRA_COMPOSE_FILE`
line from Step 1). Make its folder:

<!-- testnet-only -->
```sh
install -d -m 0755 /opt/openpool/testnet-db
```

Then create the file `/opt/openpool/testnet-db/compose.testnet-db.yml` with
this in it:

```yaml
# =============================================================================
#  TESTNET ONLY: a practice PostgreSQL inside the stack. Never for production.
# =============================================================================
# Added with a second -f. A production pool leaves this file out and points
# database-dsn at the database its operator runs.
#
# The official PostgreSQL image, with one all-powerful login, "openpool",
# whose password is in database-password. On its first start (empty volume)
# it creates the database "openpool". Only the stack's own containers can
# reach it, by the name "db".

services:
  db:
    image: postgres:18.4-trixie@sha256:a02db8cac496f15b094798a38254f14d6e00741f709360e5e00bb6668ea31636
    environment:
      CHAIN_ID: ${CHAIN_ID:?CHAIN_ID is not set}
      POSTGRES_USER: openpool
      POSTGRES_DB: openpool
      POSTGRES_PASSWORD_FILE: /run/secrets/database-password
    # Refuses to start unless the stack is set to Base Sepolia (84532).
    entrypoint:
      - sh
      - -c
      - |
        echo '*** TESTNET PRACTICE DATABASE. NOT FOR PRODUCTION: no backups, replication or monitoring. ***' >&2
        if [ "$$CHAIN_ID" != 84532 ]; then
          echo "refusing to start: CHAIN_ID is '$$CHAIN_ID', not 84532 (Base Sepolia). This database is for testnet only." >&2
          exit 1
        fi
        exec docker-entrypoint.sh postgres
    volumes:
      - db-data:/var/lib/postgresql
      - ${POOL_CONFIG_DIR}/database-password:/run/secrets/database-password:ro
    shm_size: 256m
    cpus: 2
    mem_limit: 2g
    memswap_limit: 2g
    stop_grace_period: 60s
    restart: unless-stopped
    healthcheck:
      # Over TCP on purpose: during its first start PostgreSQL runs a
      # temporary socket-only server, which mustn't count as ready.
      test: [CMD, pg_isready, -h, 127.0.0.1, -U, openpool, -d, openpool]
      interval: 5s
      timeout: 5s
      retries: 30

  # The tables are created once the database is ready.
  init:
    depends_on:
      db:
        condition: service_healthy

# The practice database's files. Created once by the operator; compose never
# deletes it, and refuses to start if it is missing.
volumes:
  db-data:
    external: true
    name: openpool_db-data
```

Besides the database itself, it makes the pool's `init` job wait until the
database is ready, so the tables are only created once it accepts
connections.

**Check.** The two files are readable by root only, the login line points at
the database in the stack, and the stack file is in place:

<!-- testnet-only -->
```sh
ls -l /etc/openpool/database-password /etc/openpool/database-dsn
cut -d@ -f2 /etc/openpool/database-dsn
grep -c '^  db:' /opt/openpool/testnet-db/compose.testnet-db.yml
```

Expected:

```
-rw------- 1 root root ... /etc/openpool/database-dsn
-rw------- 1 root root ... /etc/openpool/database-password
db:5432/openpool
1
```

Then go back to [Step 6 of the guide](TESTNET_DOCKER_GUIDE.md#step-6-the-pools-settings-files).

## Looking inside the database

Once the pool is running, `psql`, PostgreSQL's command-line tool, can look
inside the database's container, `openpool-db-1`. For example, this lists
the pool's tables:

<!-- testnet-only -->
```sh
docker exec openpool-db-1 psql -U openpool -d openpool -c '\dt openpool.*'
```

If the database's container keeps stopping with `refusing to start: CHAIN_ID
is …`, the settings file isn't set to testnet (`NETWORK=testnet`, Step 1).
The pool's programs wait for the database, so nothing else starts either.

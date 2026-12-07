# A simple practice database (testnet only)

> [!CAUTION]
> **Never use this for a production pool.** A production pool's database
> holds its members' accounts, balances and payouts. It needs separate logins
> for separate jobs, backups that have been restored from successfully,
> a copy in another location, monitoring, and the logins, passwords and API
> keys kept in a proper secrets store. A single container with one
> all-powerful login, on the same server as the pool, has none of that. It
> is only for practising with test money. See
> [Step 5 of the guide](DEPLOYMENT_GUIDE.md#step-5-the-database) and the
> [deployment notes](original/MAINNET_DEPLOYMENT.md).

This page belongs to
[Step 5 of the deployment guide](DEPLOYMENT_GUIDE.md#step-5-the-database).
It starts the simplest database a practice pool can use: one PostgreSQL 18
container on the same server, with one login, `openpool`, that may do
everything, and one database, also called `openpool`.

The database isn't part of the pool's stack. You start it once, here, and
Docker restarts it whenever the server restarts. It joins the pool's private
network, `openpool`, which you created at the start of Step 5, so the
pool's programs can reach it. Nothing outside the server can.

## Part 1: a password

Make a random password:

<!-- testnet-only -->
```sh
openssl rand -hex 24
```

It prints 48 letters and digits. That is the database's password. You put it
into two files next, so keep it on screen.

## Part 2: the database's settings

Create the file `/etc/openpool/practice-db.env` with these three lines, and
put the password from Part 1 after `POSTGRES_PASSWORD=` in place of
`PASTE_THE_PASSWORD`:

```text
POSTGRES_USER=openpool
POSTGRES_PASSWORD=PASTE_THE_PASSWORD
POSTGRES_DB=openpool
```

On the database's first start, PostgreSQL reads them to create the login
`openpool` with that password, and the database `openpool`.

## Part 3: the pool's login line

Create the file `/etc/openpool/database-dsn` with this one line, again with
the password in place of `PASTE_THE_PASSWORD`:

```text
postgresql://openpool:PASTE_THE_PASSWORD@openpool-db:5432/openpool
```

This is how the pool reaches the database. `openpool-db` is the name the
database's container gets in Part 4; the pool's programs find it by that
name on their network.

Both files hold the password, so make them readable by root only:

<!-- testnet-only -->
```sh
chmod 600 /etc/openpool/practice-db.env /etc/openpool/database-dsn
```

## Part 4: start the database

The database keeps its files in a Docker volume of its own,
`openpool-practice-db`, so they survive the container being restarted or
replaced. Create the volume, then start the database:

<!-- testnet-only -->
```sh
docker volume create openpool-practice-db
docker run --detach --name openpool-db --restart unless-stopped \
  --network openpool \
  --env-file /etc/openpool/practice-db.env \
  --cpus 2 --memory 2g \
  --shm-size 256m \
  --volume openpool-practice-db:/var/lib/postgresql \
  postgres:18.4-trixie
```

This downloads PostgreSQL 18.4 the first time, then starts it in the
background on the pool's network, with the settings from Part 2. Docker
starts it again if it stops and when the server restarts. `--cpus` and
`--memory` keep it to 2 processor cores and 2 GB of memory, so a slow query
can't take over the server. `--shm-size` gives PostgreSQL the shared working
memory it needs for bigger queries.

**Check.** Wait about ten seconds, while the database is created on its
first start, then ask it whether it is ready:

<!-- testnet-only -->
```sh
docker exec openpool-db pg_isready --username openpool --dbname openpool
```

Expected: `/var/run/postgresql:5432 - accepting connections`.

Then go back to the check at the end of
[Step 5](DEPLOYMENT_GUIDE.md#step-5-the-database).

## The tables

You don't create the pool's tables yourself. The pool's code comes with a
numbered list of **migrations**, small scripts that each create or change
some tables. The pool's `init` job applies them when the pool first starts
(Step 9), and again after each upgrade, so the tables always match the
pool's code.

Once the pool has started, you can list the tables:

<!-- testnet-only -->
```sh
docker exec openpool-db psql --username openpool --dbname openpool --command '\dt openpool.*'
```

## Looking after the practice database

- Stopping or starting the pool (`pool-compose down`, `pool-compose up -d`)
  doesn't touch the database: it keeps running on its own.
- To stop the database itself, stop the pool first, then run
  `docker stop openpool-db`. `docker start openpool-db` starts it again.
- The practice pool's records are in the volume `openpool-practice-db`.
  Deleting that volume deletes them for good.

## Upgrading PostgreSQL

The database's settings live in the `docker run` command from Part 4, so a
newer PostgreSQL 18 (for example 18.5) means removing the container and
starting it again with the new version. The records stay in the volume
throughout: removing a container never removes its volume.

First stop the pool, so nothing is writing to the database:

<!-- testnet-only -->
```sh
pool-compose stop
```

Then stop and remove the database's container:

<!-- testnet-only -->
```sh
docker stop openpool-db
docker rm openpool-db
```

Then run the `docker run` command from Part 4 again, with the new version
in its last line in place of `18.4` (for example `postgres:18.5-trixie`),
and run Part 4's check. When it says `accepting connections`, start the
pool again:

<!-- testnet-only -->
```sh
pool-compose start
```

This works between versions of PostgreSQL 18. Moving to PostgreSQL 19 needs
the records copied out and back in with PostgreSQL's own tools; for a
practice pool, starting a new practice pool is usually simpler.

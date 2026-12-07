# Deploying a pool with Docker, step by step

This guide sets up a complete pool on a brand-new server, with every part of
the pool running in **Docker containers** started together by **Docker
Compose**. It works for both of TIG's networks: **mainnet**, the real one,
and **testnet**, a practice copy. You choose which in Step 1. It explains each
step as it goes. No previous knowledge is assumed.

Almost every step is the same on both networks. Where one differs, the guide
says so with **On testnet** and **On mainnet**. If you haven't run a pool
before, set one up on testnet first: it costs nothing, and every mistake is
free.

The pool has a vocabulary of its own (collateral, spending cap, custody,
settlement and so on). The [glossary](GLOSSARY.md) explains each word in a
sentence or two. Once the pool is running, the
[operator handbook](OPERATOR_HANDBOOK.md) lists the operator's jobs.

The guide has two stages:

1. **Prepare** (Steps 1–8). Install Docker, build the pool's image, write
   your settings, and let the pool's setup command write every other
   settings file. Nothing runs yet.
2. **Start** (Steps 9–17). Start the whole pool with one command, check
   each part, make the one-time records that need a running pool, then switch
   the pool on for members.

> [!IMPORTANT]
> **This guide needs an openpool release**: one that includes the Docker
> setup (the files `Dockerfile`, `deploy/compose/compose.yml` and
> `deploy/compose/pool-compose`, and the tools `migrate.py`,
> `install_web_assets.py` and `setup.py`). Earlier releases, such as
> `mainnet-community-pool-20261120`, don't include them and use the pool's
> older names. Step 1 shows where the release's tag goes; Step 4 stops with a
> clear error if the tag is too old.

## Contents

| Section | What it covers |
|---|---|
| [Mainnet and testnet](#mainnet-and-testnet) | TIG's two networks, the blockchains under them, and why practise on testnet first |
| [What differs between the two networks](#what-differs-between-the-two-networks) | The addresses, tokens and money that differ |
| [How the pool runs in Docker](#how-the-pool-runs-in-docker) | The containers, the folders, and how they fit together |
| [What you will need](#what-you-will-need) | The server, domain, wallet, database and money |
| [What a production pool needs beyond this guide](#what-a-production-pool-needs-beyond-this-guide) | Parts a mainnet pool needs that each operator sets up |
| **[Stage 1: prepare](#stage-1-prepare)** | **Nothing runs until Stage 2** |
| [Step 1](#step-1-decide-the-pools-settings) | Choose the release, network, web addresses, wallet and operator name, write them into the settings file, and get the TIG API key |
| [Step 2](#step-2-install-docker-and-the-other-system-software) | Install Docker, Docker Compose, Git and a few tools |
| [Step 3](#step-3-the-settings-folders) | Create the folders for the settings and the code |
| [Step 4](#step-4-download-the-pools-code-and-build-its-image) | Download the pool's code, build the pool's image, and install the stack's command |
| [Step 5](#step-5-the-database) | Create the pool's network, and say how the pool reaches its database: a simple practice database on testnet, your production database on mainnet |
| [Step 6](#step-6-the-pools-settings-files) | Save the TIG API key, then let setup write every other settings file |
| [Step 7](#step-7-cloudflare-and-the-certificate) | Set up Cloudflare and save the certificate |
| [Step 8](#step-8-the-pools-volumes-and-a-last-check) | Create the pool's volumes, and check Stage 1 |
| **[Stage 2: start](#stage-2-start)** | |
| [Step 9](#step-9-start-the-pool) | Work out the start heights and start everything |
| [Step 10](#step-10-check-the-api) | Check the pool's API |
| [Step 11](#step-11-check-the-public-addresses) | Check the pool on its public addresses |
| [Step 12](#step-12-pause-new-work-and-set-a-spending-limit) | Pause new work and set the spending limit |
| [Step 13](#step-13-check-the-collectors-and-the-coordinator) | Check the collectors and the coordinator, and the operator page |
| [Step 14](#step-14-record-testnets-free-fee-credit) | **Testnet only:** record testnet's free 10 TIG fee credit |
| [Step 15](#step-15-give-the-pool-wallet-eth-for-gas) | Send the pool wallet ETH for gas and record it |
| [Step 16](#step-16-open-the-pool-to-members-money) | Switch on member deposits and withdrawals; on mainnet, fund the fee balance |
| [Step 17](#step-17-switch-on-submissions-and-new-work) | Switch on submissions and new work |
| [Looking after the stack](#looking-after-the-stack) | Everyday commands: status, logs, restarts, settings |
| [Backups and clean-up](#backups-and-clean-up) | Who backs up the database, old evidence cleared away every night, a lost server |
| [The health check](#the-health-check) | A check every five minutes: disk, services, blocks, spending, ledger, certificate |
| [Step 18](#step-18-upgrade-to-a-new-release) | Install a new pool and worker release, with a way back |

**Shaded command blocks.** Command blocks with a light red background and a
"Testnet only" label are only for a testnet pool: the practice database (on
its own page, from Step 5), testnet's free fee credit (Step 14) and the
faucet's ETH (Step 15). A mainnet pool doesn't run them. Every other block is
the same on both networks. (GitHub can't shade code blocks. There, look for
"testnet only" in the text around them.)

## Mainnet and testnet

TIG runs two separate copies of its network:

- **Mainnet** is the real one. TIG tokens there are worth real money, and a
  mistake can lose real money.
- **Testnet** is a practice copy. It works the same way, but its TIG tokens
  are "test TIG" with no value. Anyone can make mistakes there for free.

TIG's tokens live on a blockchain called **Base**. A blockchain is a shared,
public record book of who owns which tokens, kept by many computers at once.
Base also has a practice copy, called **Base Sepolia**. TIG mainnet uses Base;
TIG testnet uses Base Sepolia. On Base Sepolia, both the test TIG and the
**ETH** (the coin that pays the small fee for every transfer on Base, called
"gas") are free practice versions.

So a testnet pool lets you run through the whole setup, and later the whole
money cycle, without risking anything. A mainnet pool holds members' real
money from the moment it opens to them.

## What differs between the two networks

It is the same software, the same release and the same steps. The pool's
setup command (Step 6) fills in the right values for the network you choose
in Step 1; you never type them yourself. These were checked against the live
networks on 13 November 2026:

| What | Mainnet | Testnet |
|---|---|---|
| TIG network address (its "API": the web address the pool asks for TIG's data) | `https://mainnet-api.tig.foundation` | `https://testnet-api.tig.foundation` |
| Blockchain the tokens live on | Base | Base Sepolia |
| Chain ID (a number that identifies each blockchain, so a transfer meant for one can't be replayed on another) | `8453` | `84532` |
| TIG token contract (the program on the blockchain that keeps the TIG balances) | `0x0c03ce270b4826ec62e7dd007f0b716068639f7b` | `0x3366feee9bbe5b830df9e1fa743828732b13959a` |
| Blockchain access point (an "RPC" endpoint: a public server the pool asks to read the blockchain) | `https://mainnet.base.org`, and `https://base-rpc.publicnode.com` for tracing transactions | `https://sepolia.base.org` for the custody collector, `https://base-sepolia-rpc.publicnode.com` for the API |
| Block explorer (a website showing every transaction) | `https://basescan.org` | `https://sepolia.basescan.org` |
| TIG dashboard (where the pool wallet gets its TIG API key) | `https://play.tig.foundation` | `https://test.tig.foundation` |
| The pool's fee balance at TIG | Topped up with TIG through the pool (Step 16) | 10 free test TIG for a new account, recorded once (Step 14) |
| ETH for gas | Real ETH, bought and sent from your own account (Step 15) | Free test ETH from a faucet (Step 15) |
| The database | Yours, run to production standards (Step 5) | A simple practice container is enough (Step 5) |

The test TIG token reports 18 decimal places, the same as real TIG.

> **On testnet: TIG testnet sometimes stops producing blocks.** A "block" is the
> network's regular update, normally one a minute. From 26 October to
> 18 November 2026, TIG testnet's newest block stayed at height 1389619. On
> 20 November it was running normally again (block 1392450). Base Sepolia
> was running normally throughout.
>
> Stage 1 of this guide doesn't depend on TIG testnet. But the pool refuses
> to do any work while TIG's newest block is more than a few minutes old, so
> while testnet is stalled the pool will install but will not run benchmarks.
> [Step 14](#step-14-record-testnets-free-fee-credit) shows how to check.

## How the pool runs in Docker

A **container** is a program packed together with everything it needs
(Python, the pool's add-ons, the pool's code) and run in its own sealed-off
space on the server. The package it is started from is an **image**. This
guide builds one image itself, the pool's, from the release's code. nginx
comes as a ready-made image.

**Docker Compose** starts and stops a group of containers together, as a
**stack**, from one file that describes them all. The release brings that
file, `deploy/compose/compose.yml`. Each part of the pool is one
**service** in the stack:

| Service | What it does | Runs |
|---|---|---|
| `init` | Creates and updates the database's tables, and opens the pool's accounts | Once per start, then stops |
| `web-assets` | Copies the website's style and script files to where nginx serves them | Once per start, then stops |
| `api` | The **API**, the pool's main program: the website, members' workers and the operator page | All the time |
| `nginx` | The web server that takes visitors' connections from Cloudflare and passes them to the API | All the time |
| `blocks`, `reports`, `funding`, `custody` | The four **collectors**, which read from TIG and Base (Step 13 says what each reads) | All the time |
| `coordinator` | Creates benchmarks, hands them to members and submits them to TIG | All the time |

One command starts them all in the right order: first the database's
tables, then the API and the collectors, and nginx once the API answers. Every container that runs all the time is restarted by Docker
if it stops, and again when the server restarts.

The pool's own programs (the API, the four collectors and the coordinator,
plus the one-off jobs) share one budget of processor and memory: 1.5 cores
and 2 GB between them, slowing down from about 1.75 GB, with no swap. It is
the same budget as a pool installed without Docker, kept in the same file,
`openpool.slice`, which systemd (the server's service manager) enforces; the
stack places each of the pool's containers inside it. `pool-compose` installs
that file from the release before anything starts (Step 6). nginx stays
outside it, so a busy pool can't slow down the website's front door.

The database isn't part of the stack. The pool reaches it through one line
in a settings file, wherever it runs (Step 5).

The containers keep nothing important inside themselves. What you write
yourself lives in folders on the server; each container is given
(**mounted**) only the files it needs, read-only:

| Folder | Holds |
|---|---|
| `/root/openpool-deploy.env` | Your settings (Step 1). Docker Compose reads it too |
| `/etc/openpool/` | The settings files, passwords, certificate and nginx's settings. The pool's setup command writes most of them (Step 6) |
| `/opt/openpool/` | The pool's code and the files the images are built from |

What the pool writes itself lives in **volumes**: storage areas Docker looks
after, kept in `/var/lib/docker/volumes/`. You create them once, in Step 8.
After that, Docker Compose only uses them: it never deletes them, and it
refuses to start the pool if one is missing, rather than quietly starting on
a new, empty one. They stay when containers are replaced:

| Volume | Holds |
|---|---|
| `openpool_spool-blocks`, `…_spool-reports`, `…_spool-funding`, `…_spool-custody` | Each collector's **spool**: a raw copy of everything it reads from TIG and Base, saved before it goes into the database |
| `openpool_spool-starter-credit` | The evidence for testnet's free fee credit (Step 14). Stays empty on mainnet |
| `openpool_web` | The website's style and script files, every release's |

The pool's image has its own account, `openpool`, which every pool program
runs as, so the server needs no account for the pool. The programs can't
change anything inside their containers, and each collector may write only
to its own spool volume. nginx can reach the API and nothing else.

## What you will need

You don't need all of these at the start. Each one is explained at the step
that uses it.

| Thing | What it is | Needed from |
|---|---|---|
| A server running **Ubuntu 24.04 or 26.04** that you can log in to as root (the administrator account) | The computer the pool runs on. See the requirements below | Step 2 |
| A domain name managed in **Cloudflare** | The web address the pool will have, for example `testpool.example.org`. Cloudflare is a service that sits in front of the server and handles the secure (HTTPS) connection | Step 7 |
| **MetaMask** in your browser | A wallet: a browser add-on that holds the private keys for blockchain accounts and signs transfers | Step 1 |
| A **PostgreSQL 18** database | **On testnet**, the simple practice database from Step 5's page. **On mainnet**, a database run to production standards (Step 5) | Step 5 |
| ETH for gas | **On testnet**, free test ETH on Base Sepolia from a "faucet" (a website that hands out test coins). **On mainnet**, a little real ETH on Base in your own wallet | Step 15 |
| TIG for the fee balance | **On mainnet only**: real TIG on Base in your own wallet, to top up the pool's fee balance at TIG. Testnet gives the pool 10 test TIG for free | Step 16 |

### Server requirements

| What | Minimum | Why |
|---|---|---|
| Operating system | Ubuntu 24.04 or 26.04 | Both are long-term support (LTS) versions, which get security updates for years. This guide was tested on 24.04 |
| Processor | 2 cores, `x86_64` or `aarch64` | The pool's programs share 1.5 cores; on testnet, the practice database is allowed up to 2 more |
| Memory | 4 GiB | The pool's programs share 2 GiB; on testnet, the practice database is allowed up to 2 GiB more |
| Free disk space | 50 GB | The pool keeps a record of every TIG block it sees, and that record grows over time. The images take about 1 GB |
| Access | An SSH login that can become root with `sudo -i` | Every command in this guide runs as root |

Use a server that doesn't already run nginx or anything else on ports 80 and
443, such as a pool installed without Docker: the pool's nginx container
needs both. Don't run members' worker programs on the pool's server either:
benchmarks belong on members' own machines, and the pool's limits only cover
the pool's own programs.

**On mainnet, plan for much more disk.** The pool keeps a copy of everything
it reads from TIG and Base, and the database grows with every block. One
mainnet pool, before the pool switched to its leaner record format, measured
about 26 GB of database and 21 GB of saved blocks, and its backups on a second
server took about 88 GB. The leaner format writes much less, but the only
reliable figure is your own: watch how fast the disk fills in the first weeks
and size the disks from that. The nightly clean-up deletes old raw evidence,
and the [health check](#the-health-check) stops the two block collectors when
free space drops below 25 GiB, but adding disk in time is the operator's job;
the [operator handbook](OPERATOR_HANDBOOK.md#every-day-the-daily-check) gives
rough figures.

## What a production pool needs beyond this guide

> [!WARNING]
> **A mainnet pool holds its members' accounts, balances and payouts. This
> guide installs and starts the pool's software; some parts of a production
> pool are deliberately left to each operator.**
>
> The pool's repository doesn't provide these. Each operator decides how to
> do them, and a mainnet pool needs every one of them done properly before
> it opens to members.

**Parts the repository doesn't provide:**

| What | In this guide | For production |
|---|---|---|
| **The database** | On testnet, a simple practice container ([Step 5](#step-5-the-database)) | A database run to production standards: separate logins, tested backups in another location, monitoring, for example at a commercial PostgreSQL provider. See the caution box in Step 5 |
| **Backups** | None: the practice database has no backups ([Backups and clean-up](#backups-and-clean-up)) | The database provider's own backups, or, if you host the database yourself, your own backups to a second machine in another location, restored from at least once (a second folder on the same server doesn't count) |
| **Server security and secrets** | Not covered | A firewall, locked-down SSH, and the pool's logins, passwords, API key and operator token kept in a proper secrets store, with a safe copy somewhere other than the server |
| **Cloudflare and its certificate** | Set up by hand ([Step 7](#step-7-cloudflare-and-the-certificate)) | The same, plus a reminder to replace the certificate before it expires, since nothing renews it automatically |

**Choices the repository leaves open:**

| What | For production |
|---|---|
| **Alerts** | The [health check](#the-health-check) records the pool's health on the server; getting it sent to you by email, chat or a pager is up to you. Until then, someone has to look at it |
| **How long to keep records, and how much disk** | Measure how fast the pool's records grow, then choose how long to keep them and how big the disks must be |
| **Extra copies of the evidence** | Whether a second server also keeps a full copy of everything the pool has read from TIG, and whether it reads from TIG by itself too |
| **Money settings** | The spending limit, the operator's income wallet and reserve, CPU and/or GPU, and the TIG runtime version |

Some jobs aren't built into the pool yet and are done by hand, on testnet as
well as on mainnet: claiming TIG rewards and recording them, parts of round
settlement, ledger corrections, and moving the pool to a new server. The
full list is in [ROADMAP.md](original/ROADMAP.md).

## Stage 1: prepare

Steps 1–8 install the software, build the pool's image and write every file the
pool reads. None of the pool's programs runs during this stage, so a mistake
here costs nothing: correct the file and carry on. Do the steps in order.

## Step 1: decide the pool's settings

Everything you choose yourself goes into one small settings file,
`/root/openpool-deploy.env`, before anything is installed. Later steps read
it, so you only type each value once, and the pool's setup command (Step 6)
writes every other settings file from it. Two later steps also add lines to
it themselves, for values they work out: the release's commit in Step 4, and
the two start heights in Step 9. You don't edit those.

**1. The release.** The pool and worker versions to install are picked by
**release tag**: a fixed name the developers gave to a tested version, so
that every pool running a tag runs exactly the same code. Use the pool tag of
a release that includes the Docker setup (see the note at the top), and the
worker tag released with it. Tags are plain version numbers, such as
`v1.0.0`, and the same release runs on testnet and mainnet.

**2. Two web addresses.** The pool needs one address for its website, which
members and you open in a browser, and one for its **API**, the address
members' worker programs (and the website itself) talk to behind the scenes.
Both must be under a domain you manage in Cloudflare. For example, if your
domain is `example.org`:

| Address | Example |
|---|---|
| Website | `testpool.example.org` |
| API | `testpool-api.example.org` |

You don't have to set anything up in Cloudflare yet; that comes in Step 7.
Only pick the names now.

**3. The pool wallet.** The pool needs its own blockchain account (a
**wallet address**, a long code starting with `0x`). It is used for two
things at once: it holds members' deposits (the **custody** wallet), and it
is the pool's identity at TIG (the **benchmarker**) that submits all
benchmarks. Create a brand-new one for this pool. Don't reuse an account that
already has history, and don't reuse your testnet pool's wallet for a mainnet
pool: the same address exists on both networks, but each pool's records
start from that wallet's own empty history.

In MetaMask (Browser):

1. Add your network if MetaMask doesn't already list it
   (**Networks → Add a network → Add a network manually**):

   | Field | On mainnet | On testnet |
   |---|---|---|
   | Network name | Base | Base Sepolia |
   | Default RPC URL | `https://mainnet.base.org` | `https://sepolia.base.org` |
   | Chain ID | `8453` | `84532` |
   | Currency symbol | `ETH` | `ETH` |
   | Block explorer URL | `https://basescan.org` | `https://sepolia.basescan.org` |

2. Create a new account (**Accounts → Add account**) and name it, for example,
   "Pool wallet". Copy its address.
3. If MetaMask offers to upgrade it to a **"smart account"**, say no. The
   pool only works with an ordinary account; it refuses to start its wallet
   records if the account has been upgraded.
4. Don't send anything to it yet. Funding the wallet is covered in Step 15.

**4. Your operator name.** A name of your choosing that the pool writes into
its records whenever you make an operator decision, for example
`Jane Operator`.

**5. A note for the wallet's opening balance.** The pool records it with the
wallet's starting balance once the pool runs. The example below can stay as
it is.

Now write the settings file. The wallet address must be in **lower case**,
and MetaMask shows a mix of capitals and small letters. This prints it in
lower case; put your address in place of the example:

```sh
echo '0xPASTE_YOUR_POOL_WALLET_ADDRESS_HERE' | tr A-F a-f
```

Add these lines to `/root/openpool-deploy.env` (a new file), with your
values in the first eight:

```text
POOL_TAG=PASTE_THE_POOL_RELEASE_TAG
WORKER_TAG=PASTE_THE_WORKER_RELEASE_TAG
POOL_HOST=testpool.example.org
API_HOST=testpool-api.example.org
POOL_WALLET=0x...
OPERATOR="Jane Operator"
OPENING_REASON="Operator funds held by the new pool wallet at launch"
POOL_NAME="Community Pool"
NETWORK=testnet
RUNTIME_VERSION=0.0.8
POOL_CONFIG_DIR=/etc/openpool
```

| Line | What it is |
|---|---|
| `POOL_TAG`, `WORKER_TAG` | The release (item 1) |
| `POOL_HOST`, `API_HOST` | The two web addresses (item 2) |
| `POOL_WALLET` | The pool wallet, in lower case (item 3) |
| `OPERATOR` | Your operator name (item 4) |
| `OPENING_REASON` | The note for the opening balance (item 5) |
| `POOL_NAME` | The pool's name as visitors see it: on the website, and in the messages members sign with their wallet. Keep `Community Pool`, or choose your own: up to 40 letters, digits, spaces and `. , ' ( ) -`. You can change it later: edit this line, run setup (Step 6) and restart the API |
| `NETWORK` | `testnet` or `mainnet` (the example says `testnet`). Setup fills in that network's addresses, chain ID and token everywhere they're needed. Choose it once: a pool's records only make sense on the network they came from |
| `RUNTIME_VERSION` | The TIG runtime version, explained below |
| `POOL_CONFIG_DIR` | The settings folder (Step 3) |

Don't use `#`, `&`, `$`, `"` or `\` inside `OPERATOR` or `OPENING_REASON`:
setup refuses them, because these values are copied into other files where
those characters would break things. Then make the file readable by root
only:

```sh
chmod 0600 /root/openpool-deploy.env
```

**The runtime version** decides which version of each challenge's official
program members run. For every active TIG challenge, the pool looks up that
challenge's official program at this version, and only offers challenges
where one exists. Which challenges are active depends on the network and the
round. On mainnet on 27 October 2026, seven challenges were offered at
`0.0.8`. As an example on testnet: on 13 November 2026, TIG testnet listed 11
challenges.
Eight have a `0.0.8` program: satisfiability, vehicle routing, knapsack,
vector search, hypergraph, neural-net optimizer, job scheduling and energy
arbitrage. The other three (zk optimization, CUR decomposition and influence
maximization) only have version `0.0.5` published, so this pool won't offer
them.

Having a program isn't enough: a challenge must also be **active**, and TIG
switches each one on at a set round. At testnet's current round (138, checked
16 November 2026) only three are active, all of them CPU challenges: vehicle
routing, knapsack and energy arbitrage. Those are what this pool offers for
now. Job scheduling, vector search and hypergraph switch on at round 200;
satisfiability and the neural-net optimizer are set far in the future.

**6. The TIG API key.** This is the password the pool's coordinator uses to
submit benchmarks to TIG in the pool wallet's name. TIG gives one to every
wallet that connects to its dashboard. Nothing uses it until submissions are
switched on in Step 17, but it's fetched in the browser like the wallet, so
get it now.

In the browser:

1. In MetaMask, switch to the pool wallet account (item 3).
2. Open TIG's dashboard, <https://play.tig.foundation> on mainnet or
   <https://test.tig.foundation> on testnet, read the terms, and connect the
   wallet. If MetaMask asks you to sign a message, that's fine. Don't approve
   any transaction.
3. Copy the API key with the copy icon next to it and put it in your
   password manager. Treat it like a password: anyone who has it can submit
   benchmarks as your pool. It goes into its own file in Step 6, **not**
   into `/root/openpool-deploy.env`.

**Don't top up the fee balance on TIG's dashboard** (the **Top-Up TIG** /
**Burn Tokens** buttons), on either network. The pool keeps its own record of
the fee balance and checks it against TIG's, so top-ups go through the pool:
on mainnet in Step 16. On testnet, connecting gives the pool wallet a free
10 TIG fee credit, which the pool records in Step 14.

**Check:**

```sh
cat /root/openpool-deploy.env
```

It should show your eleven lines. The wallet should be `0x` followed by 40
characters, all lower case.

## Step 2: install Docker and the other system software

Docker runs the containers, Docker Compose starts them as a stack, and
Buildx builds the images. Git downloads the pool's code. The others are
small tools later steps use.

```sh
apt-get update
apt-get install -y docker.io docker-compose-v2 docker-buildx git curl openssl ca-certificates python3
systemctl enable --now docker

# check: four version lines, then "active" and "systemd"
docker --version; docker compose version; docker buildx version; git --version; systemctl is-active docker
docker info --format '{{.CgroupDriver}}'
```

Docker Compose must be version 2.24 or newer; Ubuntu's own packages are.
The last line, `systemd`, means Docker hands its containers to systemd to
manage, which Ubuntu's Docker does by default. The pool's shared processor
and memory budget relies on it, and `pool-compose` refuses to start anything
without it.

## Step 3: the settings folders

The pool needs no user account of its own on the server: its image brings
one, and Docker creates the storage for the pool's data itself (see
[How the pool runs in Docker](#how-the-pool-runs-in-docker)). This step only
creates the folders for what you write yourself:

- `/etc/openpool` for the settings and passwords, which only root
  can open. Docker gives each container just the files it needs. `tls/` will
  hold the certificate, and `nginx/` nginx's settings;
- `/opt/openpool` for the pool's code and, on testnet, the practice
  database's stack file.

```sh
install -d -m 0700 /etc/openpool /etc/openpool/tls
install -d -m 0755 /etc/openpool/nginx
install -d -m 0755 /opt/openpool /opt/openpool/src /opt/openpool/releases
```

**Check:**

```sh
ls -ld /etc/openpool /etc/openpool/* /opt/openpool/*
```

Expected:

```
drwx------ 4 root root ... /etc/openpool
drwxr-xr-x 2 root root ... /etc/openpool/nginx
drwx------ 2 root root ... /etc/openpool/tls
drwxr-xr-x 2 root root ... /opt/openpool/releases
drwxr-xr-x 2 root root ... /opt/openpool/src
```

## Step 4: download the pool's code and build its image

This step downloads the pool's code from GitHub and builds the **pool's
image** from the exact, tested version named by the pool tag you chose in
Step 1. Every pool program runs from this one image.

The image is named after the version's unique ID (its **commit**), for
example `openpool:15be04d1…`, and contains exactly what the tag names,
nothing from the rest of the download. A copy of the same version is also
unpacked into its own folder under `/opt/openpool/releases/`, for
the stack file the pool runs from.

The release also brings the stack's own command, **`pool-compose`**, which
the block copies to `/usr/local/sbin/`. The rest of this guide uses it for
everything: `pool-compose setup` writes the settings files (Step 6), and
every other use, such as `pool-compose up -d` or `pool-compose logs api`, is
a Docker Compose command. It adds what every one of those needs: your
settings file, the release's stack file, and on testnet the practice
database's file.

It reads the pool tag from the settings file (Step 1), and adds the
release's commit to that file as a new line, `POOL_COMMIT=…`. The build
takes a few minutes the first time, while Docker downloads Python and the
pool's add-ons.

```sh
. /root/openpool-deploy.env
P=/opt/openpool/src/pool
git clone https://github.com/tig-foundation/tig-community-pool.git $P

POOL_COMMIT=$(git -C $P rev-list -n1 "$POOL_TAG")
REL=/opt/openpool/releases/$POOL_COMMIT
install -d -m 0755 "$REL"
git -C $P archive "$POOL_TAG" | tar -x -C "$REL"
git -C $P archive "$POOL_TAG" | docker build --build-arg POOL_COMMIT="$POOL_COMMIT" -t "openpool:$POOL_COMMIT" -
install -m 0700 "$REL/deploy/compose/pool-compose" /usr/local/sbin/pool-compose
echo "POOL_COMMIT=$POOL_COMMIT" >> /root/openpool-deploy.env
```

If the build stops at once with `failed to read dockerfile` or `Dockerfile:
no such file`, the pool tag is a release from before the Docker setup (see
the note at the top of this guide).

The worker's code isn't downloaded: members' computers fetch it from GitHub
themselves, and setup (Step 6) fetches the one file the pool needs from it.

**Check.** The settings file now ends with the commit, the image knows its
own commit, the pool's add-ons load inside it, and the stack's command is in
place:

```sh
. /root/openpool-deploy.env
tail -n 1 /root/openpool-deploy.env
docker run --rm openpool:$POOL_COMMIT cat BUILD_COMMIT
docker run --rm openpool:$POOL_COMMIT python -c 'import psycopg2, fastapi, uvicorn, blake3, eth_account; print("add-ons ok")'
command -v pool-compose
```

Expected: `POOL_COMMIT=` followed by the commit, the same commit again,
`add-ons ok`, then `/usr/local/sbin/pool-compose`.

## Step 5: the database

The pool keeps all its records in a **PostgreSQL** database, version 18:
member accounts and balances, collateral holds, benchmarks, everything it has
read from TIG and Base Sepolia, and the ledger of every money movement. It
needs an empty database and a login that may create tables in it. You don't
create the tables yourself: the pool applies its **migrations**, the scripts
that create them, when it first starts (Step 9).

Setting up the database is the operator's job. The pool only needs to know
how to reach it.

**First, the pool's network.** The pool's programs talk to each other, and to
a database on this server, over their own private network, `openpool`.
Nothing outside the server can reach it. Create it once:

```sh
docker network create openpool
```

It prints the new network's ID, a long string of letters and digits.

**How the pool reaches its database.** One line says where the database is
and how to log in. It is called a **DSN** ("data source name") and has this
form:

```text
postgresql://login:password@host:5432/database
```

It goes into one file, `/etc/openpool/database-dsn`, which only root can
read. Setup (Step 6) copies it into the settings of the pool's programs. To
switch the pool to another database later, you change this one line; the
pool's stack stays as it is.

### On testnet: a simple practice database

For a practice pool, follow
[the practice database page](TESTNET_PRACTICE_DATABASE.md). It starts one
PostgreSQL container on the pool's network, with one login that may do
everything, and writes `database-dsn` for it. It takes a few minutes.

### For a production pool

> [!CAUTION]
> **A production database needs far more than the practice one.** It holds
> the members' accounts, balances and payouts, so it is the most important
> part of the pool. Don't run it as a simple container on the pool's
> server. At the very least it needs:
>
> - **separate logins for separate jobs**: one that creates and changes the
>   tables, and one for the pool's everyday programs that can't change the
>   tables or rewrite history;
> - **backups** in another location, which you have restored from
>   successfully, and ideally a live copy that can take over;
> - **monitoring and security updates**;
> - **safe storage of secrets**: the database logins and passwords, the TIG
>   API key and the operator token, kept in a proper secrets store with a
>   copy off the server.
>
> **For a production pool, a trusted provider that runs PostgreSQL for you
> is recommended over hosting it yourself,** for example
> [Tiger Data](https://www.tigerdata.com/). It takes care of most of the
> list above: its own backups, replacement hardware, monitoring and updates.
> The pool takes no backups of its own
> ([Backups and clean-up](#backups-and-clean-up)).
>
> **If you host the database yourself, back it up yourself:** routine
> backups to a second machine in another place are not optional, with a
> rehearsed way to restore them and carry on. The pool can't do this for
> you. The
> [deployment notes](original/MAINNET_DEPLOYMENT.md) describe what else the pool
> expects.

Put the everyday programs' login line in `/etc/openpool/database-dsn`, and
the login that creates and changes the tables in `/etc/openpool/owner-dsn`.
The `init` job then uses `owner-dsn`, and everything else uses
`database-dsn`. That login needs permission to use every table: apply the
release's `deploy/templates/grant-runtime-observer-privileges.sql` with your
provider's tools after the tables are created, and again after an upgrade
that adds tables (Step 18). Then make both files readable by root only:

```sh
chmod 600 /etc/openpool/database-dsn /etc/openpool/owner-dsn
```

**Check.** The login file is readable by root only, and names the database
you expect:

```sh
ls -l /etc/openpool/database-dsn
cut -d@ -f2 /etc/openpool/database-dsn
```

Expected: `-rw------- 1 root root ... /etc/openpool/database-dsn`, then the
database's host, port and name: `openpool-db:5432/openpool` for the practice
database.

## Step 6: the pool's settings files

The pool's programs read a handful of settings files in
`/etc/openpool/`. You write one of them yourself, the one with the
TIG API key. The pool's **setup command** writes all the others from your
settings file (Step 1) and `database-dsn` (Step 5):

| File | Read by | What's in it |
|---|---|---|
| `submission.env` | The coordinator only | The TIG API key. **You write this one** (Part 1) |
| `service.json` | The API | Your two web addresses, the pool wallet, the network, and on/off switches (all off for now) |
| `coordinator.json` | The coordinator, which creates benchmarks and submits them to TIG | The API address, the pool wallet, the network, and where it may download algorithms from |
| `runtime.env` | The API | The database login, and the **operator token** (see Part 2) |
| `collector.env` | The four collectors and the coordinator | The database login, and Base's address (Base Sepolia's on testnet) |
| `owner.env` | The `init` job | The login that creates and updates the tables: `owner-dsn` if you have one, otherwise the same as `database-dsn` |
| `network.env` | `pool-compose` | The network's values that the stack's programs are started with |
| `release-manifest.json`, `install_worker_v2.py` | The API and the coordinator | The **release manifest**: which pool and worker versions belong together, and the worker installer members download (see Part 2) |
| `nginx/pool.conf`, `nginx/00-cloudflare-peers.conf` | nginx | nginx's settings for your two addresses, and Cloudflare's address list |
| `tls/cloudflare-origin.key`, `tls/cloudflare-origin.csr` | nginx, and you in Step 7 | The certificate's private key, and the request you hand to Cloudflare |

### Part 1: `submission.env`

This file holds the TIG API key from Step 1, and only the coordinator is
given it. Nothing is sent with it yet: the coordinator only uses the key
once submissions are switched on in Step 17.

Add this line to `/etc/openpool/submission.env` (a new file), with
your key after the `=`:

```text
OPENPOOL_TIG_API_KEY=PASTE_YOUR_TIG_API_KEY
```

Then make it readable by root only, like the other `.env` files:

```sh
chmod 0600 /etc/openpool/submission.env
```

### Part 2: run setup

Setup runs in a throwaway container from the pool's image. It reads your
settings file and `database-dsn`, and writes the files in the
table above. On the way it:

- fills in the release's templates with your addresses, wallet and
  network: TIG's address, Base's chain ID, the TIG token and Base's
  addresses for the network you chose (the table in
  [What differs between the two networks](#what-differs-between-the-two-networks));
- builds the **release manifest** from the two tags. Members' computers ask
  the pool which worker version to install, and the manifest is the answer:
  the pool version, the worker version that goes with it, and the runtime
  version. Setup fetches the worker installer from GitHub at the worker tag
  and records its fingerprint (a **checksum**, which changes if even one
  character of the file changes). Members' installers check their own
  fingerprint against it, so an altered or outdated installer refuses to
  run. The pool refuses to start if the manifest doesn't match its code;
- makes a random **operator token**, the password for the pool's operator
  page;
- fetches Cloudflare's current address list for nginx;
- makes the certificate's private key and the request for Cloudflare, and
  prints the request;
- installs the pool's processor and memory budget, the release's
  `openpool.slice` (see
  [How the pool runs in Docker](#how-the-pool-runs-in-docker)), the two
  files of the nightly clean-up job, `openpool-nightly.service` and
  `openpool-nightly.timer`, and the two of the health check,
  `openpool-health.service` and `openpool-health.timer`, which you switch on
  later ([Backups and clean-up](#backups-and-clean-up),
  [The health check](#the-health-check)). These five files go in
  `/etc/systemd/system/`, outside `/etc/openpool/`, because systemd reads them
  from there.

You can run setup again at any time; after changing your settings file, for
example. It never replaces a secret that already exists (the operator token
and the certificate key), and it keeps everything you change yourself later,
such as the on/off switches. It only writes the values it owns: your
addresses, the wallet, the network, the release and the file locations.

**Keep the secrets secret.** `/etc/openpool/` now holds everything that
controls the pool: the database login, the operator token, the TIG API key
and the certificate's key. Never copy them from another pool, never paste
these files into a chat, an email or a support request, and keep a safe copy
of them somewhere other than this server (see
[What a production pool needs beyond this guide](#what-a-production-pool-needs-beyond-this-guide)).

```sh
pool-compose setup
```

Expected: five lines starting `wrote      /etc/systemd/system/`, for the
slice and the two files each of the nightly job and the health check, then one line for each settings file,
starting `wrote`, then
`No certificate yet. Paste this request into Cloudflare to get the origin certificate:` and the
request itself. You don't need to copy it now; Step 7 shows it again.

If setup stops with `setup stopped:`, the rest of the line says what's
wrong, for example a line missing from the settings file, a wallet address
with capital letters, or a worker tag that isn't published on GitHub (then
members couldn't install the worker). It also stops if Docker doesn't hand
its containers to systemd (Step 2's last check). Correct it and run setup
again.

**The operator token.** `runtime.env` now contains a long random password on
the line starting `OPENPOOL_OPERATOR_TOKEN=`. It is what you type to sign in to
the pool's operator page, and it gives full control of the pool. This prints
it (everything after the `=`); copy it into your password manager now:

```sh
grep '^OPENPOOL_OPERATOR_TOKEN=' /etc/openpool/runtime.env | cut -d= -f2
```

**Check.** Setup can also check everything without changing anything:

```sh
pool-compose setup --check
```

Expected, at this point:

```
PROBLEM: tls/cloudflare-origin.pem is missing: paste the origin certificate from Cloudflare
1 problem(s) to fix before starting
```

The certificate is the only thing missing, and it comes from Cloudflare in
Step 7. Any other `PROBLEM:` line says what to correct. If it also prints
`note: submission.env is missing`, Part 1 wasn't done; the pool can start
without it, but submissions stay off until the file holds the key.

**Why two Base addresses on testnet.** The custody collector uses Base's
official `sepolia.base.org`, which always gives the same answer about which
blocks are final. The API uses `base-sepolia-rpc.publicnode.com`, because it
also answers one request the official address refuses: tracing a
transaction. publicnode isn't used for the collector, because its machines
disagree with each other about which blocks are final, and the collector then
rejects most of what it reads. On mainnet, both use Base's official
`mainnet.base.org`, and only tracing goes to `base-rpc.publicnode.com`.

All the on/off switches (`funds_enabled`, `work_enabled`,
`settlement_enabled`, `submissions_enabled`, `new_work_enabled`) stay `false`
for now. You turn them on one at a time in Steps 16 and 17.

## Step 7: Cloudflare and the certificate

This step puts the pool on your two web addresses. Two things sit in front of
the API:

- **Cloudflare** is where the public sees the pool. Visitors and workers
  connect to Cloudflare, which passes their requests on to your server. It
  handles the padlock certificate that browsers check, and hides the server's
  own address.
- **nginx**, the web server, runs in its own container in the stack, with
  the settings setup wrote in Step 6. It receives those requests on the
  server, passes the website and API requests to the API, serves the
  website's style and script files directly, and drops any connection that
  didn't come through Cloudflare.

The connection between Cloudflare and your server is encrypted too, using an
**origin certificate**: a certificate Cloudflare issues just for that link.
Setup made the request for it on the server; Cloudflare signs it, and you
save the result back on the server. The secret half (the **private key**)
never leaves the server.

If you'd rather, Cloudflare can create the private key as well, and you copy
both onto the server. That route is
[the alternative after Part 3](#alternative-to-parts-1-and-3-let-cloudflare-make-the-key-too).
Either way works; the first keeps the private key off Cloudflare and your
computer.

Do the parts in this order. From Part 2 until the pool starts in Step 9,
visiting your addresses shows a Cloudflare error page; that's expected.

### Part 1: the certificate request (server)

(Skip this part if you're using
[the alternative](#alternative-to-parts-1-and-3-let-cloudflare-make-the-key-too).)

Setup saved the request it printed in Step 6. Show it again:

```sh
cat /etc/openpool/tls/cloudflare-origin.csr
```

Copy everything it prints, from `-----BEGIN CERTIFICATE REQUEST-----` to
`-----END CERTIFICATE REQUEST-----`, including those two lines.

### Part 2: Cloudflare settings (browser)

In the Cloudflare dashboard, open your domain, then:

1. **Origin certificate.** **SSL/TLS → Origin Server → Create Certificate.**
   Choose **Use my private key and CSR** and paste the request from Part 1.
   (For the alternative, follow
   [its own instructions](#alternative-to-parts-1-and-3-let-cloudflare-make-the-key-too)
   for this item instead.)
   Under hostnames, list **both** addresses (for example
   `testpool.example.org` and `testpool-api.example.org`), and remove any
   others it pre-fills. Keep the 15-year validity and click **Create**. Leave
   the page with the certificate open for Part 3.
2. **DNS.** **DNS → Records → Add record**, twice: type **A**, the name is the
   first part of each address (`testpool`, then `testpool-api`), the content
   is your server's IP address, and **Proxy status** on (the orange cloud).
   Use **A** records only (the server's IPv4 address), not **AAAA**: nginx
   in its container can't see where an IPv6 connection came from, and would
   turn Cloudflare away.
3. **Encryption mode.** **SSL/TLS → Overview**: set it to **Full (strict)**.
   That makes Cloudflare insist on the origin certificate when it connects to
   your server.
4. **Let workers through.** Cloudflare's **Browser Integrity Check** turns
   away requests that don't look like they came from a web browser, and that
   includes members' workers (they get `403`, error `1010`). Switch it off
   just for the API: **Rules → Overview → Create rule → Configuration Rule**,
   name it `Pool API worker requests`, choose **Edit expression** and paste
   (with your API address):

   ```text
   (http.host eq "testpool-api.example.org" and starts_with(http.request.uri.path, "/api/"))
   ```

   Add the setting **Browser Integrity Check → Off**, then **Deploy**.
5. **Don't cache the API.** Cloudflare can keep copies of pages to serve them
   faster. API answers must always be fresh. **Rules → Overview → Create
   rule → Cache Rule**, name it `Pool API cache bypass`, expression
   `(http.host eq "testpool-api.example.org")`, **Cache eligibility → Bypass
   cache**, then **Deploy**.

### Part 3: save the certificate (server)

Copy the **Origin Certificate** text from the Cloudflare page (from
`-----BEGIN CERTIFICATE-----` to `-----END CERTIFICATE-----`). On the server,
paste it into a new file, `/etc/openpool/tls/cloudflare-origin.pem`.

Then check it, and see when it expires (keep a note of the date):

```sh
pool-compose setup --check
openssl x509 -in /etc/openpool/tls/cloudflare-origin.pem -noout -enddate
```

Expected: `everything is in place`, then the expiry date, about 15 years
away. The check confirms the certificate belongs to setup's key, covers both
your addresses, and doesn't expire within 30 days; if not, it says which.

### Alternative to Parts 1 and 3: let Cloudflare make the key too

Here Cloudflare creates both halves, the certificate and its private key, and
you copy each into its file on the server, replacing the key setup made. Do
this in place of Part 1, item 1 of Part 2, and Part 3, then carry on with the
rest of Part 2.

1. In Cloudflare: **SSL/TLS → Origin Server → Create Certificate.** Choose
   **Generate private key and CSR with Cloudflare**, with key type **RSA
   (2048)**. Under hostnames, replace what it pre-fills with **both** your
   addresses (for example `testpool.example.org` and
   `testpool-api.example.org`). Keep the 15-year validity and click
   **Create**.
2. On the next page, keep the key format on **PEM**. It shows two boxes:
   **Origin Certificate** and **Private Key**. **Stay on this page until
   both are saved: Cloudflare shows the private key only once.** If you lose
   it, revoke that certificate in Cloudflare and create a new one.
3. On the server, paste each box (including the `-----BEGIN` and `-----END`
   lines) into its file. The key file already exists: replace its whole
   contents with the **Private Key** box.

   | File | Paste in |
   |---|---|
   | `/etc/openpool/tls/cloudflare-origin.pem` | The **Origin Certificate** box (a new file) |
   | `/etc/openpool/tls/cloudflare-origin.key` | The **Private Key** box, in place of what's there |

   If you saved the two boxes as files on your computer instead, copy them
   to the server with `scp`, move them to the two paths above as root, and
   then delete the copies on your computer: the private key shouldn't be
   left lying around anywhere but the server.
4. Run the check from Part 3. The expected result is the same.

**Ports.** Once the pool starts, nginx's container listens on ports 80 and
443 on all the server's addresses, so that Cloudflare can reach it. Docker
opens those ports itself, even if a firewall such as `ufw` is active and
doesn't list them; nginx drops every connection that doesn't come from
Cloudflare. The API's port (18080) listens only on the server itself, for
the checks in this guide, and the database has no port at all.

## Step 8: the pool's volumes, and a last check

The pool's records live in the volumes from
[How the pool runs in Docker](#how-the-pool-runs-in-docker). You create them
here, once, so that they belong to you rather than to Docker Compose.
Docker Compose then only uses them. Two things follow from that:

- **Compose can't delete them**, whatever command it is given.
- **Compose refuses to start the pool if one is missing**, with
  `external volume "openpool_…" not found`. Without this, a missing
  volume would quietly be replaced by a new, empty one.

Each volume starts empty. The first time a container uses it, it takes the
right owner and permissions from the pool's image. Running the command
again does no harm: an existing volume is left as it is.

```sh
for name in spool-blocks spool-reports spool-funding spool-custody spool-starter-credit web; do
  docker volume create openpool_$name
done
```

It prints the six volume names.

**Check: the end of Stage 1.** Setup's check finds nothing missing, the
pool's image is built, the volumes and the network exist, Docker Compose can
read the whole stack, and nginx accepts its settings and the certificate.

Docker Compose won't read the stack without the two start heights, which
only Step 9 works out, so the check stands in a `1` for each; nothing is
started. The last command tests nginx's settings in a throwaway container of
the same nginx image the stack uses (Docker downloads it the first time),
without starting a web server:

```sh
. /root/openpool-deploy.env
pool-compose setup --check
docker image ls --format '{{.Repository}}:{{.Tag}}' | grep -E "^openpool:$POOL_COMMIT\$"
docker volume ls -q --filter name=openpool_ | sort | tr '\n' ' '; echo
docker network inspect openpool --format 'network {{.Name}} is in place'
TIG_START_HEIGHT=1 BASE_START_HEIGHT=1 pool-compose config --quiet && echo "stack settings ok"
TIG_START_HEIGHT=1 BASE_START_HEIGHT=1 pool-compose config --services | sort | tr '\n' ' '; echo
docker run --rm --add-host api:127.0.0.1 -v /etc/openpool/nginx:/etc/nginx/conf.d:ro \
  -v /etc/openpool/tls:/etc/openpool/tls:ro \
  "$(grep -o 'nginx:[^ ]*@sha256:[0-9a-f]*' /opt/openpool/releases/$POOL_COMMIT/deploy/compose/compose.yml)" nginx -t
```

Expected:

```
everything is in place
openpool:<your commit>
openpool_spool-blocks openpool_spool-custody openpool_spool-funding openpool_spool-reports openpool_spool-starter-credit openpool_web
network openpool is in place
stack settings ok
api blocks coordinator custody funding init nginx reports web-assets
```

and, at the end, nginx's `syntax is ok` and `test is successful`.

A message such as `env file /etc/openpool/runtime.env not found`
or `required variable … is missing a value` names the file or setting that's
missing. That ends Stage 1.

## Stage 2: start

Everything the pool reads is now in place. This stage starts the whole pool
with one command, then checks each part in the order it started: the
database, the API, the public addresses, the collectors and the coordinator.
In between come the one-time actions that need a running pool: pausing new
work and setting the spending limit, and recording the fee credit and the gas
money. Last come the switches that open the pool to members.

## Step 9: start the pool

Two starting points are given to the collectors. **Once the pool has
started, they must never change:**

- **The TIG start height**: the TIG block the blocks collector starts reading
  from, set to TIG's newest block.
- **The Base start height**: the Base block (Base Sepolia on testnet) the
  custody collector starts from. The wallet's opening balance is taken as it
  was just before it. It's set to the newest **finalized** block (one that
  can no longer change) plus one.

They are worked out **in the same command that starts the pool**. The
blocks collector only ever reads TIG's newest block and never goes back for
older ones, so any TIG block made between working out its start height and
the collector starting would be missing for good. The pool counts a missing
block as one where nobody earned anything; more than 10 in a round raise a
warning, and more than 50 hold the round back for review.

**On mainnet, start in good time.** The pool can only settle a reward round
completely if it watched that round from its first block. So the round that
is already under way when the pool starts can't be settled properly. Start
the pool before the round in which you want to open it to members, and keep
new work paused (Step 12) until that round has begun.

**First, say that this is the pool's first start.** The `init` job refuses
to set up an empty database unless you say so. On an established pool, an
empty database means something has gone badly wrong: the database login
points at the wrong database, or the pool's records are missing. Carrying on
would start the pool again with no members and no balances, so `init` stops
the start instead. For this first start only, add this line to the end of
`/root/openpool-deploy.env`:

```text
FIRST_START=yes
```

You take it out again straight after the check below.

The command:

1. works out each height and adds it to the settings file as a new line,
   `BASE_START_HEIGHT=…` and `TIG_START_HEIGHT=…`, but only if that
   collector has never started. A collector that has started has saved
   something in its spool volume, so `never_started` checks whether the
   volume doesn't exist yet or is still empty, looking inside it with a
   throwaway container. If a height is already there from an earlier try,
   its old line is deleted first;
2. starts the whole stack.

So if the start stops with an error, you can fix the cause and run the same
block again: until a collector has started, its height is worked out afresh.
Once it has started, its height is kept. It asks your network's TIG and Base
for the heights, at the addresses setup wrote into `network.env`.

```sh
E=/root/openpool-deploy.env
. $E
. /etc/openpool/network.env
never_started() {
  docker volume inspect "openpool_spool-$1" >/dev/null 2>&1 || return 0
  [ -z "$(docker run --rm -v "openpool_spool-$1:/spool:ro" --entrypoint ls "openpool:$POOL_COMMIT" -A /spool)" ]
}
if never_started custody; then
  sed -i '/^BASE_START_HEIGHT=/d' $E
  echo "BASE_START_HEIGHT=$(curl -fsS -X POST "$BASE_RPC_URL" -H 'Content-Type: application/json' \
    -d '{"jsonrpc":"2.0","id":1,"method":"eth_getBlockByNumber","params":["finalized",false]}' \
    | python3 -c 'import json,sys; print(int(json.load(sys.stdin)["result"]["number"], 16) + 1)')" >> $E
fi
if never_started blocks; then
  sed -i '/^TIG_START_HEIGHT=/d' $E
  echo "TIG_START_HEIGHT=$(curl -fsS "$TIG_API_URL/get-block" \
    | python3 -c 'import json,sys; print(json.load(sys.stdin)["block"]["details"]["height"])')" >> $E
fi
tail -n 2 $E
pool-compose up -d
```

**What the `sed` commands change.** Each deletes one line, and only if it is
there:

| File | Line | Becomes |
|---|---|---|
| `/root/openpool-deploy.env` | `BASE_START_HEIGHT=…` (from an earlier try) | removed, then added again with a fresh height |
| | `TIG_START_HEIGHT=…` (from an earlier try) | removed, then added again with a fresh height |

The two heights print first, for example `BASE_START_HEIGHT=` followed by a
number in the tens of millions, and `TIG_START_HEIGHT=1392450`. Then Docker
Compose starts the services in order, which takes about half a minute. It
waits for each step before the next: `init` first, then the rest. It ends with a line for each service, such as
`Container openpool-nginx-1 Started`.

**Check.** Every service is in the state it should be:

```sh
pool-compose ps -a --format '{{.Service}}: {{.Status}}' | sort -t: -k1,1
pool-compose logs init web-assets
```

Expected (the times differ):

```
api: Up 1 minute (healthy)
blocks: Up 1 minute
coordinator: Up 1 minute
custody: Up 1 minute
funding: Up 1 minute
init: Exited (0) 1 minute ago
nginx: Up 1 minute
reports: Up 1 minute
web-assets: Exited (0) 1 minute ago
```

and, from the one-off jobs (Docker Compose's spacing after the names may
differ):

```
init-1        | 29 migrations applied, 7 ledger accounts open
web-assets-1  | installed assets/237af6f6…/app.js
web-assets-1  | installed assets/b376b65d…/style.css
```

If you ran the block more than once, there are more lines, from the earlier
tries; the website files then also say `already in place`.

`Exited (0)` is right for the three jobs: they did their work and finished.
`(healthy)` on the API means it answers its own check. `init`'s line shows
the database works: the pool's code comes with a numbered list of
**migrations**, small scripts that each create or change some of the
database's **tables** (members, balances, benchmarks and so on), and the
**accounts** are the named accounts of the pool's ledger, where every amount
is recorded as a move from one to another. The number of migrations depends
on the release.

Then check that the pool's programs are inside their shared budget:

```sh
systemctl show openpool.slice -p CPUQuotaPerSecUSec -p MemoryMax -p TasksMax
ls /sys/fs/cgroup/openpool.slice | grep -c '^docker-'
```

Expected:

```
CPUQuotaPerSecUSec=1.500000s
MemoryMax=2147483648
TasksMax=256
6
```

That is 1.5 cores, 2 GB and at most 256 processes, shared by the `6`
containers that run all the time inside it. If the limits show `infinity`,
the file isn't installed: run `pool-compose setup`, and the limits apply to
the running pool at once.

**Now take the first-start line out again.** Delete the line `FIRST_START=yes`
from `/root/openpool-deploy.env`. From now on `init` refuses an empty
database, which is the protection you want. It also refuses to run while the
line is still there, now that the database holds the pool's records, so the
line can't be forgotten: the next upgrade would stop and tell you to delete
it.

If a service is missing, or says `Exited (1)` or `Restarting`, its log says
why: `pool-compose logs <service>`. The API refuses to start if anything in
its settings doesn't match, for example if the release manifest names a
different commit from the image (Step 6), if the worker installer's checksum
is wrong (Step 6), or if it can't log in to the database (Steps 5 and 6).
After fixing the cause, run the block above again. If `init` had already
printed `migrations applied` on the earlier try, delete the `FIRST_START=yes`
line first; if you forget, `init` stops with a message saying so.

If `init` stops with `refusing to set up an empty database` on this first
start, the `FIRST_START=yes` line is missing or mistyped.

**Starting on boot.** Nothing else to do: Docker restarts every service that
runs all the time when the server restarts, until you stop it yourself
([Looking after the stack](#looking-after-the-stack)).

## Step 10: check the API

The **API** is the pool's main program. It serves the website, answers
members' workers, and runs the operator page. When it starts, it checks its
settings and refuses to run if anything doesn't match, so if it is running,
Stage 1 fits together.

It answers on the server itself at `127.0.0.1:18080`, with a summary of how
it is set up (its **capabilities**):

```sh
curl -fsS http://127.0.0.1:18080/api/capabilities | python3 -m json.tool
```

Expected: a block of settings. The ones to look at:

```
    "funds_enabled": false,
    "work_enabled": false,
    "work_block_reason": "spending-cap-unset",
    "settlement_enabled": false,
    "chain_id": 84532,
    "origin": "https://testpool.example.org",
    "api_origin": "https://testpool-api.example.org",
    "release_digest": "…",
    "pool_commit": "…your commit…",
    "custody": "0x…your pool wallet…",
    "token": "0x3366feee9bbe5b830df9e1fa743828732b13959a",
```

- `chain_id` and `token` show the network: `84532` and `0x3366…` on testnet,
  as here, or `8453` and `0x0c03…` on mainnet.
- `origin` and `api_origin` are your two addresses from Step 1, and
  `custody` is your pool wallet.
- `pool_commit` is the commit from Step 4, and `release_digest` is a
  fingerprint of the release manifest from Step 6.
- `spending-cap-unset` is expected: the pool won't spend anything until you
  set a spending limit, which is Step 12.

## Step 11: check the public addresses

nginx started as soon as the API answered, so the pool is already on its
public addresses. These checks run on the server, but they go out to
Cloudflare and back in through the public addresses, just as a visitor's
would:

```sh
. /root/openpool-deploy.env
curl -s -o /dev/null -w '%{http_code} website\n' https://$POOL_HOST/
curl -s https://$API_HOST/api/capabilities; echo
curl -s -o /dev/null -w '%{http_code} wrong worker token\n' -H 'Authorization: Bearer invalid' -H 'X-InnoPool-Version: 2.0' \
  https://$API_HOST/api/work-requests/00000000-0000-0000-0000-000000000000
curl -s -o /dev/null -w '%{http_code} direct, not via Cloudflare\n' --max-time 5 \
  --resolve $API_HOST:443:127.0.0.1 -k https://$API_HOST/api/capabilities
```

Expected:

```
200 website
{"api_version":"2.0", … "chain_id":84532, … }   (8453 on mainnet)
401 wrong worker token
000 direct, not via Cloudflare
```

- `200`: the website loads.
- The second line is the same summary as in Step 10, now over the internet.
- `401`: the API turned away a made-up worker login, which is right. A `403`
  here means Cloudflare blocked it first: check the Configuration Rule in
  Step 7, Part 2.
- `000`: nginx dropped a connection that didn't come through Cloudflare.

Common problems:

| You see | Meaning |
|---|---|
| `521` or `522` | Cloudflare can't reach nginx: check `pool-compose ps nginx` says `Up`, and that nothing else blocks port 443. |
| `525` or `526` | Cloudflare doesn't accept the certificate: check Step 7, Part 3, and that the mode is Full (strict) with an **origin** certificate. |
| `502` | nginx is up but the API isn't: `pool-compose ps api` and `pool-compose logs api`. |
| `000` on the first three | The addresses don't exist yet; new DNS records can take a few minutes. |

Finally, open `https://testpool.example.org/` (your address) in your browser
to see the website.

You can also sign in to the operator page at
`https://testpool.example.org/operator` with the operator token from Step 6.

## Step 12: pause new work and set a spending limit

Two safety settings, both recorded in the database:

- **Pause new work.** While paused, the pool hands out no new benchmarks.
  The custody collector only records the pool wallet's opening balance while
  new work is paused, so until you do this, it waits (Step 13). It stays
  paused until launch.
- **Spending limit** (the "spending cap"). The pool pays two kinds of fee
  from its wallet: TIG's fee for each benchmark it submits, and Base gas for
  each transfer it sends. The limit sets the most it may spend on each, in
  any 24 hours and on any single attempt. Until a limit is set, the pool
  spends nothing at all.

The commands talk to the API on the server, using the operator token from
Step 6. (The operator page has buttons for both too; the commands make the
result easy to check.)

Amounts are written in the token's smallest unit: 1 TIG is
`1000000000000000000` (a 1 followed by 18 zeros), and so is 1 ETH. The
example limit is 1 TIG of fees and 0.0005 ETH of gas per day, at most
0.01 TIG and 0.00005 ETH per attempt. On testnet these are free test tokens,
so the exact numbers matter little; on mainnet, choose them as a budget.

Run the first two lines as root, in the same terminal as the two `curl`
commands. The token only exists in the terminal where it was read.

```sh
OPERATOR_TOKEN=$(grep '^OPENPOOL_OPERATOR_TOKEN=' /etc/openpool/runtime.env | cut -d= -f2)
echo "${#OPERATOR_TOKEN} characters"     # must say 64; 0 means it wasn't read (not root?)

curl -fsS -X POST http://127.0.0.1:18080/api/operator/controls/new-work \
  -H "Authorization: Bearer $OPERATOR_TOKEN" -H 'Content-Type: application/json' \
  -d '{"paused": true, "reason": "setup: new work stays paused until launch", "event_key": "setup-pause-1"}'; echo

curl -fsS -X POST http://127.0.0.1:18080/api/operator/spending-cap \
  -H "Authorization: Bearer $OPERATOR_TOKEN" -H 'Content-Type: application/json' \
  -d '{"window_seconds": 86400,
       "tig_fee_window_units": "1000000000000000000", "tig_fee_attempt_units": "10000000000000000",
       "native_fee_window_units": "500000000000000",  "native_fee_attempt_units": "50000000000000",
       "reason": "launch budget: 1 TIG fees and 0.0005 ETH gas per day", "event_key": "setup-cap-1"}'; echo
```

Each command prints back what it recorded: the first shows
`"after_value":true`, the second the limits you set.

A `401` error means the token was empty (see the `64` line above). A `403`
means a token was sent but it's the wrong one.

Each change carries an **event key** (`setup-pause-1`, `setup-cap-1`): a
name for that one change. Sending the same command again is harmless: the
pool recognises the key and replies with the original record, marked
`"replayed":true`. Reusing a key with different content is refused, which
stops a change being applied twice by accident. To change the limit later,
use a new key, such as `setup-cap-2`.

**Check.**

```sh
curl -fsS http://127.0.0.1:18080/api/capabilities | python3 -m json.tool | grep -E 'new_work_paused|work_block_reason'
```

Expected:

```
    "new_work_paused": true,
    "work_block_reason": "operator-pause",
```

In Step 10 the reason was `spending-cap-unset`. Now that a limit exists, the
only thing holding work back is your pause.

## Step 13: check the collectors and the coordinator

Four of the pool's programs are **collectors**: each one watches something
outside the pool and writes what it sees into the database.

- **blocks** reads every new TIG block, from the TIG start height on.
  That's how the pool learns what happened to its benchmarks and what each
  member has earned.
- **reports** reads TIG's round reports, which the pool needs when it
  settles each round.
- **funding** watches the pool's prepaid fee balance at TIG. It prints
  nothing while things are fine.
- **custody** watches the pool wallet on Base, from the Base start
  height on, so every token that comes in or goes out is accounted for.
  **Its first reading records the wallet's opening balance**, once and for
  good. It only does that while new work is paused, so until Step 12 it kept
  waiting; once paused, it records the balance within a few seconds.

The fifth is the **coordinator**, which creates benchmarks, hands them to
members and submits them to TIG. Submissions are still switched off (that
happens at launch, in Step 17) and new work is paused, so it submits nothing.
It does look up the official program for each active challenge.

Your pool wallet is still empty (Step 1), so the opening balance is zero.
That's fine: funds you send it later are recorded on the operator page as the
operator's funding.

**Check.** Each one's latest messages look right:

```sh
for name in blocks custody coordinator; do
  echo "== $name"; pool-compose logs --no-log-prefix --tail 4 $name | cut -c1-160
done
```

| Program | What it should say |
|---|---|
| blocks | `database capture: {… "complete": true, … "height": …}`, with a height at or above your TIG start height. It shouldn't warn `missing block observations`. If TIG is stalled (it happens on testnet) it also warns `block collection is behind the configured freshness limit`; that clears by itself once TIG moves again |
| custody | `custody capture recorded: {… 'healthy': True, 'reason': 'reconciled'}`. The first one is the opening balance |
| coordinator | One `pinned … runtime 0.0.8 for c00…` line for each active challenge, for example `pinned vehicle_routing runtime 0.0.8 for c002`, then `coordinator progress: …` every 3 seconds. On testnet in November 2026 that was vehicle routing (`c002`), knapsack (`c003`) and energy arbitrage (`c008`); mainnet has more |

reports and funding print little or nothing at this stage.

Before Step 12, custody logs `custody evidence retained: Conflict` every few
seconds: that's it waiting for the pause. Afterwards it may still log
`custody evidence retained: FundsError` now and then, followed by
`custody capture recorded` a few seconds later. That's one read the collector
didn't trust, and it tried again. It is only a problem if the warning keeps
repeating with no `recorded` line in between. In that case, check that
`/etc/openpool/collector.env` says
`OPENPOOL_CUSTODY_RPC_URL=https://sepolia.base.org` on testnet, or
`https://mainnet.base.org` on mainnet.

**Now check the operator page.** Open `https://testpool.example.org/operator`
(your address), sign in with the operator token from Step 6 if you aren't
already, and reload it. Expect:

- **Wallet reconciliation** ready, with zero opening funds. If it isn't yet,
  give the custody collector a minute and reload.
- New work **paused**, and your spending limit shown.
- Block observation following TIG's newest block.
- Submission fee funding not ready yet. On testnet, its free credit is
  recorded in the next step; on mainnet, it is topped up in Step 16.

## Step 14: record testnet's free fee credit

> [!NOTE]
> **Testnet only.** On mainnet there is no free credit: skip to Step 15. The
> pool's fee balance is topped up with real TIG in Step 16.

TIG charges a small fee for each benchmark the pool submits. The fees come
out of a prepaid **fee balance** that TIG keeps for the pool wallet, and the
pool keeps its own record of that balance so it can check TIG's figure. On
testnet, TIG gives every new address a fee balance of **10 TIG** for free
([TIG's docs](https://docs.tig.foundation/deposits/make-topups)). The pool
wallet got it when you connected it to TIG's dashboard in Step 1. This step
writes it into the pool's records, so the two figures agree.

The credit can only be recorded **once**, and only while TIG still shows
exactly 10 TIG and no top-ups. So until it is recorded, **don't top up** the
fee balance on TIG's dashboard (the **Top-Up TIG** / **Burn Tokens**
buttons). Top-ups are made through the pool later.

> [!WARNING]
> **Part 2 needs TIG testnet to be running.** The pool only trusts a fee
> balance read from a TIG block less than 2 minutes old. Testnet sometimes
> stalls (it stood still at block 1389619 from 26 October until 18 November
> 2026), and while it does, the command in Part 2 refuses with `Funding
> observation incomplete; no starter credit initialized.` Nothing is lost by
> waiting: do Part 1, then Part 2 once testnet moves. To see whether it's
> moving, check that the age printed here is under a minute:
>
> ```sh
> curl -fsS https://testnet-api.tig.foundation/get-block | python3 -c 'import json,sys,time; d=json.load(sys.stdin)["block"]["details"]; print("block", d["height"], "age", round(time.time()-int(d["timestamp"])), "seconds")'
> ```

### Part 1: check TIG has the credit

TIG's public data should know the pool wallet and its 10 TIG:

```sh
. /root/openpool-deploy.env
B=$(curl -fsS https://testnet-api.tig.foundation/get-block | python3 -c 'import json,sys; print(json.load(sys.stdin)["block"]["id"])')
curl -fsS "https://testnet-api.tig.foundation/get-player-data?block_id=$B&player_id=$POOL_WALLET" | python3 -c '
import json,sys; d=json.load(sys.stdin); p=d["player"]
print("player:", "known" if p else "not known yet")
print("fee balance:", int(p["state"]["available_fee_balance"])/1e18 if p and p.get("state") else 0, "TIG")
print("top-ups:", len(d["topups"]))'
```

Expected:

```
player: known
fee balance: 10.0 TIG
top-ups: 0
```

Before the wallet is connected on the dashboard, TIG answers
`player: not known yet`, `fee balance: 0 TIG`. TIG doesn't say exactly when
the 10 TIG appears, and while testnet is stalled it may not show up until
testnet moves again. If it still says "not known yet", check that you
connected the pool wallet (not your own account) in Step 1, item 6, and
check again once testnet is running.

### Part 2: record the credit

This takes a fresh reading of the fee balance from TIG, saves it as
evidence, and records the 10 TIG in the pool's books as operator money for
fees. It doesn't create any wallet funds or member money. It changes records
only the tables' login may change, so it runs in a one-off container with
that login (from `owner.env`). The stack has a service for it, `testnet-credit`, which
`pool-compose up` never starts: it only runs when you ask for it. It takes
the wallet and your operator name from the settings file, and keeps its
evidence in its own volume, `openpool_spool-starter-credit`.

<!-- testnet-only -->
```sh
pool-compose run --rm testnet-credit
```

**Check.** It prints one line like this (with your wallet and longer IDs):

```
{"source": "tig-testnet-starter", "player_id": "0x7401…", "amount_units": "10000000000000000000", "capture_id": "…", "journal_id": "…", "custody_funds_created": false}
```

Running it again is safe and prints the same line. On the operator page,
**Submission fee funding** should then turn ready within a minute, with a
submission balance of 10 TIG.

If it prints `Funding observation incomplete`, testnet is stalled or TIG
didn't answer; check the block age above and try again later. If it stops
with `starter credit requires exactly 10 TIG and no top-up history`, Part 1
didn't show exactly `10.0 TIG` and `top-ups: 0`. If TIG doesn't know the
wallet yet, connect it as in Step 1, item 6, and try again later. If the fee
balance was topped up before the credit was recorded, don't try to fix that
by hand; ask before going further.

## Step 15: give the pool wallet ETH for gas

Every transaction the pool wallet sends on Base (paying a member's
withdrawal, topping up the fee balance at TIG) costs a little ETH as **gas**.
This step puts some ETH in the wallet and records it in the pool's books as
the operator's gas money (**Network fee funds** on the operator page). On
testnet it's free test ETH from a faucet; on mainnet it's real ETH from your
own account.

The pool doesn't record incoming ETH by itself. The custody collector only
notices that the wallet now holds more ETH than the books say, and shows
**Wallet reconciliation** as "Check required" until you record where it came
from. You do that on the operator page, once the transfer is **finalized**:
on both networks that takes about half an hour.

Send the ETH from **your own** MetaMask account, as a plain send. Faucets
often send through a program on the blockchain rather than straight from one
wallet to another, and the pool would then need extra details to verify it.
A plain send from your own account needs only its transaction hash. Don't
send it from a wallet registered as a member's: a transfer from a member
wallet counts as that member's money.

How much: the pool's gas use is tiny, and your spending limit from Step 12
allows 0.0005 ETH a day. A transfer on Base costs well under 0.00001 ETH, so
0.001 ETH lasts for hundreds of them.

1. **Get ETH into your own account** (Browser). **On mainnet**, buy a little
   ETH on Base, for example on an exchange that can send it to the Base
   network, and send it to your own MetaMask account. **On testnet**, use one
   of the Base Sepolia faucets listed in
   [Base's docs](https://docs.base.org/base-chain/tools/network-faucets), for
   example the [Coinbase Developer Platform
   faucet](https://portal.cdp.coinbase.com/onchain-tools/faucet) (needs a
   free Coinbase developer account). Ask for **Base Sepolia** ETH, to your
   own account's address, **not** the pool wallet. It pays 0.0001 ETH per
   claim (up to 1,000 claims a day), so claim about 11 times to get just
   over 0.001 ETH; the extra covers the fee for your own send in step 2.
   Some faucets (Alchemy, QuickNode, Chainstack) only pay addresses that
   already hold real ETH on Ethereum mainnet, and say so with a message like
   "you need at least 0.001 ETH on Ethereum Mainnet". The Coinbase faucet
   asks for a sign-in instead.
2. **Send it to the pool wallet** (MetaMask). On your network (Base or Base
   Sepolia), from your own account, send 0.001 ETH to the pool wallet
   address from Step 1. Leave everything else as MetaMask suggests.
3. **Copy the transaction hash.** In MetaMask open **Activity**, click the
   transfer and choose **View on block explorer**. The hash is the long code
   starting `0x` at the top of that page.
4. **Wait for it to be finalized**, about 30 minutes. In the meantime the
   operator page may show Wallet reconciliation as "Check required" with
   "custody balances, transactions or canonical history require
   reconciliation". That's expected: the wallet holds ETH the books don't
   know about yet.
5. **Record it** (operator page). Under **Wallet reconciliation**, click
   **Record native funding**, paste the transaction hash, leave the call path
   empty, and click **Verify receipt**. If it says the transfer is not
   finalized yet, wait ten minutes and try again. Recording the same
   transfer twice does no harm; it's only counted once.

**Check.** On the operator page, **Network fee funds** shows 0.001, and
Wallet reconciliation turns back to **Reconciled** within a minute or two.
On the server, the books and the latest wallet check should agree (this
looks inside the practice database; on production, use your provider's
tools):

```sh
docker exec openpool-db psql -U openpool -d openpool -Atc \
  "SELECT round(balance/1e18, 6) || ' ETH' FROM openpool.accounts WHERE id='operator:custody:NATIVE'"
docker exec openpool-db psql -U openpool -d openpool -Atc \
  "SELECT healthy, reason, round(actual_native/1e18, 6) AS wallet_eth, round(recorded_native/1e18, 6) AS ledger_eth
   FROM openpool.custody_checks WHERE actual_native IS NOT NULL ORDER BY id DESC LIMIT 1"
```

Expected (with your amount):

```
0.001000 ETH
t|reconciled|0.001000|0.001000
```

**On testnet: if the faucet paid the pool wallet directly.** That's fine, but the ETH
arrived through the faucet's program (the explorer lists it under
"Internal transactions"), so you need its **call path** as well as the
hash. The call path says where inside the transaction the payment sits. This
prints it (put the faucet transaction's hash in place of `PASTE_HASH`):

```sh
. /root/openpool-deploy.env
TX=PASTE_HASH
curl -fsS -H 'Content-Type: application/json' https://base-sepolia-rpc.publicnode.com \
  -d '{"jsonrpc":"2.0","id":1,"method":"trace_transaction","params":["'$TX'"]}' |
python3 -c '
import json,sys; w=sys.argv[1].lower(); found=0
for f in json.load(sys.stdin)["result"]:
  a=f["action"]
  if f.get("type")=="call" and a.get("callType")=="call" and a["to"].lower()==w and int(a["value"],16)>0:
    found=1; print("call path:", ".".join(map(str,f["traceAddress"])) or "(empty: direct transfer)",
      " ETH:", int(a["value"],16)/1e18, " failed" if f.get("error") else "")
if not found: print("no ETH sent to the pool wallet in this transaction")' $POOL_WALLET
```

It prints something like `call path: 0.0  ETH: 0.0001`. Record it as in
step 5, but type just the path part (here `0.0`; it's only numbers and dots)
into the call path box. Each faucet claim is its own transaction, so record
each hash.

## Step 16: open the pool to members' money

Before members' money comes in, make sure the database is backed up (by
your provider, or by you if you host it), and switch on the nightly
clean-up ([Backups and clean-up](#backups-and-clean-up)) and the health
check ([The health check](#the-health-check)).

Until now the pool has turned away anything to do with members' TIG. This
step switches on **member funds** (`funds_enabled` in `service.json`). After
it:

- a member who signs in on the website sees the pool wallet's address to
  deposit TIG to. A deposit sent from the member's own wallet is credited to
  them once it's finalized, about half an hour later;
- members can ask to withdraw. Nothing is sent until you approve it on the
  operator page;
- the operator page's **Prepare fee top-up** button works.

New work stays off, so no benchmarks start yet. That's the next step.

**On mainnet, first restart the server once.** Before opening the pool to
real money, reboot the server while new work is still paused, and run
Step 9's check again: every service should come back by itself, on the same
release, still paused. A pool that only works until its first reboot is
better found out now.

In `/etc/openpool/service.json`, change the line
`"funds_enabled": false,` to `"funds_enabled": true,`. The API reads
`service.json` when it starts, so restart it:

```sh
pool-compose restart api
```

**Check.** Give it a few seconds to start, then:

```sh
curl -fsS http://127.0.0.1:18080/api/capabilities | python3 -c '
import json,sys; d=json.load(sys.stdin)
print("funds_enabled:", d["funds_enabled"]); print("work_block_reason:", d["work_block_reason"])'
```

Expected:

```
funds_enabled: True
work_block_reason: operator-pause
```

`operator-pause` is right: you paused new work in Step 12.

Then in the browser, open your pool's main address and click **Connect
wallet** with **your own** MetaMask account (not the pool wallet). Under
**Member funds** you should see "Send TIG from your verified member wallet to
the pool address below", your pool wallet's address, and "Network: Chain
84532 · TIG contract: 0x3366…" on testnet, or "Chain 8453 · TIG contract:
0x0c03…" on mainnet.

To switch member funds off again, change the line back to `false` and
restart the API.

### On mainnet: fund the pool's fee balance

On testnet, the free credit from Step 14 already pays for submissions; skip
this part. On mainnet the pool's fee balance at TIG starts at zero, and the
pool submits nothing until it has some. It is paid from the **operator's
TIG** held in the pool wallet, through the pool, so that the pool's records
and TIG's agree.

**Part 1: send operator TIG to the pool wallet.** From **your own** MetaMask
account on Base (not the pool wallet, and not a wallet registered as a
member's), send some TIG to the pool wallet. TIG's own docs suggest starting
with 5 TIG; the example spending limit from Step 12 lets the pool spend up to
1 TIG of fees a day. If MetaMask doesn't list TIG, add it under **Tokens →
Import tokens** with the token contract
`0x0c03ce270b4826ec62e7dd007f0b716068639f7b`.

**Part 2: record it as operator money** (operator page). Once the transfer
is finalized, about half an hour later, it appears under **Wallet
reconciliation** for review. Choose **Operator funding**, note where it came
from (for example "sent from the operator's own wallet"), and click **Credit
funds**. The TIG now counts as operator money the pool may spend on fees.

**Part 3: the top-up** (operator page, then MetaMask, then the operator
page):

1. Under **Submission fee funding**, click **Prepare fee top-up**. Keep the
   suggested amount (TIG's minimum) or enter more, keep the suggested
   maximum network fee, and click **Prepare top-up**. The pool reserves the
   TIG and the network fee in its books, and shows the **manual fee top-up
   details**: the address to send to, the exact amount, and the transaction
   number (**nonce**) to use.
2. In MetaMask, switch to the pool wallet account and send exactly that
   amount of TIG to that address, with that nonce. MetaMask only lets you
   choose the nonce after you switch on **Settings → Advanced → Customize
   transaction nonce**.
3. Once it's finalized, click **Check transfer** next to the top-up on the
   operator page. The pool verifies the transfer and then waits for TIG to
   confirm the top-up; the funding collector picks that up by itself.

**Check.** On the operator page, **Submission fee funding** turns ready, and
shows the same balance for TIG and for the pool's ledger. If something
doesn't match, don't try to fix it by hand; ask before going further. The
[fee funding notes](original/PROTOCOL_FUNDING.md) explain each state.

## Step 17: switch on submissions and new work

This is the last switch before members can benchmark. It does two things:

- lets the **coordinator** submit benchmarks to TIG in the pool's name
  (`submissions_enabled`), with the TIG API key you put in `submission.env`
  in Step 6, and start new benchmarks (`new_work_enabled`), both in
  `coordinator.json`;
- lets the API hand out work to members' workers (`work_enabled` in
  `service.json`).

Even with these on, the pool waits until you click **Resume new work** on
the operator page: you paused it in Step 12. And after that, nothing happens
until a member's worker asks for work. Only then does the pool reserve a
benchmark and pay its submission fee from the fee balance (your free 10 TIG).

Make these three changes:

| File | Line now | Change it to |
|---|---|---|
| `/etc/openpool/service.json` | `"work_enabled": false,` | `"work_enabled": true,` |
| `/etc/openpool/coordinator.json` | `"submissions_enabled": false,` | `"submissions_enabled": true,` |
| | `"new_work_enabled": false,` | `"new_work_enabled": true,` |

The API and the coordinator read their files when they start, so restart
both:

```sh
pool-compose restart api coordinator
```

If one of them refuses to start, its log names what's missing. For example,
the coordinator stops with "enabled submissions require OPENPOOL_TIG_API_KEY"
when `submission.env` (Step 6, Part 1) is missing or has no key in it.

**Check.** Both are running, and the coordinator is going round its loop:

```sh
pool-compose ps api coordinator --format '{{.Service}}: {{.Status}}'
pool-compose logs --no-log-prefix --tail 2 coordinator
```

Expected: both `Up`, then lines like

```
2026-11-19 15:38:25,275 INFO coordinator progress: {"submitted": null, "reserved": null, "reconciliation": {"completed": [], "held": []}}
```

`null` is right: no member has asked for work yet.

Now open the operator page and click **Resume new work**. Then:

```sh
curl -fsS http://127.0.0.1:18080/api/capabilities | python3 -c '
import json,sys; d=json.load(sys.stdin)
print("work_enabled:", d["work_enabled"]); print("work_block_reason:", d["work_block_reason"])'
```

Expected:

```
work_enabled: True
work_block_reason: None
```

If `work_block_reason` names something else, that's what's holding work
back: `operator-pause` (new work is still paused), `spending-cap-unset` or
`spending-cap` (the Step 12 limit is missing or used up for now),
`custody-reconciliation` (Wallet reconciliation on the operator page isn't
Reconciled; for example, ETH that hasn't been recorded as in Step 15) or
`protocol-fee-reconciliation` (the fee balance seen at TIG doesn't match the
books, or the funding collector's last reading is more than two minutes old).

**Pause new work** on the operator page stops new benchmarks at any time,
without undoing any of this.

**On mainnet, start small.** Open the pool to a few members you know first,
and watch one complete cycle of real money before inviting more: a deposit,
benchmarks submitted and rewarded, the round settled, and a withdrawal paid
out. Some of these steps are still done by hand, for example claiming TIG's
rewards and recording them; the [roadmap](original/ROADMAP.md) lists them.

## Looking after the stack

The everyday commands, all run as root:

| To | Run |
|---|---|
| See every service and its state | `pool-compose ps -a` |
| Read a service's latest messages | `pool-compose logs --tail 50 api` (any service name) |
| Follow its messages as they come | `pool-compose logs -f blocks` (stop with Ctrl-C) |
| Restart one service, for example after changing its settings file | `pool-compose restart api` |
| Stop the whole pool | `pool-compose stop` |
| Start it again, in order | `pool-compose up -d` |
| Write the settings files again after changing `/root/openpool-deploy.env` | `pool-compose setup`, then restart the services it changed. If it wrote anything under `nginx/` (it refreshes Cloudflare's address list every time), also `pool-compose restart nginx` |
| Replace the certificate, for example before it expires | Put the new files in `/etc/openpool/tls/` as in Step 7, run `pool-compose setup --check`, then `pool-compose restart nginx` |
| Check every settings file and the certificate | `pool-compose setup --check` |

A service you stop yourself stays stopped, even across a server restart,
until you start it again. `pool-compose down` also removes the containers;
that loses nothing, because everything that lasts is in your settings
folders and the volumes, and `pool-compose up -d` makes new containers. The
start heights in the settings file must stay as they are: the collectors
refuse to start with different ones.

> [!WARNING]
> **The volumes hold the pool's records: every spool, and on testnet the
> practice database (`openpool-practice-db`).** Docker Compose can't delete
> them, because you created them yourself, but Docker's own commands can:
>
> - `docker volume rm` with an `openpool_…` name, or `openpool-practice-db`;
> - Docker's clean-up commands for unused volumes, such as
>   `docker volume prune --all` or `docker system prune --all --volumes`,
>   at any moment the pool's containers have been removed (for example
>   after `pool-compose down`).
>
> Never run any of these on the pool's server. Docker refuses to delete a
> volume while a container, even a stopped one, still uses it. `docker volume
> ls` lists the volumes. Volumes are not backups either: they are on the
> same disk as everything else.

## Backups and clean-up

**The pool takes no backups of its own.** Its records live in the database,
and backing that up is the database's job:

- **With a database provider** (for example TigerData), the provider keeps
  the backups. Check what your plan includes: how often, how long they are
  kept, and how a restore works.
- **If you host the database yourself, back it up yourself**, to a second
  machine in another place, and practise restoring it. The pool can't do
  this for you.
- **The practice database** on testnet has no backups. Losing it loses the
  testnet pool, which only matters for practice.

Keep a safe copy of the server's settings too: `/root/openpool-deploy.env`
and the `/etc/openpool` folder. A new server needs both (see
[If the pool's server is lost](#if-the-pools-server-is-lost)).

**What the pool does every night is clear away old evidence.** The pool
keeps a raw copy of everything it reads from TIG and Base, and that is what
fills the disk. The nightly job deletes what is old and no longer needed,
under the pool's retention rules: raw blocks are kept for four rounds,
wallet and fee captures for 30 days, and nothing is deleted that a round not
settled yet still needs. The pool's permanent
records (balances, the ledger, credit, benchmarks, collateral, settlements)
are never touched.

### Switch the clean-up on

Setup has already installed the job's two files (Step 6). Switch the timer
on, and run the job once now to see it work:

```sh
systemctl enable --now openpool-nightly.timer
pool-compose nightly
```

It runs at about 03:30 UTC every night from now on. Its output ends with the
clean-up's record, a line of text in braces. Its `backup_proof` part says
`"kind": "none"`: the pool relied on no backup of its own.

**Check.** The timer shows when it runs next:

```sh
systemctl list-timers openpool-nightly.timer --no-pager
```

Each morning, `systemctl status openpool-nightly.service` shows how last
night went.

The job and an upgrade never run at the same time: whichever starts second
waits (an upgrade) or stops and tries again the next night (the job).

### If the pool's server is lost

1. **Make sure the old server can't come back on its own.** If it might,
   change the database's passwords (with a provider, at the provider) so it
   can't write any more.
2. **Set up a new server** from this guide, with the same settings file and
   the same `/etc/openpool` files (from your safe copy), up to Step 8. The
   settings file keeps its `TIG_START_HEIGHT` and `BASE_START_HEIGHT` lines:
   **never change them.**
3. **The database:**
   - With a provider, or a database on another machine that is still fine,
     point `database-dsn` at it as before.
   - If the database was on the lost server, restore your own latest backup
     into a new database first, and point `database-dsn` at that. Without a
     backup, the pool's records are gone.
4. **Start the pool with `pool-compose up -d`,** not with Step 9's command,
   and **without** the `FIRST_START` line: the database already holds the
   pool's records. Step 9's command would work out new start heights,
   because the new server's volumes are empty, and the collectors refuse to
   start with heights different from the ones the database recorded. Keep
   new work paused.
5. **Before resuming, compare the books with the blockchain,** if the
   database was restored from a backup: deposits, payouts and fee top-ups
   since that backup are missing from it. Check the operator page's Wallet
   reconciliation and Submission fee funding, and record anything that
   happened since the backup; ask before going further if something doesn't
   match.
6. **Point Cloudflare at the new server** (Step 7) and switch the nightly job
   and the health check back on
   ([Switch the clean-up on](#switch-the-clean-up-on),
   [The health check](#switch-it-on)).

## The health check

Every five minutes the pool checks itself and writes the result to
`/var/lib/openpool/health/status.json` on the server. It checks:

- **free disk** where Docker keeps the pool's volumes;
- **the services**: every long-running service is up, and `api` is healthy;
- **the blocks**: the collector has seen a TIG block in the last three
  minutes, no round is held back for missing blocks, and no two recordings
  of a block conflict;
- **the spending cap**: one is set, and neither window is more than 90% used;
- **the ledger**: its audit finds nothing;
- **the certificate**: it is there, and has more than 60 days left.

It also records whether new work is paused (not a problem in itself).

**The disk guard.** If free space drops below the reserve (25 GiB unless the
settings file says otherwise, with a line such as `HEALTH_DISK_RESERVE_GB=40`,
a whole number of GiB; 1 GiB is about 1.07 GB),
the check stops the `blocks` and `reports` collectors, so the database keeps
the last of the space. They stay stopped: add disk, then start them again with
`pool-compose up -d`.

It sends nothing anywhere: no email, no chat message. Someone has to look.

### Switch it on

Setup has already installed its two files (Step 6). Switch the timer on, and
run the check once now:

```sh
systemctl enable --now openpool-health.timer
pool-compose health
```

It prints the record, a line of text in braces. Its `issues` part lists
anything that needs attention; `[]` means none. On a new pool, expect
`no spending cap is recorded` until Step 12, and
`protocol observation is more than three minutes behind` until the blocks
collector has recorded its first new TIG block (TIG makes one about every
minute; on testnet, when TIG's testnet is paused, none come).

**Check.** The record on disk, and the timer:

```sh
python3 -m json.tool /var/lib/openpool/health/status.json
systemctl list-timers openpool-health.timer --no-pager
```

**Reading it later.** `systemctl status openpool-health.service` shows
whether the last check found issues (it shows as failed when it did), and
the record says which. If the database didn't answer, it says
`database health check failed`; if the check couldn't run at all (Docker
didn't answer), `health check could not run`.

## Step 18: upgrade to a new release

A **release** is a pair of tags, one in the pool repository and one in the
worker repository, naming two exact commits that were tested together.
Upgrading means building the new release's images, pointing your settings
file at the new release, running setup, and starting the stack again. Setup
writes the new release manifest and points the settings files at the new
release; the start runs the new release's migrations, permissions and
website files on the way, like the first start. Nothing is deleted: the old
images and release folder stay where they are, and a copy of your settings
is kept, so going back is a few commands.

The commands below use placeholders such as `<new pool tag>`; put in the
new release's values.

### Part 1: prepare (the running pool isn't touched)

First choose the release to move to. Add these two lines, with the new tags,
to `/root/openpool-upgrade.env` (a new file the rest of this step reads):

```text
NEW_POOL_TAG=<new pool tag>
NEW_WORKER_TAG=<new worker tag>
```

Then download the new pool tag. The commands add two more lines to the same
file: `OLD_COMMIT`, the release you run now (from
`/root/openpool-deploy.env`), and `NEW_COMMIT`, the commit the new pool tag
names:

```sh
chmod 0600 /root/openpool-upgrade.env
. /root/openpool-deploy.env
. /root/openpool-upgrade.env
git -C /opt/openpool/src/pool fetch --quiet --tags origin
echo "OLD_COMMIT=$POOL_COMMIT" >> /root/openpool-upgrade.env
echo "NEW_COMMIT=$(git -C /opt/openpool/src/pool rev-list -n1 "$NEW_POOL_TAG")" >> /root/openpool-upgrade.env
cat /root/openpool-upgrade.env
```

It prints the four lines of the file. `NEW_COMMIT` must match the commit
published with the release; if it differs, stop and ask. (Setup checks the
worker tag in Part 3.)

Now unpack the new release and build its image, as in Step 4. The pool
keeps running on the old one meanwhile:

```sh
. /root/openpool-upgrade.env
P=/opt/openpool/src/pool
REL=/opt/openpool/releases/$NEW_COMMIT
install -d -m 0755 "$REL"
git -C $P archive "$NEW_POOL_TAG" | tar -x -C "$REL"
git -C $P archive "$NEW_POOL_TAG" | docker build --build-arg POOL_COMMIT="$NEW_COMMIT" -t "openpool:$NEW_COMMIT" -
docker run --rm "openpool:$NEW_COMMIT" cat BUILD_COMMIT
```

The last line prints the new commit.

**Does the new release change the database?** Check this before switching
over, because it decides whether you can go back afterwards. The command
lists the migrations the new release adds:

```sh
. /root/openpool-upgrade.env
R=/opt/openpool/releases
comm -13 <(ls $R/$OLD_COMMIT/openpool/migrations) <(ls $R/$NEW_COMMIT/openpool/migrations)
```

If it prints nothing, the new release adds no migrations, and
[going back](#going-back) works at any time. If it prints file names, then
once the stack has started on the new release, the database has tables the
old release doesn't know, and the old release's `init` refuses to start the
pool on it. So going back is only possible before Part 3.

> [!NOTE]
> **A database with a separate login for the tables (`owner-dsn`).** If
> the check above prints file names, a new migration may add a table that
> only the tables' login can use, and the pool's programs are refused access
> to it (`permission denied for table …`). Then, in Part 3, start only `init`
> first (`pool-compose up -d init`), apply the new release's
> `deploy/templates/grant-runtime-observer-privileges.sql` to the database as
> the tables' login, with your provider's tools, and only then run
> `pool-compose up -d`. Applying the file again does no harm. With one login
> for everything, as the practice database has, there is nothing to do.

### Part 2: keep a copy of the current setup

This copies your settings file, the whole settings folder and the stack's
command into `/root/openpool-rollback-<old commit>/`, so going back puts
every file back exactly as it is now:

```sh
. /root/openpool-upgrade.env
B=/root/openpool-rollback-$OLD_COMMIT
install -d -m 0700 $B
cp -a /root/openpool-deploy.env /etc/openpool /usr/local/sbin/pool-compose $B/
ls $B
```

It lists `openpool-deploy.env`, `openpool` and `pool-compose`.

### Part 3: switch over

First point your settings file at the new release. In
`/root/openpool-deploy.env`, change these three lines, using the values in
`/root/openpool-upgrade.env` (Part 1):

| Line now | Change it to |
|---|---|
| `POOL_TAG=<old pool tag>` | `POOL_TAG=` followed by the new pool tag (`NEW_POOL_TAG`) |
| `WORKER_TAG=<old worker tag>` | `WORKER_TAG=` followed by the new worker tag (`NEW_WORKER_TAG`) |
| `POOL_COMMIT=<old commit>` | `POOL_COMMIT=` followed by the new commit (`NEW_COMMIT`) |

`POOL_COMMIT` is what makes `pool-compose` use the new release's stack file
and images. Then:

1. install the new release's `pool-compose`;
2. run setup: it builds the new release manifest from the new tags, points
   `service.json` at the new release, and rewrites nginx's settings from the
   new release's template. Your switches, operator token and certificate
   stay as they are;
3. run setup's check;
4. start the stack. Docker Compose replaces every pool container with one
   from the new images; `init` applies the new release's migrations, and
   `web-assets` adds its website files, keeping the old ones. The pool is
   unavailable for the half-minute or so this takes;
5. restart nginx, so it reads the settings setup has just rewritten. Docker
   Compose doesn't restart it for changed settings files by itself.

Each runs only if the one before it worked:

```sh
. /root/openpool-upgrade.env
install -m 0700 /opt/openpool/releases/$NEW_COMMIT/deploy/compose/pool-compose /usr/local/sbin/pool-compose && \
  pool-compose setup && pool-compose setup --check && pool-compose up -d && pool-compose restart nginx
```

Setup prints `wrote` for each file that changed, for example
`release-manifest.json` and `service.json`, and `unchanged` (or `kept`, for
the certificate's key) for the rest. The first five lines are about the
files in `/etc/systemd/system/`: `unchanged`, unless the new release changed
the pool's processor and memory budget (which then applies to the running
pool at once), or the nightly job's or the health check's files.

If the nightly clean-up happens to be running, `pool-compose up` says
`waiting for the nightly clean-up to finish...` and starts as soon as it
has: an upgrade's database changes and the clean-up never run at the same
time.
**Coming from a release without the health check?** Setup has just
installed its two files; switch its timer on once, as in
[The health check](#switch-it-on):
`systemctl enable --now openpool-health.timer`.

**Coming from a release that took its own database copies?** The pool no
longer makes or reads them. The old copies stay in `/var/lib/openpool/backups`
(or the folder `BACKUP_DIR` named) until you remove them: move them somewhere
safe if you want to keep them, otherwise delete the folder. Also delete any
`BACKUP_DESTINATION`, `BACKUP_DIR`, `BACKUP_KEEP` and `BACKUP_MIN_FREE_GB`
lines from `/root/openpool-deploy.env`; nothing reads them now.

If setup or its check stops, nothing has been restarted: the pool still runs
the old release. Correct what it names and run the block again, or
[go back](#going-back).

**Check.** Every service is in the same state as in Step 9, the one-off
jobs ran for the new release, and members' computers see the new release:

```sh
pool-compose ps -a --format '{{.Service}}: {{.Status}}' | sort -t: -k1,1
pool-compose logs --no-log-prefix init web-assets
curl -fsS http://127.0.0.1:18080/api/capabilities | python3 -c 'import json,sys; print("pool_commit:", json.load(sys.stdin)["pool_commit"])'
curl -fsS http://127.0.0.1:18080/api/release | python3 -c '
import json,sys; d=json.load(sys.stdin)
print("pool:  ", d["pool"]["repository"], d["pool"]["tag"]); print("worker:", d["worker"]["repository"], d["worker"]["tag"])'
```

Expected: the same list of services as in Step 9, the jobs' lines (the
website files say `already in place` if the release didn't change them),
then the new commit and the new tags.

Then the same check a member's installer does: download the installer from
your pool's public address, as a member would from the Join page, and let it
check the pool. It confirms the addresses, the release fingerprint and that
the downloaded file is the one the manifest names:

```sh
. /root/openpool-deploy.env
D=$(mktemp -d) && cd $D
curl -fsS -o install_worker_v2.py https://$API_HOST/api/install-worker
python3 -c 'import importlib.util,sys; s=importlib.util.spec_from_file_location("i","install_worker_v2.py"); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); print("installer accepts the pool:", m.release_from_pool(sys.argv[1])["worker"]["tag"])' https://$API_HOST
cd; rm -rf $D
```

Expected: `installer accepts the pool:` followed by the new worker tag.

> [!NOTE]
> **Until the worker release that calls `/api/...` is published, this check
> fails** with `HTTP Error 404`. The pool now serves its API at `/api/...`,
> and worker releases up to `mainnet-community-pool-worker-20261120` still
> call `/api/v2/...`. Members can't install or run the worker until the
> paired worker release is updated.

Finally, open the operator page: block observation, Wallet reconciliation
and Submission fee funding should look as they did before the upgrade. For a
minute or two after the switch, new work may be held with the reason
`custody-reconciliation` while the custody collector catches up; it clears by
itself.

### Going back

If something is wrong, this puts back the copies from Part 2 and starts the
stack again on the old images, which are still on the server. The new
release folder and images stay on disk; they do no harm. A switch you
changed after Part 2 goes back to how it was then.

**Only run this if the check in Part 1 printed nothing.** If it printed
migration names, the old release's `init` would stop with `database has
migrations unknown to this release`, and the rest of the pool waits for it,
so the pool would stay down. Leave the new release running and ask before
going further instead.

```sh
. /root/openpool-upgrade.env
B=/root/openpool-rollback-$OLD_COMMIT
cp -a $B/openpool-deploy.env /root/
cp -a $B/pool-compose /usr/local/sbin/
cp -a $B/openpool/. /etc/openpool/
pool-compose up -d
pool-compose restart nginx
```

**Going back to a release without the health check** puts back a
`pool-compose` that has no `health` command, so the health timer would fail
every five minutes and `status.json` would keep its last record. Switch the
timer off too:

```sh
systemctl disable --now openpool-health.timer
```

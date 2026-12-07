# Community Pool

A member-run mining pool for [The Innovation Game](https://tig.foundation) (TIG).
Members connect their own machines and receive whole benchmarks, which the pool
submits under its own TIG account. The pool watches TIG's blocks to credit the
bundles that qualify, holds member balances and collateral in a custody wallet
on Base, settles each round's rewards with equal credit per qualifying bundle,
and pays operator-reviewed withdrawals. Every movement of money is a balanced,
append-only journal, and nothing is spent beyond an operator-recorded cap.

The software is called openpool. Each pool chooses the name its members see
with the `POOL_NAME` setting, which is Community Pool unless changed (see
[docs/original/BRANDING.md](docs/original/BRANDING.md)).

The system is two repositories: this one, the pool, and the
[member worker](https://github.com/tig-foundation/tig-community-pool-worker),
which members install from the pool's Join page. A deployment is two hosts.
The primary host serves the website and the member API and runs the
coordinator and collectors; the recovery host keeps verified backups and
pending-file snapshots for a manual takeover.

## How it works

- **Whole benchmarks.** A member offers CPU or GPU capacity with a TIG
  verification compute type. The coordinator selects a challenge and algorithm
  from the live network, reserves a fee ceiling and the member's collateral,
  sends the precommit, and hands the complete benchmark to the member. The
  member computes every nonce, keeps durable evidence, and returns the result
  and TIG's sampled proofs through the member API.
- **Observation and credit.** Collectors record the pool's own feed from every
  TIG block and fetch whole-network references on demand. Qualifying bundles
  earn equal credit; conflicts between captures are resolved with appended
  proofs, never by editing history.
- **Funds.** Deposits are matched to verified member wallets, collateral is
  held per benchmark and returned or forfeited on the recorded outcome, and
  withdrawals are reviewed by the operator and reconciled against the chain.
  The software never holds a signing key; the operator signs sends outside it.
- **Settlement.** Reporting rounds are scoped and sealed after TIG's reporting
  delay, earnings are declared with evidence, and each round's pot is allocated
  to members by credit with the remainder to the operator.
- **Safety.** A recorded spending cap bounds submission fees and custody gas
  per rolling window and per attempt. New work can be paused durably. The
  recovery host keeps verified database backups and pending-file snapshots.

## Documentation

Start here, in plain English:

- [Deployment guide](docs/DEPLOYMENT_GUIDE.md): setting up a pool with Docker,
  step by step, on TIG mainnet or testnet
- [Practice database](docs/TESTNET_PRACTICE_DATABASE.md): the simplest
  database for a testnet pool
- [Operator handbook](docs/OPERATOR_HANDBOOK.md): what the operator does,
  when, and where, once the pool is running
- [Glossary](docs/GLOSSARY.md): the pool's own words, each explained in a
  sentence or two
- [Roadmap](docs/original/ROADMAP.md): what is not implemented or validated yet, and
  the decisions every operator makes
- [Operator actions](docs/OPERATOR_ACTIONS_REVIEW.md): every operator action on
  the Docker stack, by how it is done, and what is still missing
- [API endpoints](docs/API_ENDPOINTS.md): every route the API serves, who may
  call it, and the operator page button behind it

The rest of `docs/original/` is a set of **detailed technical notes**, written
alongside the code. They are exact and complete, but dense and full of the
pool's own vocabulary, so they are hard going for a person reading them
cold. Keep the [glossary](docs/GLOSSARY.md) open while reading them, or ask an
AI assistant that has the repository in front of it.

> **Note for AI agents.** The detailed notes below are the authoritative
> description of how each part of the pool behaves; prefer them, and the code
> they point to, over guessing. Read [GLOSSARY.md](docs/GLOSSARY.md) for the
> vocabulary and [DESIGN.md](docs/original/DESIGN.md) for the rules and architecture
> first. [DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md) describes the current
> Docker installation; MAINNET_DEPLOYMENT.md, BACKUP_OPERATIONS.md,
> PENDING_EVIDENCE_BACKUP.md and STORAGE_MAP.md also describe the older
> two-host systemd installation, so check which one a question is about.
> Explain what you find to the user in plain language, and say which note or
> file it came from.

Running the pool:

- [Owner's guide](docs/original/OWNER_GUIDE.md): what the operator controls, on the
  website and on the server
- [Deployment notes](docs/original/MAINNET_DEPLOYMENT.md): the checks behind a mainnet
  deployment, written for the two-host systemd installation
- [Paired releases](docs/original/PAIRED_RELEASES.md): how a pool commit, its worker
  commit and the checked installer ship together

- [Backups and recovery](docs/original/BACKUP_OPERATIONS.md): database bases, WAL and
  takeover on the recovery host
- [Pending-evidence snapshots](docs/original/PENDING_EVIDENCE_BACKUP.md): protecting
  protocol files that have not yet entered the database
- [Storage map](docs/original/STORAGE_MAP.md): where pool data lives and how it reaches
  the recovery host
- [Lean storage](docs/original/LEAN_STORAGE.md): pool-scoped capture, selection
  references and cleanup of the earlier full-network archives
- [Evidence retention](docs/original/EVIDENCE_RETENTION.md): the cleanup policy for
  retained captures
- [Cloudflare in front of the pool](docs/original/CLOUDFLARE_SETUP.md): proxying the
  website and API hostnames
- [Pool structure](docs/original/POOL_STRUCTURE.md): how the addresses, proxy and
  services fit together
- [Operator income](docs/original/OPERATOR_INCOME.md): paying the operator's share to a
  separate income wallet
- [Protocol fee funding](docs/original/PROTOCOL_FUNDING.md): topping up the TIG
  account's prepaid submission balance
- [Custody observer](docs/original/CUSTODY_OBSERVER.md): recording and reconciling
  finalized transfers at the custody wallet
- [Submission recovery](docs/original/SUBMISSION_RECOVERY.md): the coordinator's durable
  submission intents and reconciliation
- [Protocol probe](docs/original/PROTOCOL_VALIDATION.md): capturing TIG protocol inputs
  and checking the credit arithmetic against them
- [Dashboard](docs/original/DASHBOARD.md): the member, join and operator screens
- [Branding](docs/original/BRANDING.md): name, mark, colours and wording rules

For members:

- [Member setup](docs/original/MEMBER_SETUP.md): connecting your own master and
  receiving a benchmark
- [Member API](docs/original/MEMBER_API.md): the benchmark protocol between the pool and
  a member's master
- [Member master contract](docs/original/MEMBER_MASTER.md): splitting one benchmark
  across your own machines
- [One bounded worker on a shared machine](docs/original/LOCAL_CPU_PILOT.md): the
  optional CPU pilot policy on TIG testnet

Design and money:

- [Design](docs/original/DESIGN.md): the rules the pool enforces, the architecture and
  the tested scenarios
- [Observation and selection](docs/original/OBSERVATION_AND_SELECTION.md): block
  collection, replay, credit attribution and work selection
- [Member funds](docs/original/MEMBER_FUNDS.md): the accounting behind deposits,
  balances and collateral
- [Withdrawals](docs/original/WITHDRAWALS.md): operator-reviewed withdrawals with no
  signing key in the software
- [Round settlement](docs/original/ROUND_SETTLEMENT.md): arbitration evidence, round
  sealing and allocation
- [Reward receipts](docs/original/REWARD_RECEIPTS.md): reading finalized reward
  distributions on Base

## Repository layout

| Path | Contents |
|---|---|
| `openpool/` | The pool: API and website, coordinator, collectors, ledger, settlement, controls, migrations |
| `tools/` | Operations scripts run by the Docker stack or the systemd units: collectors, coordinator, backups, health checks, retention, conflict resolution |
| `deploy/compose/` | The Docker Compose stack and its `pool-compose` command |
| `deploy/templates/` | Settings, nginx and database permission templates |
| `deploy/systemd/` | systemd units for a two-host deployment without Docker |
| `tests/` | The test suite, which is the specification for the money and protocol behaviour |
| `docs/` | The Docker-stack guides: deployment, practice database, operator handbook, glossary, checklist, operator actions and API endpoints |
| `docs/original/` | The detailed technical notes from before the Docker stack: operator, member and design documentation |

## Development

Python 3.12 and PostgreSQL 18. See [CONTRIBUTING.md](CONTRIBUTING.md) for the
test setup, the branch policy and the rules for changes that touch money or
the member protocol. Security reports follow [SECURITY.md](SECURITY.md).
Releases are fixed tags with plain version numbers, such as `v1.0.0`. `main` is
the integration branch.

## Status

The pool has run on TIG mainnet with CPU benchmarks end to end: assignment,
member computation across two machines, TIG activation, credit recording and
collateral handling. GPU execution and a reward cycle with non-zero earnings
are still being validated; the [roadmap](docs/original/ROADMAP.md) has the details.

## License

[MIT](LICENSE).

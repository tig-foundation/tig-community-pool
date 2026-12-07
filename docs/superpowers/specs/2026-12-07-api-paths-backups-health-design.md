# API paths without `v2`, no pool backups, a Docker health check

Approved by the owner on 7 December 2026. Build in this order, then test the
whole stack on a fresh VM with the testnet practice database, following
docs/DEPLOYMENT_GUIDE.md.

## Why

- **`v2` in the paths:** it's left over from the "pool v2" name. The protocol
  version already travels in the `X-InnoPool-Version` header, so the path adds
  nothing.
- **No pool backups:** pools will normally use a hosted database provider
  (for example TigerData) that keeps its own backups. Operators who host the
  database themselves are told to back it up themselves. Settings backups may
  come later and are out of scope.
- **The health check:** the existing `tools/health_check.py` only works on the
  old systemd install. The Docker stack has no health check at all.

## Approaches

- **Paths:** the owner chose an immediate switch with no `/api/v2` alias.
  Workers can't connect until the paired worker release is updated, which is
  accepted. The rejected alternative was a temporary alias.
- **Backups:** the owner chose removing them entirely. The rejected options
  were a backup on/off setting, and keeping backups while waiting a safety
  margin before the clean-up.
- **Health check:** it runs on the host, as `pool-compose health` on a systemd
  timer, with the database checks in a throwaway pool container. Rejected: a
  long-running container with the Docker socket, which is root-equivalent;
  and an in-container-only check, which can't see container states or stop
  collectors.

## Part 1: `/api/v2` becomes `/api`

Changes:

- every route in `openpool/api.py`;
- `openpool/web/app.js` (the `api()` helper) and `openpool/web/index.html`
  (the worker instructions);
- `deploy/templates/nginx.conf.example` (`location /api/`);
- the compose api healthcheck;
- the URLs handed to workers (`openpool/releases.py` installer URL,
  `openpool/submissions.py` artifact URL);
- tests;
- docs in `docs/` and `docs/original/`.

Unchanged, because the worker owns them: the `X-InnoPool-Version` header, the
`api_version: "2.0"` value and the installer file name `install_worker_v2.py`.
The worker's own paths (`worker_v2`) are updated later, in the worker repo.

## Part 2: the pool takes no backups

Removed:

- the compose `backup` and `restore` services;
- `tools/backup_database.sh` and `tools/restore_database.sh`;
- the off-server rsync and the `BACKUP_*` settings in `pool-compose`;
- the guide's backup and restore sections.

The guide gets a short note in their place: "if you host the database
yourself, back it up yourself."

Retention keeps running nightly through `pool-compose nightly` and
`openpool-nightly.timer`, without a backup proof. The evidence counts as
covered up to "now", so floors advance as the policy allows (at most 4
rounds). `retention_runs.backup_proof` (NOT NULL jsonb) records
`{"kind": "none", "covered_until": <now>}`.

`tools/retain_evidence.py --backup-proof` stays optional, for the old two-host
install. Without it the run uses the no-backup record.

`compact_evidence.py` pruning follows the same rule (builder's call:
`--backup-proof` becomes optional there too).

Out of scope (owner may revisit): the two-host systemd backup tooling
(`backup.py`, `pending_evidence.py`, `config_backup.py`, `restore_backup.py`,
`verify_evidence.py`, `backup_health.py`, `recovery_health.py`, the WAL,
base-backup and pending-evidence units, and their tests).

## Part 3: `pool-compose health`

It runs every 5 minutes from a new `openpool-health.timer`. Checks:

- free disk on the Docker data filesystem;
- every long-running pool container running, and `api` healthy;
- the database:
  - block observation fresh (within 3 minutes);
  - no held rounds, no current round over the missing-block tolerance, no
    conflicting heights;
  - a spending cap set, and neither window more than 90% committed;
  - the ledger audit clean;
  - whether new work is paused (recorded, not an issue);
- the origin certificate's expiry (an issue under 60 days).

The database part runs in a throwaway container from the pool image, with
the programs' login (`collector.env`). The pure rules (`block_issues`,
`spending_issues`) are reused from the current tool.

**Disk guard:** below the reserve (`HEALTH_DISK_RESERVE_GB` in the deploy
settings, default 25), it stops the `blocks` and `reports` collectors and
records an issue.

**Output:** `/var/lib/openpool/health/status.json`, written atomically, plus
the JSON printed to the journal. The exit status is non-zero when there are
issues, so the systemd unit shows as failed. No external notifications.

The old `tools/health_check.py` stays for the two-host install.

## Left to the builder

- exact file layout (shell in `pool-compose` versus a Python tool);
- the test approach;
- doc wording.

# API paths, no pool backups, Docker health check: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** serve the API at `/api/...` instead of `/api/v2/...`, take the
pool's own database backups out of the Docker stack while the nightly
clean-up keeps running, add a `pool-compose health` check that works on
Docker, then prove the whole stack starts on a fresh VM with the testnet
practice database.

**Architecture:**

- **Paths:** a mechanical rename across the code, nginx, compose, tests and
  docs. Worker-driven tests skip themselves while the paired worker still
  calls `/api/v2`.
- **Retention:** without a backup proof, retention uses a `kind: none`
  record that covers evidence up to "now".
- **Health check:** the host part, in `pool-compose`, gathers disk space,
  container states and the certificate's end date. It passes them to a new
  `tools/stack_health.py`, which runs in a throwaway pool container, adds
  the database checks, and returns the record plus an exit code. The host
  writes the status file and stops the collectors when the disk guard trips.

**Tech Stack:** Python 3.12, unittest, PostgreSQL 18.4, POSIX sh,
Docker Compose v2, systemd timers, LXD for the VM test.

**Spec:** `docs/superpowers/specs/2026-12-07-api-paths-backups-health-design.md`

## Global Constraints

- Keep `X-InnoPool-Version`, `api_version: "2.0"` and the installer file name
  `install_worker_v2.py` unchanged.
- Leave the two-host systemd tooling untouched: `tools/backup.py`,
  `pending_evidence.py`, `config_backup.py`, `restore_backup.py`,
  `verify_evidence.py`, `backup_health.py`, `recovery_health.py`,
  `health_check.py`, `deploy/systemd/*` and their tests.
- `retention_runs.backup_proof` stays NOT NULL. A run with no backup records
  `{"kind": "none", "covered_until": <now ISO>}`. Add no migration.
- The disk reserve comes from `HEALTH_DISK_RESERVE_GB` in
  `/root/openpool-deploy.env`, default `25`.
- The status file is `/var/lib/openpool/health/status.json`, written
  atomically, in a folder with mode 0700.
- The health timer runs every 5 minutes. There are no external notifications.
- Run the test suite as CI does:
  `PYTHONDONTWRITEBYTECODE=1 OPENPOOL_TEST_DSN="host=127.0.0.1 port=5432 user=postgres password=isolated-ci-only dbname=openpool_test" OPENPOOL_WORKER_CHECKOUT=/tmp/claude-1000/s/545531939470/scratchpad/worker python -m unittest discover -s tests`,
  using the venv at `/tmp/claude-1000/s/545531939470/scratchpad/venv` and a
  throwaway `postgres:18.4-trixie` container on port 5432.
- Commits: only if the owner allows them (asked at plan review).

## Review Focus

1. **A worker or browser still calling `/api/v2/...`** should get a clean
   404, not a crash or a redirect loop. Pin it with a test in Task 1.
2. **Retention on a brand-new database with no blocks, and no backup**
   should record a run and change nothing. Pin it in Task 2.
3. **`docker compose ps --format json` output from different compose
   versions**: newer ones print one object per line, older ones a JSON
   array. Both must parse. Pin it in Task 3.
4. **The database is unreachable**, or the health container can't start:
   the status file must still be written, with an issue. This is covered
   by a test in Task 3 and the shell fallback.
5. **No certificate yet** (before Step 7 of the guide) should be an issue
   in the report, not a crash. Pin it in Task 3.

---

### Task 1: Serve the API at `/api/` instead of `/api/v2/`

**Files:**
- Modify: `openpool/api.py` (every `@app.get/post('/api/v2/...')`)
- Modify: `openpool/web/app.js:36`, `openpool/web/index.html:27-58`
- Modify: `openpool/releases.py:52`, `openpool/submissions.py:385`
- Modify: `deploy/compose/compose.yml:106` (the healthcheck URL),
  `deploy/templates/nginx.conf.example:88` (`location /api/ {`)
- Modify: every `tests/*.py` that uses `/api/v2`
- Create: `tests/worker_pairing.py`
- Modify: `tests/test_member_protocol.py:81,211`, `tests/test_releases.py:110-113`
- Modify: `docs/*.md` and `docs/original/*.md`. Not `docs/superpowers/`,
  which records the change.

**Interfaces:**
- Produces: `tests/worker_pairing.py: speaks_current_api(checkout: str | None) -> bool`.
  It returns False when `checkout` is unset, or when
  `<checkout>/worker_v2/client.py` or `<checkout>/tools/install_worker_v2.py`
  contains `/api/v2/`.

- [ ] **Step 1: Write the failing test** in `tests/test_api.py`:
  `test_old_v2_paths_are_gone`. `GET /api/v2/capabilities` must return 404,
  and `GET /api/capabilities` must return 200.
- [ ] **Step 2: Run it to see it fail:**
  `python -m unittest tests.test_api -k old_v2`. Expected: FAIL (200 != 404).
- [ ] **Step 3: Rename everything.**
  `grep -rl "api/v2" openpool deploy tests docs/*.md docs/original | xargs sed -i 's#/api/v2/#/api/#g; s#/api/v2\b#/api#g'`.
  Then hand-fix three things:
  - `app.js:36` (the string `'/api/v2/'`);
  - `index.html:27` (`__API_ORIGIN__/api`);
  - the `docs/original/ROADMAP.md` compatibility row that names the
    installer download.

  Afterwards `grep -rn "api/v2" openpool deploy tests docs --exclude-dir=superpowers`
  should only show the worker tests' detection strings.
- [ ] **Step 4: Gate the three worker-driven tests.** Add
  `speaks_current_api` and change their skip conditions to
  `unittest.skipUnless(speaks_current_api(WORKER), "the paired worker still calls /api/v2; re-enable with the worker release that calls /api")`.
  In `test_releases.py` use the equivalent `skipTest`.
- [ ] **Step 5: Run the full suite.** Expected: everything passes. The three
  worker tests are skipped with the reason above.
- [ ] **Step 6: Add a CHECKLIST item.** In `docs/CHECKLIST.md` under
  "Release and rollout": "Worker paired release: call `/api/...` instead of
  `/api/v2/...`; the three worker tests re-enable themselves".
- [ ] **Step 7: Commit** (if allowed): "Serve the API at /api instead of /api/v2".

### Task 2: Remove the pool's own backups; retention runs without one

**Files:**
- Modify: `openpool/retention.py`:
  - add `no_backup`;
  - remove the `logical-dump` branch, `INSTALLATION_SQL` and `installation()`;
  - update the docstring ("Nothing expires unless a verified backup covers it").
- Modify: `tools/retain_evidence.py`. `--backup-proof` becomes optional;
  without it, use `retention.no_backup(now)`.
- Modify: `tools/compact_evidence.py:39-46`, the same rule.
- Delete: `tools/backup_database.sh`, `tools/restore_database.sh`.
- Modify: `deploy/compose/compose.yml`:
  - delete the `backup` and `restore` services and the
    `&maintenance-database` anchor;
  - in `retention`, drop the `/backups` volume and the
    `--backup-proof /backups/latest.json` arguments;
  - update the comments.
- Modify: `deploy/compose/pool-compose`:
  - drop `BACKUPS`;
  - `nightly` runs only `compose run --rm retention`, under the lock;
  - update the header and the lock wording to "nightly clean-up".
- Modify: `deploy/compose/openpool-nightly.service` (the Description and
  comment: "evidence clean-up").
- Test: `tests/test_retention.py`. Delete
  `test_nightly_copy_proof_must_belong_to_this_database` and add two tests.
- Docs:
  - `docs/DEPLOYMENT_GUIDE.md`: in "Backups and clean-up" keep only the
    clean-up and add the note "if you host the database yourself, back it
    up yourself". Rewrite "If the pool's server is lost" without the
    restore, and fix gap 7: use `pool-compose up -d` and keep the old
    heights. Drop every `BACKUP_*` setting.
  - `docs/OPERATOR_HANDBOOK.md`, `docs/CHECKLIST.md`, `docs/GLOSSARY.md`,
    `docs/OPERATOR_ACTIONS_REVIEW.md`: remove or adjust their backup lines.

**Interfaces:**
- Produces: `openpool/retention.py: no_backup(now: datetime) -> dict` returns
  `{"kind": "none", "snapshot": None, "completed_at_utc": None, "covered_until": now.isoformat(), "source_host": None, "files": None}`.
  `run(..., proof=no_backup(now))` must work unchanged.

- [ ] **Step 1: Write the failing tests** in `tests/test_retention.py`:
  - `test_without_a_pool_backup_the_policy_alone_sets_the_floor`: set up
    rounds as in `test_raw_blocks_expire_at_the_round_cap_and_derived_credit_stays`,
    then `retention.run(db, proof=retention.no_backup(now), now=now)`.
    Assert the block floor reaches the same cap height as that test, and
    that the newest `retention_runs.backup_proof->>'kind'` is `'none'`.
  - `test_retention_tool_runs_without_a_backup_proof`: on an empty migrated
    database, `retain_evidence.main([])` with `OPENPOOL_DATABASE_DSN` set
    returns 0, and exactly one `retention_runs` row exists.
- [ ] **Step 2: Run them to see them fail:**
  `python -m unittest tests.test_retention -k backup`. Expected:
  AttributeError `no_backup`, and argparse exit 2.
- [ ] **Step 3: Implement** `no_backup` and the optional `--backup-proof` in
  both tools, and make the deletions listed above.
- [ ] **Step 4: Run the full suite.** Expected: all pass.
- [ ] **Step 5: Check the compose file:**
  `TIG_START_HEIGHT=1 BASE_START_HEIGHT=1 POOL_COMMIT=x POOL_CONFIG_DIR=/tmp docker compose -f deploy/compose/compose.yml config --quiet && echo ok`
  prints `ok`. Then `grep -rn "BACKUP_\|backup_database\|restore_database" deploy docs/*.md tools`
  prints nothing.
- [ ] **Step 6: Commit** (if allowed): "Take the pool's own database backups out of the Docker stack".

### Task 3: `pool-compose health`

**Files:**
- Create: `tools/stack_health.py`
- Create: `deploy/compose/openpool-health.service`, `deploy/compose/openpool-health.timer`
- Modify: `deploy/compose/compose.yml`. Add a `health` service:
  `<<: *pool`, `profiles: [maintenance]`,
  `env_file: ${POOL_CONFIG_DIR}/collector.env`, `restart: "no"`,
  `command: [python, tools/stack_health.py]`.
- Modify: `deploy/compose/pool-compose`:
  - add the two units to `UNITS`;
  - add the `health` subcommand;
  - add `health` to the header's command list.
- Test: `tests/test_stack_health.py`
- Docs:
  - `docs/DEPLOYMENT_GUIDE.md`: a "Health check" part next to "Backups and
    clean-up", covering `systemctl enable --now openpool-health.timer` and
    how to read the status.
  - `docs/OPERATOR_HANDBOOK.md`: the daily check reads
    `systemctl status openpool-health.service`.
  - `docs/CHECKLIST.md`: tick "The health check as part of the stack".
  - `docs/OPERATOR_ACTIONS_REVIEW.md`: gap 11 and tables E/H.

**Interfaces** (all in `tools/stack_health.py`):
- Consumes: `tools/health_check.py: block_issues(status: dict, now: float) -> list[str]`
  and `spending_issues(status: dict) -> list[str]`, imported with `from health_check import ...`.
- Produces:
  - `SERVICES = ('api', 'blocks', 'reports', 'funding', 'custody', 'coordinator', 'nginx')`
  - `disk_issues(free_bytes: int, reserve_bytes: int) -> tuple[list[str], bool]`.
    Below the reserve it returns
    `['disk reserve below <N> GiB; blocks and reports collectors stopped; expand storage before resuming']`
    and True.
  - `container_issues(ps_output: str) -> tuple[dict, list[str]]`. Accepts
    NDJSON or a JSON array of `{Service, State, Health}`. Returns
    `{service: state or "missing"}`, with an issue for each service that is
    missing or not running, and for `api` when `Health` is not `"healthy"`.
  - `certificate_issues(enddate: str | None, now: datetime) -> tuple[dict, list[str]]`.
    `enddate` is openssl's `notAfter` value. None gives the issue
    `'origin certificate not found'`. Under 60 days gives
    `'origin certificate expires in <D> days; renew it'`.
  - `database_record(dsn: str, now: float) -> tuple[dict, list[str]]`.
    Returns keys `blocks`, `new_work_paused`, `spending` and `ledger_audit`,
    built with the same calls `health_check.main` makes. Any exception gives
    `({}, ['database health check failed: <ExceptionName>'])`.
  - `main(argv) -> int`. Takes `--free-bytes`, `--reserve-bytes`,
    `--certificate-enddate` (optional) and `--containers` (path, or `-` for
    stdin); the DSN comes from `OPENPOOL_DATABASE_DSN`. It prints one JSON
    record:
    `{checked_at_utc, free_disk_bytes, disk_reserve_bytes, services, origin_tls, blocks, new_work_paused, spending, ledger_audit, issues, stop_collectors, external_notifications_configured: false}`.
    It returns 0 when there are no issues, 1 when there are, and 3 when the
    disk guard tripped.
- `pool-compose health` (shell):
  - `free` comes from `df -B1 --output=avail "$(docker info -f '{{.DockerRootDir}}')"`;
  - `reserve` is `${HEALTH_DISK_RESERVE_GB:-25}` GiB;
  - `enddate` comes from `openssl x509 -enddate -noout -in "$CONFIG/tls/cloudflare-origin.pem"`,
    only when the file exists;
  - `compose ps -a --format json` is piped to `compose run --rm -T health python tools/stack_health.py ... --containers -`;
  - empty output becomes the fallback record
    `{"issues":["health check could not run"],...}`;
  - the result is written atomically to `/var/lib/openpool/health/status.json`;
  - exit code 3 runs `compose stop blocks reports`;
  - it exits 1 when the code is not 0.
- Timer: `OnBootSec=5min`, `OnUnitActiveSec=5min`. Service: `Type=oneshot`,
  `ExecStart=/usr/local/sbin/pool-compose health`.

- [ ] **Step 1: Write the failing tests** in `tests/test_stack_health.py`:
  - `test_disk_guard_trips_below_the_reserve`:
    `disk_issues(24*GiB, 25*GiB)[1] is True`, and `disk_issues(26*GiB, 25*GiB) == ([], False)`.
  - `test_containers_parse_ndjson_and_array`: the same three services as
    NDJSON and as an array give equal results, and a missing `nginx` gives
    the issue `'nginx is not running (missing)'`.
  - `test_unhealthy_api_is_an_issue`: `{Service: api, State: running, Health: unhealthy}`
    gives `'api is running but not healthy (unhealthy)'`.
  - `test_certificate_missing_and_expiring`: `None` gives
    `'origin certificate not found'`, an end date 30 days out gives an
    expiry issue, and one 90 days out gives none.
  - `test_unreachable_database_is_an_issue_not_a_crash`:
    `database_record('postgresql://nobody@127.0.0.1:1/x', now)[1][0].startswith('database health check failed')`.
  - `test_healthy_database_has_no_spending_issue` (a `DatabaseCase`): on the
    fixture database, the returned issues contain no spending-cap issue,
    and `new_work_paused` is a bool.
  - `test_main_exit_codes`: with patched `database_record` returning
    `({}, [])`, all services running and healthy, and a certificate 90 days
    out, the exit code is 0. With free bytes under the reserve it is 3.
- [ ] **Step 2: Run them to see them fail:**
  `python -m unittest tests.test_stack_health`. Expected: ModuleNotFoundError `stack_health`.
- [ ] **Step 3: Implement** `tools/stack_health.py` to those signatures.
- [ ] **Step 4: Run** `python -m unittest tests.test_stack_health tests.test_health_check_rules`. Expected: PASS.
- [ ] **Step 5: Add the compose service, the units and the `pool-compose health` subcommand.**
  Check with `sh -n deploy/compose/pool-compose` and the compose
  `config --quiet` command from Task 2.
- [ ] **Step 6: Run the full suite.** Expected: all pass.
- [ ] **Step 7: Commit** (if allowed): "Add a health check to the Docker stack".

### Task 4: Fresh VM test, following the deployment guide (testnet, practice database)

No code. This proves Tasks 1–3 on a clean Ubuntu 24.04 machine. Record
every place where the guide was wrong or unclear, and fix the guide in the
same task.

**Constraints:**

- The VM is an LXD container named `openpool-vm`, created with
  `security.nesting=true` so Docker runs inside it, and deleted at the end.
- `lxc` currently answers "permission denied" for this user. The owner must
  grant access: add the user to the `lxd` group, or allow `sudo lxc`.
- Release source: the guide clones a tag from GitHub, but this work is
  local. Push `git archive <commit>` of the work branch into the VM's
  `/opt/openpool/src` instead. This needs a commit, because `POOL_COMMIT`
  must be a real 40-hex commit.
- Steps the VM can't do for real:
  - Cloudflare (Steps 7 and 11): use a self-signed certificate for both
    hostnames as `tls/cloudflare-origin.pem` and `/etc/hosts` entries, and
    note it.
  - Test ETH from a faucet: skip, and note it.
  - The TIG testnet API key: a placeholder works unless submissions are
    switched on, which they aren't in this test.

- [ ] **Step 1:** Create the VM, then follow the guide from Step 1 on the
  testnet path, with the practice database (`docs/TESTNET_PRACTICE_DATABASE.md`),
  up to and including the first start (Step 9) and its checks.
- [ ] **Step 2: Verify.**
  - `pool-compose ps -a`: `api` healthy; blocks, reports, funding, custody,
    coordinator and nginx running; init and web-assets exited 0.
  - `curl -k https://<api host>/api/capabilities` returns JSON.
  - `curl -k https://<api host>/api/v2/capabilities` returns 404.
  - The operator page loads and the operator token logs in, checked with
    curl to `/api/operator/dashboard`.
- [ ] **Step 3: Run the nightly job.** `pool-compose nightly` exits 0, and
  the `retention_runs` row has kind `none`.
- [ ] **Step 4: Run the health check.**
  - `pool-compose health` writes `status.json`. The expected issues on a
    fresh testnet pool are only "no spending cap" and the certificate if it
    was left out.
  - Set a spending cap through the API and run it again.
  - `systemctl enable --now openpool-health.timer` fires within 5 minutes.
- [ ] **Step 5: Restart test.** Reboot the VM; everything comes back by
  itself.
- [ ] **Step 6: Fix the guide and report.** Fix the guide for each
  deviation found. Write a short report: what passed, what couldn't be
  tested, and what was changed in the guide. Delete the VM.

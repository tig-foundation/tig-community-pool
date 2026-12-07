# Operating the pool on the Docker stack: every operator action, and what's missing

**Independent review of the `docker-stack` branch against `main`, 7 December
2026. Most routine actions happen on the operator page, every transfer out of
the pool is sent by you in MetaMask, and switches and settings live on the
server. Round settlement and normal collateral finalization can't be done yet
without writing Python. Until they can, members never receive round
rewards.**

The review was based on code, not on the branch's own docs. Every finding below
was traced to the source, and the ones that matter for money were checked
twice. The test suite passes: 498 tests OK, 2 browser tests skipped, run the way
CI runs it.

---

## 1. What's still missing for a fully operational pool

### Money: blocks paying members their rewards

| # | Gap | Effect | Where |
|---|---|---|---|
| 1 | **Round evidence can't be scoped or sealed.** `reports.scope` and `reports.seal` have no API route, button or tool; only tests call them | **Finalize** returns 409 for every hold. **Credit this round** (preview and settle) has no seal to use | `openpool/reports.py:22`, `:136` |
| 2 | **A round's earnings can't be recorded.** `settlement.declare_earnings` is a Python function only | Settlement can't start | `openpool/settlement.py:66` |
| 3 | **A reward transfer can't be matched to its round.** `settlement.attribute_receipt` is a Python function only | Settlement can't balance | `openpool/settlement.py:86` |
| 4 | **A charge TIG withheld can't be reimbursed.** `settlement.reimburse_operating_cost` is a Python function only | Settlement can't balance when TIG withheld anything | `openpool/settlement.py:121` |
| 5 | **The deployment guide never switches on `settlement_enabled`.** It says Steps 16 and 17 turn on every switch, but they don't. `operator_income_wallet` and `operator_tig_reserve_units` are never set either | Finalize and settle return 503; operator income is disabled | `docs/DEPLOYMENT_GUIDE.md:795-797` |
| 6 | **Books can't be corrected.** `ledger.reverse` is a Python function only | Unexpected wallet movements need code to fix | `openpool/ledger.py:85` |

What follows from gaps 1–5:

- Members' round rewards are never credited.
- Your 5% fee never accrues, so **Operator income** can only pay back capital you put in.
- Collateral is never forfeited. It only returns when you click **Release** with the full held amount.

> [!CAUTION]
> **Don't touch reward transfers in Wallet reconciliation.** A TIG reward that
> arrives in the pool wallet shows up there with **Credit member** and
> **Operator funding** buttons. Clicking either one permanently stops that
> transfer from ever counting as a round reward (`settlement.py:110`:
> "deposits cannot also become round rewards"). Leave reward transfers
> unattributed until gaps 2–4 have a tool.

### Server and stack: blocks running safely

| # | Gap | Effect |
|---|---|---|
| 7 | **The "server is lost" procedure resets the start heights.** Its step 4 says "start as in Step 9", and Step 9 works out fresh heights whenever a spool volume is empty, which it always is on a new server | The blocks collector crash-loops with "collection start cannot change after initialization" (`block_observer.py:250`). **Run plain `pool-compose up -d` and keep the old heights instead** |
| 8 | **Database permissions for separate logins are incomplete.** `grant-runtime-observer-privileges.sql` only grants the tables from migrations 018 onwards. | With a separate `owner-dsn`, the programs can't read the core tables after setup or after a restore. A single shared login avoids this |
| 9 | **The pool takes no backups of its own** (owner's decision). The database provider backs up the database, or you do if you host it. The spool volumes (evidence not yet in the database) and `/etc/openpool` (operator token, TLS key, DSNs, TIG key) are never backed up | A self-hosted database without your own backups is lost with the server. Keep your own encrypted copy of `/etc/openpool` and `/root/openpool-deploy.env` |
| 10 | **Retention relies on no backup** (by design, since the pool takes none) | Raw evidence older than the policy is deleted whether or not the database provider's backups still hold it; check the provider keeps backups long enough if you may need old raw evidence |
| 11 | **No alerts.** `pool-compose health` (every 5 minutes, `openpool-health.timer`) records disk, services, blocks, spending, ledger and certificate issues in `/var/lib/openpool/health/status.json` and stops the block collectors below the disk reserve, but sends nothing anywhere. The old `health_check.py`, `backup_health.py` and `recovery_health.py` are for the two-host install only | You must read the record yourself (see the daily check below) |
| 12 | **Old-host tools don't work on Docker:** `backup.py`, `pending_evidence.py`, `config_backup.py`, `restore_backup.py`, `verify_evidence.py`. `route_custody_rpc.py` can't be deployed | Each needs a Docker version or removing |
| 13 | **`pool-compose setup` overwrites some of your edits.** It rewrites the RPC URLs and `binary_hosts`, and drops any extra lines you added to the `.env` files it writes | Hand edits to those don't survive the next setup |
| 14 | **`docs/original/OWNER_GUIDE.md` still describes the old systemd setup:** WAL, a recovery host, a health check, a config export, `/opt/openpool/releases`, "reload the API" | Treat this document as the Docker version |

### Smaller items

- Three API routes have no button: return unhanded collateral, recover a sponsored payment, and pilot status. They're listed under D below.
- **Release**, **Edit multiplier**, **Reject** and **Pause** make a fresh event key each time you submit the dialog. If a response seems lost, **Refresh** before you click again. For **Release** a second submit could release twice, up to the amount held.
- There's no way to suspend or ban one member.
- If a round has zero total credit, the whole pot goes to the operator (`money.py:63`). No doc mentions this.
- The `openpool-worker` repo rename is deferred, as you planned.

---

## 2. Every operator action, by how you do it

### A. Operator page in the browser: `https://<POOL_HOST>/operator`, opened with the operator token

| Action | Click path | Notes |
|---|---|---|
| Daily check | **Refresh** | The page doesn't refresh itself |
| Pause or resume new work | **Pause new work** / **Resume new work** | Can't override the server switches |
| Spending cap | Spending cap → **Set spending cap** | Required. With no cap: no work, no payments, no top-ups |
| Collateral multiplier | Members & collateral → **Edit multiplier** (0–1, with a reason) | Applies to new benchmarks only |
| Return collateral early | Collateral awaiting finalization (or a member's **Holds**) → **Release** (amount and reason) | Finished benchmarks only. **This is currently the only working way to return collateral** |
| Credit an unknown sender's deposit | Wallet reconciliation → **Credit member** or **Operator funding** → **Credit funds** | Never use this on a reward transfer (see the caution above) |
| Record a TIG receipt by hand | **Record TIG receipt** (hash and event index) | A fallback; member deposits are credited automatically |
| Record ETH for gas | **Record native funding** (hash, plus a call path only for transfers through a contract) | **Required.** ETH isn't recorded automatically, and an unrecorded receipt blocks work, payments and top-ups |
| Approve or reject a withdrawal | Withdrawal review → **Approve** / **Reject** | Approve needs `funds_enabled` |
| Request your own income | Operator income → **Withdraw operator funds** | Needs `operator_income_wallet` set in `service.json` |
| Finalize collateral | Collateral awaiting finalization → **Finalize** | **Doesn't work yet** (gaps 1 and 5) |
| Settle a round | Round settlement → **Preview** → **Credit this round** | **Doesn't work yet** (gaps 1–5) |
| Sign out | **Sign out** | Reloading the page also clears the token |

### B. Operator page, then MetaMask, then the operator page (every transfer out)

| Action | Steps |
|---|---|
| **Pay a withdrawal** (a member's or your own income) | 1. **Approve**. 2. **Prepare payment**: enter the ETH gas allowance; this reserves the transaction number (nonce). 3. In MetaMask, from the **pool wallet** on Base, send the exact TIG token, recipient and amount, with a **custom nonce** equal to the displayed one. 4. Copy the hash. 5. **Check transfer** on the **same attempt**, and repeat until it's final. 6. The row shows paid. **Never send twice.** For "uncertain", reopen **Check transfer** on the original attempt |
| **Top up TIG submission fees** | Submission fee funding → **Prepare fee top-up** (amount and gas) → send in MetaMask with the displayed nonce → **Check transfer** → **Check TIG credit**. The funding collector also credits it automatically. Never top up on TIG's own dashboard |
| **Add operator TIG** | Send from a wallet that is **not** registered as a member's → Wallet reconciliation → **Operator funding** |

Each member can have one withdrawal pending, and one paid every 7 days counted
from the last *paid* withdrawal. Withdrawals and top-ups share one nonce
sequence, so don't send anything else from the pool wallet while an attempt is
open.

### C. Outside consoles in the browser

| Action | Where |
|---|---|
| Add the Base network, create the pool wallet (a plain account, not a smart account) | MetaMask |
| Get the TIG API key | TIG dashboard (play or test.tig.foundation) |
| Origin certificate, DNS (A record, proxied), Full (strict), configuration and cache rules | Cloudflare |
| Production database, its logins and permissions | Database provider console |
| Buy ETH and TIG on Base, or testnet faucets | Exchange or faucet |
| **Claim and unlock round rewards** (28-day lock), withdraw them into the pool wallet | TIG's reward contract, outside the pool by design |

### D. API only (curl with the operator token, no button)

Get the token with `grep OPENPOOL_OPERATOR_TOKEN /etc/openpool/runtime.env`.
Base URL: `https://<API_HOST>/api/operator/`.
Header: `Authorization: Bearer <token>`.

| Action | Route | Body |
|---|---|---|
| Return collateral for work never handed over (pause new work first) | `POST benchmarks/{reservation_id}/return-unhanded-collateral` | `{"reason":…, "event_key":<unique string>}` |
| Recover a sponsored (relayed) payment | `POST withdrawal-attempts/{id}/recover-sponsored` | `{"tx_hash":…, "log_index":…, "reason":…}`; needs `custody_trace_rpc_url` |
| Testnet pilot status | `GET pilot` | — |

### E. `pool-compose` on the server (reads `/root/openpool-deploy.env`)

| Action | Command |
|---|---|
| Write or refresh all settings, the manifest, nginx and the TLS key/CSR | `pool-compose setup`, then **`pool-compose restart nginx`** |
| Check settings without changing anything (file modes, DSNs, certificate, expiry within 30 days) | `pool-compose setup --check` |
| Status and logs | `pool-compose ps -a` · `pool-compose logs --tail 50 <service>` · `logs -f` |
| Start, stop, restart | `pool-compose up -d` · `stop` · `down` · `restart <service>` |
| Nightly evidence clean-up (the timer runs it at 03:30) | `pool-compose nightly` (exit code 2 = another job holds the lock) |
| Health check (the timer runs it every 5 minutes) | `pool-compose health` (exit 1 = issues; stops `blocks` and `reports` below `HEALTH_DISK_RESERVE_GB` GiB, default 25) |
| Testnet free fee credit | `pool-compose run --rm testnet-credit` |
| Migrations and web files | Automatic through the `init` and `web-assets` services on `up` (`FIRST_START=yes` exactly once) |

Services: `api`, `blocks`, `reports`, `funding`, `custody`, `coordinator`,
`nginx`, plus the one-off `init`, `web-assets`, `retention`, `health` and
`testnet-credit`. **Never `pool-compose run api …` while the
stack is up**: its fixed IP address makes it fail.

### F. Edit a config file, then restart

| Setting | File in `/etc/openpool/` | Apply with |
|---|---|---|
| `funds_enabled`, `work_enabled` (needs funds), **`settlement_enabled`**, `offered_resources`, `operator_income_wallet`, `operator_tig_reserve_units` (base units, as a string), `pool_name` | `service.json` | `pool-compose restart api` |
| `submissions_enabled`, `new_work_enabled` | `coordinator.json` | `pool-compose restart coordinator` |
| TIG API key | `submission.env` | `pool-compose up -d coordinator` (a restart doesn't re-read env files) |
| Rotate the operator token | `runtime.env`, `OPENPOOL_OPERATOR_TOKEN` (32–128 random characters) | `pool-compose up -d api` |
| Database login | `database-dsn` (and `owner-dsn`) | `pool-compose setup`, then `pool-compose up -d` |
| Network, hosts, tags, pool name | `/root/openpool-deploy.env` | `pool-compose setup`, `pool-compose up -d`, `pool-compose restart nginx` |
| Renew the certificate | `tls/cloudflare-origin.pem` | `pool-compose setup --check`, then `pool-compose restart nginx` |

Order for switching on: `funds_enabled`, then the fee top-up, then
`work_enabled`, `submissions_enabled` and `new_work_enabled`, then **Resume new
work**. Add `settlement_enabled` once gaps 1–4 are built.

### G. One-off Python tools, run in a throwaway container (rare, need care)

Pattern:
`pool-compose run --rm [-v /host/file.json:/in.json:ro] init python tools/<tool>.py …`.
The image is read-only except `/tmp`, so input and output files need a `-v`
mount. These look correct but weren't run against a live stack.

| Action | Tool and required arguments |
|---|---|
| Change the missing-block tolerance | `set_missing_block_policy.py --max-missing-per-round N --warn… --actor --reason` |
| One-time prelaunch gap waiver | `waive_prelaunch_gap.py --height --actor --reason --evidence-json` |
| Resolve an ordering conflict | `resolve_ordering_conflict.py --alert-id --conflicting-attempt-id --actor --reason` |
| Catch up saved reports | `pool-compose exec reports python tools/replay_reports.py --spool /var/lib/openpool/spool/reports` |
| Testnet pilot setup and extension | `configure_pilot.py --config --actor` · `extend_pilot.py --config --expected-phase --actor --reason` |
| Read reward-locker evidence (read-only) | `inspect_rewards.py … --output /out/…` (mount `/out`) |
| Custody opening balance | `observe_custody.py --baseline-actor --baseline-reason` |

### H. Plain shell on the server, with no `pool-compose` wrapper

| Action | Command |
|---|---|
| Install the release | `git clone`/`git fetch` · `git archive … \| tar` into `/opt/openpool/releases/<commit>` · `docker build -t openpool:<commit>` · `install … /usr/local/sbin/pool-compose` |
| One-time network and volumes | `docker network create openpool` · `docker volume create openpool_<name>` (×6) |
| Switch the nightly job on and check it | `systemctl enable --now openpool-nightly.timer` · each morning `systemctl status openpool-nightly.service` |
| Switch the health check on and read it | `systemctl enable --now openpool-health.timer` · `systemctl status openpool-health.service` · `python3 -m json.tool /var/lib/openpool/health/status.json` |
| **Disk space (adding disk is your job; the health check only stops the block collectors)** | the health record, or `df -h /` |
| First start's heights | The Step 9 block in the deployment guide. **Only on a first start, never on a takeover** (gap 7) |
| Upgrade and roll back | Deployment guide, Step 18 |

### I. Python function only (needs a maintainer and code today)

`reports.scope`, `reports.seal`, `settlement.declare_earnings`,
`settlement.attribute_receipt`, `settlement.reimburse_operating_cost`,
`ledger.reverse` and `prelaunch.credit_mainnet_topup`. These are gaps 1–4 and
6 above.

---

## 3. The routines

**Every day**

1. Operator page → **Refresh**. Check that blocks are advancing, there are no
   new observation alerts or gaps, and **Wallet reconciliation** and
   **Submission fee funding** are both reconciled.
2. Check that operator funds, network fee funds and the submission balance
   aren't running low.
3. Look for withdrawals to review, anything marked **uncertain**, and old
   collateral holds.
4. On the server, check `systemctl status openpool-nightly.service`,
   `systemctl status openpool-health.service` and the `issues` in
   `/var/lib/openpool/health/status.json` (empty when all is well).

**When asked:** pay withdrawals (B). Record every ETH receipt the same day (A).

**Every round X** (works once gaps 1–5 are built):

1. After round X+2 ends: seal → **Finalize** the holds.
2. Claim and unlock X's rewards outside the pool (28 days).
3. Declare X's earnings, then match each reward transfer to X.
4. **Preview** → **Credit this round**.
5. Members then withdraw through B.

Today only step 2 and **Release** are possible.

**Monthly or occasionally:** check the certificate's expiry
(`setup --check`), check the database's backups (provider or your own), update the
encrypted copy of `/etc/openpool`, and add disk ahead of growth (about
8–65 GiB a month depending on size; it levels off once retention runs).

## 4. When something goes wrong

| You see | Do first | Then |
|---|---|---|
| Payment or top-up uncertain | Find the original transaction in MetaMask → **Check transfer** on the same attempt | Never prepare a second attempt while the first may have been sent |
| Work, payments and top-ups all blocked | Look for an unrecorded ETH or TIG receipt, a missing spending cap, a pause, or unreconciled funding | Record the receipt, set the cap, resume |
| A collector restarting | `pool-compose logs --tail 50 blocks` (or `custody`) | Never change `TIG_START_HEIGHT`/`BASE_START_HEIGHT` once the collector has started |
| Gaps or conflicting blocks | **Pause new work**, keep the evidence | Tools in G |
| Website down | `pool-compose ps -a`, `logs nginx`/`api`, certificate expiry | Cloudflare routing |
| Server lost | New server, same `/etc/openpool` and settings file, the same database (or your own backup of it, restored) | **`pool-compose up -d` with the old heights** (not Step 9), compare the books with the chain, then resume |

Never restore an old database backup over a running pool to undo a mistake:
it erases newer money records.

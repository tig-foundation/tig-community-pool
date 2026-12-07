# Work still to do

A running list of what is left before the Docker deployment and its docs are
finished. Tick items off as they are done, and add new ones as they come up.
The [roadmap](original/ROADMAP.md) covers what the pool itself still lacks; this list is
about the deployment and the documentation.

## Documentation

- [x] One deployment guide for mainnet and testnet ([DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md))
- [x] A simple practice database for testnet, on its own page
- [x] A glossary of the pool's own words, in plain English ([GLOSSARY.md](GLOSSARY.md))
- [x] A note in the README for AI agents, and a "start here" path for people
- [x] An operator handbook: the operator's jobs, when and where
      ([OPERATOR_HANDBOOK.md](OPERATOR_HANDBOOK.md))
- [ ] Bring the deployment notes ([MAINNET_DEPLOYMENT.md](original/MAINNET_DEPLOYMENT.md))
      into the guide wherever the guide doesn't cover them yet, in plain
      English. Done so far: disk sizing on mainnet, a fresh wallet per pool,
      keeping secrets secret, when to start on mainnet, a restart rehearsal,
      starting small
- [ ] Step 5, production database: encrypt the connection
      (`?sslmode=require`) and allow only the pool server's address
- [ ] Replace the guide's remaining long commands (pipes, Python one-liners,
      pattern matching) with plain checks and sentences, as on the practice
      database page
- [ ] Mark which parts of the detailed notes describe the older systemd
      installation (MAINNET_DEPLOYMENT.md, BACKUP_OPERATIONS.md,
      PENDING_EVIDENCE_BACKUP.md, STORAGE_MAP.md, LOCAL_CPU_PILOT.md), without
      deleting them
- [ ] Check the guide's mainnet launch-round advice (Step 9) against
      ROUND_SETTLEMENT.md and the pool's behaviour

## Contradictions found in the detailed notes

Found while writing the glossary. Each needs checking against the code, then
one of the notes corrected:

- [ ] STORAGE_MAP.md says the block collector still reads the whole network by
      default; LEAN_STORAGE.md and the README say the default is the lean,
      pool-scoped capture
- [ ] MAINNET_DEPLOYMENT.md says the budgets are only watched by the operator,
      and later that the spending cap enforces them in software
- [ ] MAINNET_DEPLOYMENT.md says to start the independent collector before paid
      work; BACKUP_OPERATIONS.md, STORAGE_MAP.md and the roadmap say the
      recovery host's collectors are off by default
- [ ] DESIGN.md says a missing block is never counted as zero;
      ROUND_SETTLEMENT.md and OBSERVATION_AND_SELECTION.md count tolerated
      missing blocks as zero credit
- [ ] EVIDENCE_RETENTION.md and LEAN_STORAGE.md give different migration
      numbers for the same changes
- [ ] STORAGE_MAP.md says "other members' feeds" where it means other TIG
      players

## Operator actions without a button

Found by comparing the operator API and the operator page with the code.
**The first group blocks round settlement and normal collateral return**, so
it matters before members earn real rewards.

Exist only as code (no API route, button or command; only the tests call
them). The **Credit this round** and **Finalize** buttons both refuse to work
until the round has a seal:

- [ ] Fix the round's report evidence ("scope" and "seal")
- [ ] Record a round's earnings, and any charge TIG withheld
- [ ] Match a reward receipt in the pool wallet to its round
- [ ] Reimburse a charge TIG withheld, from operator money
- [ ] Corrections to the books after unexpected wallet movements (today
      written as audited manual entries)
- [ ] Decide whether the operator needs a per-member suspend or ban (it
      doesn't exist at all)

In the API but without a button:

- [ ] Return collateral for work that was never handed over
- [ ] Recover a sponsored (relayed) payment
- [ ] Show the testnet pilot's status

Server commands only, which could become buttons or stay commands (decide
which):

- [ ] Change the missing-block tolerance (`set_missing_block_policy`)
- [ ] The one-time prelaunch waiver (`waive_prelaunch_gap`)
- [ ] Resolve an ordering conflict (`resolve_ordering_conflict`)
- [ ] Catch up on saved reports (`replay_reports`)

Settings only changed by editing files on the server and restarting:

- [ ] Decide which (main switches, operator income wallet and reserve, fuel
      override) should get a safer way to change them

## To decide

- [ ] Show members their expected reward per round before it arrives (the
      design notes ask for it; the member page shows "—" until settlement)
- [ ] How long to keep raw block evidence on mainnet: it's deleted after 4
      rounds at the latest, but a round is only settled around round X+6
      once TIG's 28-day wait is over, so the raw blocks may be gone by then
      (credit records are permanent, so settlement itself isn't affected)
- [ ] Docs: the X+2 rule never holds up reward settlement (rewards arrive
      around X+6); it matters for collateral. Make sure no note suggests
      otherwise

## Backups and recovery

- [x] A nightly database copy in the stack (`pool-compose nightly`, run by a
      systemd timer): checked, kept locally, sent to a second machine when
      one is named (without ever making the pool wait), with a proof tied to
      the database it came from
- [x] Restoring a copy, only ever into an empty database, and practising it
- [x] Taking over on a new server, written in the guide
- [x] Never restoring an old database over a live pool (the restore refuses)
- [ ] A copy of the evidence files not yet in the database (the pending-file
      snapshot), adapted to Docker
- [ ] A Docker-aware backup of the server's settings and secrets
      (`/etc/openpool` and `/root/openpool-deploy.env`), encrypted
- [ ] Up-to-the-minute restores for self-hosted databases (streaming every
      change to the second machine), if nightly isn't enough
- [ ] Rehearse a full takeover on testnet
- [ ] What of BACKUP_OPERATIONS.md and PENDING_EVIDENCE_BACKUP.md (the
      two-host design) still applies; the review is in the to-do notes
      outside the repository

## The Docker stack

- [x] Evidence retention as part of the stack (nightly, after the copy)
- [ ] The health check as part of the stack (it still assumes systemd units)
- [ ] Decide whether each container also gets its own memory limit: today one
      runaway program slows the whole pool instead of being stopped
- [ ] Published images for each release, on GitHub's container registry
      (an organisation package, `ghcr.io/tig-foundation/openpool`, linked to
      the repository), so operators don't build the image themselves
- [ ] Perhaps work out the start heights inside setup rather than in Step 9's
      command

## Release and rollout

- [ ] Update the release check to the moved files (`requirements.txt`,
      `deploy/templates/grant-runtime-observer-privileges.sql`)
- [ ] Push the `docker-stack` branch, review and merge it, tag `v1.0.0`
- [ ] Set the testnet server up again from scratch with the guide, and run the
      steps that couldn't be tested here: the Cloudflare checks (Step 11), the
      free fee credit once TIG testnet moves again (Step 14), and test ETH
      from a faucet (Step 15)
- [ ] First run of the mainnet-only steps: buying ETH and TIG on Base,
      crediting operator TIG, and the first fee top-up through the pool
      (Step 16)
- [ ] A pool already running on mainnet under the old names can't be upgraded
      in place: decide whether one needs moving, and plan it separately if so
- [ ] Worker paired release: call `/api/...` instead of `/api/v2/...` (the
      pool no longer answers the old paths); the three worker tests
      re-enable themselves once the paired worker does
- [ ] Rename the worker's own names in a paired release (`innopool-v2-member`,
      `X-InnoPool-Version`, `install_worker_v2.py`, `POOL_V2_EXECUTION_TOKEN`)
- [ ] Rehearse a worker being interrupted and restarted on a member's machine

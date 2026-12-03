# Work still to do

A running list of what is left before the Docker deployment and its docs are
finished. Tick items off as they are done, and add new ones as they come up.
The [roadmap](ROADMAP.md) covers what the pool itself still lacks; this list is
about the deployment and the documentation.

## Documentation

- [x] One deployment guide for mainnet and testnet ([DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md))
- [x] A simple practice database for testnet, on its own page
- [x] A glossary of the pool's own words, in plain English ([GLOSSARY.md](GLOSSARY.md))
- [x] A note in the README for AI agents, and a "start here" path for people
- [ ] Bring the deployment notes ([MAINNET_DEPLOYMENT.md](MAINNET_DEPLOYMENT.md))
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
- [ ] Glossary: confirm the few definitions the detailed notes don't spell
      out (track, bundle, fuel, OPoW, adoption), which use TIG's general
      meaning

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

## Backups and recovery (a separate section of the guide, later)

- [ ] Backups off the server, and a second server that can take over
- [ ] What of BACKUP_OPERATIONS.md and PENDING_EVIDENCE_BACKUP.md carries over
      to the Docker installation
- [ ] Restore rehearsal, written for the Docker installation
- [ ] Never restoring an old database over a live pool (only forward fixes)

## The Docker stack

- [ ] Evidence retention, the health check and backups as part of the stack
      (left until last, together with backups)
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
- [ ] Rename the worker's own names in a paired release (`innopool-v2-member`,
      `X-InnoPool-Version`, `install_worker_v2.py`, `POOL_V2_EXECUTION_TOKEN`)
- [ ] Rehearse a worker being interrupted and restarted on a member's machine

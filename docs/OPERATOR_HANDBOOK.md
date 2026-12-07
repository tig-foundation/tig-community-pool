# Running the pool: the operator's jobs

This page lists what the operator actually does, when, and where. It is the
plain-English companion to the [owner's guide](original/OWNER_GUIDE.md), which has the
exact clicks and fields. Setting the pool up is in the
[deployment guide](DEPLOYMENT_GUIDE.md); unfamiliar words are in the
[glossary](GLOSSARY.md).

## Your three tools, and one rule

| Tool | What you use it for |
|---|---|
| **The operator page** (`/operator` on the pool's website, opened with the operator token) | Almost everything day to day: reviewing, approving, recording and checking |
| **MetaMask, with the pool wallet** | Every transfer out of the pool: withdrawals, fee top-ups, your own income |
| **The server** (`pool-compose` and the files in `/etc/openpool/`) | Switches, settings, releases, the nightly clean-up. Often a separate server maintainer does this part |

**The one rule: the pool never sends money; you do.** For every payment, the
operator page prepares the exact instructions (recipient, amount, transaction
number), you send it yourself in MetaMask, and then the pool checks that the
transfer really happened. Until it has checked, the money stays set aside.

## At a glance

| Job | How often | Where | Possible from the operator page today? |
|---|---|---|---|
| [Daily check](#every-day-the-daily-check) | Daily | Operator page | Yes |
| [Sort out incoming money](#when-money-comes-in) | When it arrives | Operator page | Yes |
| [Pay a withdrawal](#when-a-member-wants-money-out) | When asked | Operator page, then MetaMask | Yes |
| [Keep fees and gas funded](#keeping-the-pool-funded) | When low | Operator page, then MetaMask | Yes |
| [Spending cap](#keeping-the-pool-funded) | When the budget changes | Operator page | Yes |
| [Members' collateral](#looking-after-members) | When needed | Operator page | Yes |
| [Collect a round's rewards](#every-round-rewards-and-collateral) | Every round | Outside the pool (TIG's reward contract) | No: outside the pool by design |
| [Settle a round, return its collateral](#every-round-rewards-and-collateral) | Every round | Operator page, after earlier steps | **Not yet**: needs a maintainer working in the code |
| [Take your own income](#your-own-income) | When you choose | Operator page, then MetaMask | Yes |
| [Check the health record and last night's clean-up](#every-day-the-daily-check) | Daily | Server | No: `systemctl status openpool-health.service openpool-nightly.service` |
| [Switches, settings, releases, a new server](#server-jobs) | Occasionally | Server | No: server only |

## Before you open the pool

Done once, while setting up; the [deployment guide](DEPLOYMENT_GUIDE.md)
walks through each:

- **Keep new work paused** until everything below is done.
- **Record a spending cap.** Without one the pool spends nothing at all.
- **Fund the pool's running costs:** ETH for gas, and the TIG fee balance
  (free on testnet; a top-up through the pool on mainnet).
- **Switch on members' money, then work**, on the server, in that order.
- **On mainnet:** restart the server once to check everything comes back by
  itself, then open to a few members first and watch one complete money cycle
  before inviting more.

## Every day: the daily check

Open the operator page and **Refresh** (it doesn't update by itself). Look
for:

- **Blocks are being recorded**, with no new **Observation alerts** or gaps.
- **Wallet reconciliation** and **Submission fee funding** both reconciled.
  If either isn't, new work and payments wait by themselves until it is.
- **Operator funds**, **Network fee funds** and the **Submission balance**
  aren't running low.
- **Withdrawal requests** waiting for review, and anything marked
  **uncertain**.
- **Collateral awaiting finalization** that's growing old.

The operator page doesn't show the server's health: disk space, the clean-up and
failed services need the server maintainer (or, later, alerts).

**Check the health record.** On the server,
`systemctl status openpool-health.service` shows whether the last check,
every five minutes, found issues, and
`python3 -m json.tool /var/lib/openpool/health/status.json` lists them under
`issues` ([deployment guide](DEPLOYMENT_GUIDE.md#the-health-check)). It
covers free disk, the services, block collection, the spending cap, the
ledger and the certificate. Nothing is sent to you: someone has to look.

**Check last night's clean-up.** On the server,
`systemctl status openpool-nightly.service` shows whether the nightly
clean-up of old evidence worked
([deployment guide](DEPLOYMENT_GUIDE.md#backups-and-clean-up)). The pool
takes no database backups of its own: the database provider does, or you do
if you host the database yourself.

**Watching the disk is your job.** The pool keeps a copy of every block it
records. The nightly clean-up clears away old copies under the pool's
retention rules, and the health check stops the two block collectors when
less than 25 GiB is left, but adding disk is still up to you: if the disk
fills, the database stops, and the pool with it. Check the free space
regularly (the health record, or `df -h /` on the server) and add disk well
before it runs low. As a
rough guide, measured on mainnet in December 2026, without the clean-up: a
pool with a handful of active benchmarks uses about 8 GiB a month, one with
about 100 about 12–25 GiB a month, and one the size of a big TIG player (about
300) about 65 GiB a month. With the clean-up, blocks are kept for at most four
rounds, so the disk levels off at roughly one month of that.

## When money comes in

- **A member's deposit** from their own registered wallet is credited to them
  automatically once it's final. Nothing to do.
- **Money from an unknown sender** (an exchange, a third party) appears under
  **Wallet reconciliation**. Find out whose it really is, then credit it to
  that member or to operator funding, with the evidence. A transaction hash
  alone doesn't prove who sent it.
- **Your own money for running the pool:** send it from a wallet that is
  **not** registered as a member's, then credit it as **Operator funding**.
- **ETH for gas:** record it with **Record native funding**.

## When a member wants money out

1. The member asks on their page; the amount is set aside at once.
2. You **approve** it (or reject it with a reason).
3. You **prepare the payment**: the pool reserves a transaction number and a
   gas budget and shows the instructions.
4. You **send it in MetaMask** from the pool wallet, exactly as shown.
5. You **check the transfer** with its hash; the pool marks it paid.

If something is **uncertain** (for example the dialog closed mid-way), never
send again: reopen the same payment and check the original transfer. Each
member can have one withdrawal paid every seven days.

## Keeping the pool funded

- **TIG fee balance:** when the Submission balance runs low, prepare a **fee
  top-up** on the operator page, send it in MetaMask, then check it; TIG then
  confirms it. Never top up on TIG's own dashboard: the pool's records would
  no longer match TIG's.
- **Gas:** send ETH from your own wallet and record it.
- **Spending cap:** the most the pool may commit to fees and gas per day (or
  whatever window you choose). Raise it as the pool grows; when it's used up,
  new work simply waits.

## Looking after members

- **Collateral multiplier:** lower it for members you trust (down to 0 for
  none). It only affects their new work.
- **Return collateral early** for a finished benchmark, with a reason, when
  you're sure it's fine; this frees a member who's short of TIG.
- **Pause new work** stops new benchmarks for everyone. There is no way to
  suspend a single member yet.
- Members manage their own execution tokens and workers.

## Every round: rewards and collateral

For each round X, in this order:

1. **Once round X+2 is over, finalize its collateral.** Each benchmark's
   collateral is returned, or forfeited into round X's pot.
2. **Collect round X's rewards from TIG's reward contract**, outside the pool:
   claim, unlock, wait TIG's 28 days, withdraw into the pool wallet.
3. **Record the round's rewards** in the pool: what TIG says it earned, and
   which incoming transfer is that reward.
4. **Settle the round:** preview the split, then **Credit this round**. Members'
   shares land in their available funds, ready to withdraw.

> [!WARNING]
> **Steps 1, 3 and 4 aren't possible from the operator page yet.** The
> **Finalize** and **Credit this round** buttons first need the round's
> report evidence to be sealed, and the rewards to be recorded, and those
> steps exist only inside the pool's code. Until that's built, a maintainer
> has to do them by hand, carefully, in the code. Only rounds with no rewards
> have been settled in production so far. Meanwhile, **Release** (returning
> collateral early) does work from the page. The
> [checklist](CHECKLIST.md#operator-actions-without-a-button) tracks this.

## Your own income

Your operator funds are the fees you've earned plus the money you've put in.
To take some out, use **Operator income → Withdraw operator funds**, then pay
it like any other withdrawal. An **operating reserve** stays behind so the pool
can keep running. Which wallet it goes to, and how big the reserve is, are
server settings.

## Server jobs

Usually for the server maintainer, following your decisions:

- **The main switches:** members' money, new work, submissions and
  settlement. The operator page's Resume button can't override them.
- **Settings:** your income wallet and reserve, the pool's name.
- **Secrets:** replacing the operator token, the TIG API key or the database
  login if one may have leaked (a new operator token takes effect when the
  API restarts).
- **Upgrades** to a new release ([deployment guide, Step 18](DEPLOYMENT_GUIDE.md#step-18-upgrade-to-a-new-release)).
- **Rare one-off commands**, for example changing how many missing blocks a
  round may have, or clearing a conflict between two recordings of a block.
- **Backups:** the pool takes none of its own. The database provider backs
  up the database, or the server maintainer does if it is self-hosted; the
  maintainer also keeps a safe copy of the settings, and moves the pool to a
  new server if the old one is lost
  ([deployment guide](DEPLOYMENT_GUIDE.md#backups-and-clean-up)).
- **The certificate**, before it expires.
- **Disk space:** checking it, and adding disk in good time (see the daily
  check above).

## When something looks wrong

| You see | First, on the operator page | When to call the server maintainer |
|---|---|---|
| A payment or top-up is uncertain | Check the original transfer in MetaMask, then **Check transfer** on the same attempt | The transfer can't be verified, or its transaction number clashes |
| A member's deposit is missing | Refresh after half an hour; look under Wallet reconciliation | The pool didn't see the transfer, or it went to the wrong network or token |
| Workers get no new work | Is new work paused? Does the member have TIG and a free slot? Is fee funding reconciled? | The collectors, the coordinator or a release is failing |
| Gaps, conflicts or a wallet mismatch | **Pause new work** and leave the evidence alone | Missing or conflicting blocks need investigating before resuming |
| The website is down | Check the address and whether the API answers | nginx, the certificate, Cloudflare or the server itself |

Never restore an old backup over a running pool to "undo" something: it would
erase newer money records.

# Glossary

The pool has a vocabulary of its own. This page explains each word in a
sentence or two: what the thing is **for**, not how it is built. The detailed
notes in `docs/` say exactly how each part behaves; this page is for getting
the idea.

Words are grouped by theme. Within a theme, related words sit together.

## Words with more than one meaning

| Word | Meanings |
|---|---|
| **Nonce** | (1) One attempt inside a TIG benchmark (see [TIG's words](#tigs-words-as-the-pool-uses-them)). (2) A wallet's transaction number (see [Payments](#payments)). |
| **Release** | (1) A tested version of the software. (2) Giving held collateral back early. (3) Freeing a work slot. |
| **Worker** | (1) The program a member installs to do pool work. (2) The pool's own background programs. |
| **Hold / held** | (1) Collateral locked for one benchmark. (2) A round or a piece of work kept waiting until there is enough evidence. |
| **Active** | (1) A benchmark TIG has accepted and that now counts. (2) The challenges, algorithms and tracks that TIG currently uses. |
| **Owner / operator** | The same person: the one who runs the pool. The screens say "operator". |

## People and roles

- **Member.** Someone who lends the pool their computers' time and keeps
  money in it. A member is identified by the wallet they sign in with.
- **Operator** (also "owner"). The person who runs the pool: sets the rules
  for collateral, reviews and pays out withdrawals, pays the running costs,
  and takes a 5% fee from each round's rewards.
- **Server maintainer.** Whoever looks after the server and applies the
  operator's decisions to its settings. Often the same person as the
  operator.
- **Player** (also "benchmarker"). Any account taking part in TIG. The whole
  pool is one player: every member's work is submitted under the pool's
  single TIG account.
- **Pool wallet** (also "custody wallet"). The one wallet that holds
  everyone's money and is also the pool's identity at TIG. Only the operator
  can send from it, by hand, in MetaMask; the software never signs anything.

## Members' machines

- **Worker** (also "reference worker"). The program a member installs from
  the pool's Join page. It asks the pool for work, runs it on the member's
  machine and sends back the results.
- **Master.** A member's own program that talks to the pool on their behalf
  and can split one benchmark across several of their machines. The worker
  is one kind of master.
- **Helper.** One of a member's other machines that does part of a
  benchmark for their master. Helpers need no pool login and use no extra
  slot or collateral.
- **Capacity.** How many attempts a member can compute at the same time,
  across all their machines. It's a description of their hardware; it doesn't
  change the size of the work.
- **Execution token.** The pass a member's master uses to get and return
  work. It can't move money, lasts 30 days and can be revoked.
- **Join page.** The page on the pool's website with the connection guide
  and the worker download.
- **Drain.** Letting a running worker finish what it has started and then
  stop, so that it can be updated safely.

## TIG's words, as the pool uses them

- **Block** (also "height"). TIG's regular update, normally one a minute. A
  block's height is its number. The pool counts everything block by block.
- **Round.** A period of about 10,000 blocks, roughly a week. Rewards,
  collateral and settlement are all organised by round.
- **Challenge.** A type of problem TIG sets, for CPUs or GPUs. The pool
  offers every challenge that is active and has an official runtime image.
- **Track.** A variant of a challenge, such as a problem size, with its own
  rankings. The pool supplies settings for every track and TIG picks which
  one a benchmark gets.
- **Algorithm.** A solver for a challenge. The pool picks the most widely
  used one that it can run.
- **Hyperparameters.** Tuning settings for an algorithm. The pool copies them
  from the best-performing example on the network, or uses the algorithm's
  defaults.
- **Benchmark.** One unit of TIG work: running one algorithm on one challenge
  many times. It's what a member receives and is paid for.
- **Nonce.** One attempt within a benchmark. A master can share a
  benchmark's nonces among several machines.
- **Bundle.** A group of a benchmark's nonces. TIG ranks bundles, and the
  ones that rank well earn rewards.
- **Fuel.** An upper limit on how much computing each attempt may use.
- **OPoW.** TIG's ranking of players and their bundles, which decides who
  earns rewards.
- **Adoption.** How widely an algorithm is used across TIG. The pool picks the
  algorithm with the most.
- **Qualifier.** A bundle that ranks high enough to earn rewards at a given
  block. The pool's qualifiers are what members' credit is counted from.
- **Cutoff.** The rank a bundle must reach to qualify. Bundles tied exactly
  at the cutoff share the remaining places equally.
- **Precommit.** The first of three messages to TIG for a benchmark. It
  announces the benchmark and pays its submission fee.
- **Results.** The second message: one fingerprint covering every nonce's
  output, plus each nonce's quality.
- **Sampled nonces** and **proofs.** TIG picks a few nonces to spot-check, and
  the third message proves those nonces' outputs belong to the results.
- **Activation** (a benchmark becoming "active"). TIG accepting a finished
  benchmark as genuine. Only active benchmarks can qualify.
- **Lifetime.** The number of blocks (about 120) a benchmark has to be
  finished and activated. After that it **expires**.
- **Verification failure.** TIG checked a benchmark's proofs and they were
  wrong.
- **Report.** Anyone's public claim that a nonce's result can't be
  reproduced.
- **Arbitration.** TIG's ruling on a report. An **upheld** report means the
  result really couldn't be reproduced, and the member loses that benchmark's
  collateral.
- **Fee balance** (also "submission balance", "fee credit"). The prepaid TIG
  that TIG keeps for the pool's account and takes submission fees from.
- **Top-up.** Paying TIG to refill the fee balance. The TIG is burned in
  exchange for fee credit; it isn't a deposit anyone gets back.
- **Runtime version** and **runtime image.** TIG publishes an official program
  image for each challenge, in numbered versions. The pool's release names one
  runtime version, and members run exactly those images.
- **Compute type.** TIG's name for a class of hardware (for example a
  particular kind of CPU). A member's machines must match the compute type of
  their offer.
- **TokenLocker.** TIG's reward contract. Rewards are claimed, unlocked, wait
  28 days, and only then reach the pool wallet.

## Getting work

- **Offer** (also "work request"). A member saying "I have this much CPU or
  GPU free, give me a benchmark". An offer lapses after about a minute unless
  it's refreshed.
- **Queue.** Offers waiting for the pool to be able to submit. A queued offer
  hasn't used a slot or any money yet.
- **Work selection.** The pool, not the member, chooses the challenge,
  algorithm and settings: it picks the challenge where the pool currently
  has the fewest qualifiers.
- **Reference bundle.** The best-scoring bundle on the network for the chosen
  algorithm and track, whose settings the pool copies.
- **Coordinator.** The pool's program that turns offers into benchmarks:
  it chooses the work, books the money and sends the messages to TIG.
- **Reservation.** The pool booking a benchmark for a member: the member's
  collateral, one of their slots and the operator's fee money are set aside
  together.
- **Slot.** Each member can have at most two unfinished benchmarks at a time,
  CPU and GPU together. A slot is freed when the benchmark becomes active,
  fails or expires; its collateral stays held until later.
- **Whole benchmark.** A benchmark always belongs to exactly one member from
  start to finish; it's never split between members or handed to another.
- **Assignment.** The exact description of the work a member receives:
  settings, algorithm, runtime image and so on. It must be kept unchanged.
- **Handover.** The member's master confirming it received the assignment.
  From that moment the member is responsible for the benchmark, including
  failures anywhere, and only then may computing start.
- **Submission intent.** The pool writes down each message to TIG before it
  sends it, so that nothing is ever sent twice or lost.
- **Uncertain** (also "potentially sent"). A message or payment that may or may
  not have gone out, for example after a timeout. It's never resent; the pool
  waits for evidence of what really happened.
- **Reconcile.** Checking the pool's records against what TIG or the
  blockchain actually shows, especially after something unclear.

## Members' money

- **Available funds.** The part of a member's money that is free: it can be
  withdrawn or put up as collateral.
- **Deposit.** TIG a member sends from their own wallet to the pool wallet.
  It counts as theirs once the transfer is final, about half an hour later.
- **Unattributed.** Incoming money whose owner the pool can't tell, such as a
  transfer from an exchange. It waits for the operator to decide whose it is,
  with evidence. A transaction hash alone doesn't prove ownership.
- **Collateral.** TIG a member puts up for each benchmark they take on. It's
  returned if the work proves good and forfeited if it doesn't.
- **Base collateral.** The full collateral for a benchmark before any
  discount: 10 TIG for each bundle of its largest track.
- **Multiplier.** A number from 0 to 1 the operator sets per member, which
  scales their collateral: 1 is full, 0.5 is half, 0 is none. Changes only
  affect new work.
- **Hold.** The collateral locked for one particular benchmark. It keeps its
  amount even if the member's multiplier changes later.
- **Finalization.** The decision, once disputes are over, to return or
  forfeit a benchmark's collateral.
- **Forfeit.** Collateral lost because the work failed (it never activated, or
  a report against it was upheld). It goes into that round's reward pot,
  shared by everyone.
- **Early release.** The operator choosing to give back part or all of a
  finished benchmark's collateral before finalization, with a reason
  recorded.
- **X+2 rule.** If a benchmark was created in round X, its collateral stays
  held until round X+2 has ended, because reports about round X can still be
  made until then.
- **Withdrawal.** A member asking to take money out. The amount is set aside
  at once; the operator reviews the request and pays it by hand.
- **Withdrawal wallet.** The one address a member's withdrawals go to.
  Changing it needs a signature from the new wallet.
- **Seven-day interval.** A member can have one withdrawal paid every seven
  days.
- **Wallet sign-in.** How a member proves they own their wallet: by signing a
  message. It costs nothing and moves no money. The signed-in session lasts
  15 minutes.

## The operator's money and costs

- **Operator funds.** The operator's own money in the pool: the fees they've
  earned and the money they've put in. It pays the pool's costs, so members
  never do.
- **Operator funding.** Money the operator sends into the pool wallet to run
  the pool. It must come from a wallet that isn't registered as a member's,
  or it would count as that member's.
- **Opening balance.** What the pool wallet already held when the pool
  started, recorded once as the operator's.
- **Submission fee.** What TIG charges for each benchmark, taken from the fee
  balance. Always the operator's cost.
- **Starter credit.** On testnet only: TIG's free 10 TIG of fee balance for a
  new account, recorded once in the pool's books.
- **Gas** (also "native fee", "network fee"). The small amount of ETH every
  transaction on Base costs. Kept separate from TIG in the books.
- **Network fee funds.** The operator's ETH set aside for gas.
- **Fee limit.** The most gas the operator allows one payment or top-up to
  use, set aside before it's sent.
- **Spending cap.** The pool's hard budget: the most it may commit to TIG fees
  and gas within a rolling time window (for example a day), and per attempt.
  With no cap recorded, the pool spends nothing.
- **Operator fee.** The operator's 5% of each round's reward pot.
- **Operating charge.** A charge TIG can take out of the pool's rewards. The
  operator refills it from their own money before members are paid, so it
  never reduces members' rewards.
- **Operator income.** The operator paying their own earnings out to a
  separate **income wallet**, using the same steps as a member's withdrawal.
- **Operating reserve.** A minimum of operator money that payouts can't
  touch, so there is always enough left to run the pool.

## Payments

- **Payment attempt.** Preparing one try at paying out: the pool sets aside
  the money, a transaction number and a fee budget, and shows the exact
  instructions. Nothing is sent yet.
- **Manual send.** The operator makes the actual transfer in MetaMask,
  following the pool's instructions. The pool never signs or sends.
- **Nonce** (transaction number). A wallet's running count of transactions.
  The pool reserves one for each payment or top-up, so two can never collide
  or be paid twice.
- **Check transfer.** Telling the pool which transaction made a payment, so
  it can verify it and mark it paid.
- **Frozen.** Locked so it can't change later: a withdrawal's amount and
  destination, or a payment's route and transaction number.
- **Request key.** A label on a request, so that sending it again returns the
  original instead of creating a duplicate.
- **Plain wallet** (as opposed to a "smart account"). The pool wallet must be
  an ordinary account. One that has been upgraded or delegated to contract
  code can't be used for new payments.

## Rewards and settlement

- **Credit.** A member's measure of contribution: one credit for each of their
  qualifying bundles at each block, added up over the round. Rewards are
  shared in proportion to it.
- **Earnings.** What TIG says the pool earned for a round. They only become
  money the pool can share once real TIG arrives in the pool wallet.
- **Reward receipt.** Reward TIG actually arriving in the pool wallet, which
  the operator records by hand against the right round.
- **Pot.** Everything to share for a round: the rewards received plus any
  forfeited collateral.
- **Settlement.** Splitting a finished round's pot in the pool's books: 5% to
  the operator, the rest to members by credit. Members then withdraw as
  usual. The operator sees a **preview** first and posts it once.
- **Zero-credit round.** A round in which members earned no credit; the whole
  pot goes to the operator.
- **Creation round, reward round, reporting round.** The round a benchmark
  was created in (its collateral belongs there), the round of the block a
  credit was earned in, and the round TIG files reports under.
- **Held round.** A round that can't be settled yet, for example because too
  many of its blocks were never recorded.
- **Missing-block tolerance.** A round may still settle with a few unrecorded
  blocks, each counted as zero credit for everyone. More than 10 raise a
  warning; more than 50 hold the round.
- **Prelaunch waiver.** A one-time, recorded exception for a block missed
  before the pool did any work, stating that it can't have earned the pool
  anything.
- **Seal.** Fixing exactly which TIG report evidence a round's settlement
  relies on, so the result can't shift afterwards.

## The pool's books

- **Ledger.** The pool's own record of who owns which money. Members'
  balances exist only here; on the blockchain there is just the one pool
  wallet.
- **Journal.** One entry in the ledger: a money movement that always balances
  and can never be edited or deleted.
- **Account.** A separate pot in the ledger, such as a member's available
  funds, their collateral, pending withdrawals, or the operator's fee money,
  so that different kinds of money never mix.
- **Correction.** The only way to fix a mistake: a new entry that undoes the
  old one.
- **Append-only.** Records are only ever added, never changed or removed.
- **Base units.** Amounts are stored as whole numbers of TIG's smallest unit
  (TIG has 18 decimal places), so nothing is lost to rounding.
- **Wallet reconciliation.** The regular check that the pool wallet's real
  balances match the ledger. Until it does, new work and payments wait.
- **Fee reconciliation** (also "submission fee funding"). The same check for
  the fee balance at TIG.
- **Finalized.** A blockchain transaction that can no longer be undone. The
  pool only acts on finalized transactions.

## Watching TIG and Base

- **Collector.** One of the pool's programs that watches the outside world
  and records what it sees: **blocks** (every TIG block), **reports** (TIG's
  reports and rulings), **funding** (the fee balance) and **custody** (the
  pool wallet on Base). They never send anything.
- **Capture.** One saved reading of outside data, such as one block.
- **Spool.** A collector's folder on disk, where each capture is saved before
  it goes into the database, so nothing is lost if the database is busy or
  down.
- **Evidence.** The saved captures. The pool keeps them so every credit and
  money decision can be checked again later.
- **Pending evidence.** Captures saved in a spool but not yet in the
  database.
- **Pool-scoped capture.** The pool's lean way of recording a block: only what
  it needs about its own benchmarks, not the whole network.
- **Gap** (also "missing height"). A block the pool never recorded. It stays
  visible as missing; a backup can't recreate it.
- **Conflict.** Two recordings of the same block that disagree. Money actions
  that depend on it wait until it's investigated.
- **Alert.** A warning on the operator page that a later normal reading
  can't clear by itself.
- **Start heights.** The TIG block and the Base block the collectors start
  from, set once on the pool's first start and never changed.
- **Launch round.** The round already under way when the pool started. The
  pool didn't see its beginning, so it can't settle that round completely.

## Storage and retention

- **Lean storage.** The pool's design for keeping as little as it needs:
  only its own data per block, and algorithm downloads fetched directly by
  members instead of stored by the pool.
- **Evidence retention.** The rules for when saved evidence may be deleted:
  only once nothing can still need it, and normally after four rounds (30
  days for wallet and fee evidence). Money and credit records are kept for
  ever.
- **Retention floor.** The point below which evidence may be deleted. It only
  ever moves forward.
- **Tombstone.** What's left of deleted evidence: enough to show it existed,
  so links to it don't break.
- **Compact copy.** A much smaller replacement for an old, bulky block
  recording, made before the original is deleted.

## Controls and switches

- **Pause new work** and **Resume new work.** The operator's button for
  stopping new benchmarks. Work already handed out carries on.
- **Switches** (`funds_enabled`, `work_enabled`, `settlement_enabled`,
  `submissions_enabled`). Settings on the server, all off at first, that
  decide whether the pool handles members' money, hands out work, settles
  rounds and sends to TIG. The pause button can't override them.
- **Reconciliation gate.** New work and payments stop by themselves whenever
  the wallet or fee checks aren't up to date. Resuming can't lift this.
- **Capabilities.** The pool's public summary of how it is set up and whether
  it's taking work. Workers read it first.
- **Health check.** The pool's regular self-check: freshness, gaps, the
  ledger, backups, certificates and how much of the spending cap is used.
- **Pilot.** An optional, locked-down testnet trial with two members on one
  machine and a fixed total budget.
- **Slice** (`openpool.slice`). The shared budget of processor and memory
  (1.5 cores, 2 GB) that all of the pool's programs run inside, so they can't
  take over the server.

## Releases and deployment

- **Release.** A tested, fixed version of the pool's software, named by a
  tag such as `v1.0.0`. Changing the pool's code means installing a new
  release.
- **Paired release.** A pool release and the worker release that goes with
  it, published together so members install a matching worker.
- **Release manifest.** The record, served by the pool, that names the pool
  and worker versions, the runtime version and the fingerprint of the worker
  installer. Members' installers check it.
- **Image.** A packaged program for Docker. The pool's image holds the whole
  pool; nginx and PostgreSQL come as ready-made images.
- **Stack.** All of the pool's containers, started and stopped together by
  Docker Compose.
- **`pool-compose`.** The pool's command for running the stack.
  `pool-compose setup` writes the settings files from your settings file.
- **Settings file** (`/root/openpool-deploy.env`). The one small file of your
  own choices from which setup writes every other setting.
- **Database login line** (`database-dsn`). The one line that tells the pool
  where its database is and how to log in.
- **First start.** The pool's very first start, the only time it may set up
  an empty database. You say so explicitly, so an empty database is never
  mistaken for a working pool's.
- **Volume.** A storage area Docker looks after, where the pool keeps what it
  writes itself. Created once by the operator, never deleted by the stack.
- **Website and API addresses.** The pool has two web addresses: one for the
  website that people open, and one for the API that workers and the website
  talk to.
- **Origin certificate.** The certificate that secures the connection between
  Cloudflare and the pool's server. Visitors see Cloudflare's own certificate.
- **Operator page.** The pool website's control panel for the operator.
- **Operator token.** The password for the operator page.
- **TIG API key.** The password the pool's coordinator uses to submit to TIG
  in the pool wallet's name.

## Hosts and backups

- **Primary host.** The server the pool runs on.
- **Recovery host.** A second server, elsewhere, that keeps verified backups
  so the pool can be rebuilt if the primary is lost. Its own pool programs
  stay switched off.
- **Base backup.** A complete copy of the database, taken daily.
- **WAL** (write-ahead log). The running list of every change to the database
  since the last base backup, sent to the recovery host as it happens, so a
  restore can be brought right up to date.
- **Pending-file snapshot.** A frequent copy of the spool files that aren't in
  the database yet, so they survive too.
- **Restore rehearsal.** A practice restore into a throwaway database, to
  prove the backups really work.
- **Takeover.** Moving the pool to the recovery host by hand after a failure.

# API endpoints

Every route the pool's API serves (`openpool/api.py`), grouped by who calls it.
The API answers on `https://<API_HOST>`; the website pages are served on
`https://<POOL_HOST>`.

**Authentication**

- **Operator**: `Authorization: Bearer <OPENPOOL_OPERATOR_TOKEN>`. A wrong
  token returns 403.
- **Member session**: the bearer token from signing in with the member's
  wallet.
- **Member (any)**: a wallet session or an execution token.
- **Worker**: an execution token plus the `X-InnoPool-Version` header. A
  wrong or missing header returns 426.

## Public (no login)

| Method | Path | What it does |
|---|---|---|
| GET | `/`, `/operator`, `/join` | Member page, operator page, worker install page |
| GET | `/assets/{name}`, `/assets/{digest}/{name}` | Website files |
| GET | `/api/v2/capabilities` | What this pool offers and has enabled (network, switches, challenges) |
| GET | `/api/v2/release` | The paired pool and worker release |
| GET | `/api/v2/runtime-images` | Pinned TIG runtime image per challenge |
| GET | `/api/v2/install-worker` | Download the worker installer |
| GET | `/api/v2/worker-installation` | Worker installation instructions |
| GET | `/api/v2/artifacts/{digest}` | Public algorithm archive |
| POST | `/api/v2/auth/challenges` | Get a message to sign with a wallet |
| POST | `/api/v2/auth/sessions` | Exchange the signed message for a session token |

## Member: logged in with a wallet or token

| Method | Path | Login | What it does |
|---|---|---|---|
| POST | `/api/v2/auth/execution-tokens` | bearer | Create an execution token for a worker |
| GET | `/api/v2/auth/execution-tokens` | wallet session | List execution tokens |
| POST | `/api/v2/auth/execution-tokens/{id}/revoke` | wallet session | Revoke an execution token |
| POST | `/api/v2/auth/revoke` | bearer | Sign out (revoke the token you're using) |
| POST | `/api/v2/member/withdrawal-wallet/challenges` | wallet session | Message to sign to change the payout wallet |
| POST | `/api/v2/member/withdrawal-wallet` | wallet session | Change the payout wallet |
| GET | `/api/v2/member/balance` | member | Balances |
| GET | `/api/v2/member/dashboard` | member | Everything the member page shows |
| GET | `/api/v2/member/journal` | member | The member's ledger entries |
| GET | `/api/v2/member/withdrawals` | member | The member's withdrawals |
| POST | `/api/v2/withdrawals` | wallet session | Request a withdrawal |
| POST | `/api/v2/withdrawals/{id}/cancel` | wallet session | Cancel an unsent withdrawal |

## Worker: execution token and version header

| Method | Path | What it does |
|---|---|---|
| POST | `/api/v2/work-requests` | Offer capacity and ask for a benchmark |
| GET | `/api/v2/work-requests/{id}` | Status of a work request |
| POST | `/api/v2/work-requests/{id}/refresh` | Keep a work request alive |
| GET | `/api/v2/benchmarks/{id}` | Status of an assigned benchmark |
| POST | `/api/v2/benchmarks/{id}/acknowledge` | Confirm the handover of a benchmark |
| POST | `/api/v2/benchmarks/{id}/results` | Upload results |
| POST | `/api/v2/benchmarks/{id}/proofs` | Upload proofs |

## Operator: operator token

All operator paths start with `/api/v2/operator/`. "Button" is the control on
the operator page that calls the route; "—" means the route has no button.

| Method | Path | Button | What it does |
|---|---|---|---|
| GET | `dashboard` | Refresh | The operator page's main data |
| GET | `custody` | Refresh | Wallet reconciliation |
| GET | `funding` | Refresh | Submission fee funding |
| GET | `spending` | Refresh | Spending cap and the use of its window |
| GET | `withdrawals` | Refresh | Withdrawal review list |
| GET | `income` | Refresh | Operator income |
| GET | `pilot` | — | Testnet pilot status |
| POST | `custody/receive-token` | Record TIG receipt | Verify and record an incoming TIG transfer |
| POST | `custody/receive-native` | Record native funding | Verify and record incoming ETH for gas |
| POST | `custody/attribute-deposit` | Credit member / Operator funding | Assign an unattributed receipt |
| POST | `controls/new-work` | Pause / Resume new work | Pause or resume new work |
| POST | `spending-cap` | Set spending cap | Record a new spending cap |
| POST | `members/{member_id}/multiplier` | Edit multiplier | Set a member's collateral multiplier |
| POST | `topups` | Prepare fee top-up | Reserve a TIG fee top-up |
| GET | `topups/{id}` | Check transfer | Top-up payment instructions |
| POST | `topups/{id}/reconcile` | Check transfer | Verify the top-up transfer |
| POST | `topups/{id}/confirm` | Check TIG credit | Confirm TIG credited the top-up |
| POST | `withdrawals/{id}/approve` | Approve | Approve a withdrawal |
| POST | `withdrawals/{id}/reject` | Reject | Reject a withdrawal |
| POST | `withdrawals/{id}/begin` | Prepare payment | Reserve the nonce and gas budget |
| GET | `withdrawal-attempts/{id}` | Check transfer | Payment instructions |
| POST | `withdrawal-attempts/{id}/reconcile` | Check transfer | Verify the payment transfer |
| POST | `withdrawal-attempts/{id}/recover-sponsored` | — | Recover a sponsored (relayed) payment |
| POST | `income/withdrawals` | Withdraw operator funds | Request an operator income withdrawal |
| POST | `collateral/{id}/release` | Release | Return collateral early |
| POST | `benchmarks/{id}/return-unhanded-collateral` | — | Return collateral for work never handed over |
| POST | `collateral/{id}/finalize` | Finalize | Finalize a hold (needs `settlement_enabled` and a seal) |
| GET | `rounds/{n}/preview` | Preview | Preview a round's allocation (needs a seal) |
| POST | `rounds/{n}/settle` | Credit this round | Credit a round (needs `settlement_enabled` and a seal) |

**Errors:** 400 bad input · 401 not logged in · 403 wrong operator token ·
409 refused by a rule (for example not reconciled, or no seal) · 426 wrong
worker version · 503 feature switched off or not configured.

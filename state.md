# OrderSir implementation state

**Read this file first in every new implementation session.** The [implementation plan](docs/superpowers/plans/2026-11-30-ordersir-implementation.md) contains ticket scope, specs, acceptance checks and commit messages. This ledger records actual progress. The [MVP](docs/MVP.md) controls release scope. The [design spec](docs/DESIGN.md) and [reference images](design-inspo/) guide every frontend ticket.

## Current checkpoint

- The three demo roles and staff PIN login are live on `main`. The OS-04 public clean-clone run passed on a new database with all optional keys absent.
- **Next actions:** OS-05 and OS-06 are claimed. Build the reviewed first-order flow in paired API and web tickets. The live OS-06 browser check depends on OS-05.
- **Release gate:** Keyless Compose boot on port 3000 and a reviewed draft visible live in the kitchen. The team reported a 30 November 2026 EOD IST deadline. Check the team dashboard for the exact cutoff and brief.

## How to resume a ticket

1. Check the latest remote `main`, this ledger, and any linked PR for updates. Read only your ticket, the plan’s working agreement and contract, and the specs named by that ticket. Web agents also read [DESIGN.md](docs/DESIGN.md), inspect the [references](design-inspo/) and apply its three skills.
2. Confirm all start blockers are merged. Check for an existing branch or PR for the ticket before branching. Coordinate the claim with the lead, then create or resume the listed branch in its own checkout or worktree. If a matching branch or PR already exists, use it and pick up from its recorded next step.
3. Work within one ticket and use the shared contract and fixtures for the other side. Run the ticket’s acceptance checks. Note live verification dependencies separately from start blockers. Rebase or merge from `main` and rerun checks affected by intervening changes before landing the PR.
4. Commit with the ticket’s message, push with your own account, and open a PR to `main` using the [review workflow](docs/superpowers/plans/2026-11-30-ordersir-implementation.md#working-agreement). Include the handoff below in the PR description. If stopping before a PR, send the same handoff to the lead with the branch and last commit. Keep account details, provider credentials and recordings private.
5. The lead maintains this file on `main` and serializes ledger edits, using a ledger-only PR if branch rules require one. Check the feature branch and PR for developments newer than this file. The lead marks `MERGED` only after GitHub confirms the merge and records the landing SHA. Update dependent rows when their blockers clear.

**Statuses.** `TODO` = ready to claim. `BLOCKED` = at least one start dependency or an external blocker remains. `IN_PROGRESS` = claimed. `REVIEW` = PR open, including any remaining live check. `MERGED` = landed on `main`.

## Ticket ledger

| Ticket | Owner | Branch | Start blockers | Live check before merge | Status | PR / landing SHA |
| --- | --- | --- | --- | --- | --- | --- |
| [OS-01](docs/superpowers/plans/2026-11-30-ordersir-implementation.md#os-01-scaffold-the-project-and-freeze-the-shared-contract) | Lead | `chore/os-01-project-scaffold` | 48cf8e9 | — | MERGED | [#1](https://github.com/sujal-suhaas/ordersir/pull/1) / [462d765](https://github.com/sujal-suhaas/ordersir/commit/462d765) |
| [OS-02](docs/superpowers/plans/2026-11-30-ordersir-implementation.md#os-02-open-a-seeded-restaurant-through-the-api) | Backend | `feat/backend/os-02-demo-access` | OS-01 | — | MERGED | [#2](https://github.com/sujal-suhaas/ordersir/pull/2) / `9586fc1` |
| [OS-03](docs/superpowers/plans/2026-11-30-ordersir-implementation.md#os-03-enter-the-three-demo-views-from-the-browser) | Frontend | `feat/frontend/os-03-demo-entry` | OS-01 | OS-02 | MERGED | [#3](https://github.com/sujal-suhaas/ordersir/pull/3) / `f814f09` |
| [OS-04](docs/superpowers/plans/2026-11-30-ordersir-implementation.md#os-04-prove-the-keyless-launch-from-a-clean-clone) | Lead | `test/os-04-keyless-launch` | OS-01, OS-02, OS-03 | — | MERGED | [#4](https://github.com/sujal-suhaas/ordersir/pull/4) / `51d80ec` |
| [OS-05](docs/superpowers/plans/2026-11-30-ordersir-implementation.md#os-05-confirm-the-first-reviewed-order-through-the-api) | Backend | `feat/backend/os-05-first-ticket` | OS-04 | — | IN_PROGRESS | — |
| [OS-06](docs/superpowers/plans/2026-11-30-ordersir-implementation.md#os-06-review-and-send-the-first-order-in-the-browser) | Frontend | `feat/frontend/os-06-first-ticket` | OS-04 | OS-05 | IN_PROGRESS | — |
| [OS-07](docs/superpowers/plans/2026-11-30-ordersir-implementation.md#os-07-change-orders-and-close-the-table-through-the-api) | Backend | `feat/backend/os-07-ticket-lifecycle` | OS-05 | — | BLOCKED | — |
| [OS-08](docs/superpowers/plans/2026-11-30-ordersir-implementation.md#os-08-manage-a-changed-order-through-the-browser) | Frontend | `feat/frontend/os-08-ticket-lifecycle` | OS-06 | OS-07 | BLOCKED | — |
| [OS-09](docs/superpowers/plans/2026-11-30-ordersir-implementation.md#os-09-turn-stored-audio-into-a-reviewable-draft) | Lead | `feat/voice/os-09-recording-to-draft` | OS-05, OS-06 | — | BLOCKED | — |
| [OS-10](docs/superpowers/plans/2026-11-30-ordersir-implementation.md#os-10-capture-and-correct-speech-from-the-waiters-device) | Frontend | `feat/frontend/os-10-capture-and-review` | OS-06 | OS-09 | BLOCKED | — |
| [OS-11](docs/superpowers/plans/2026-11-30-ordersir-implementation.md#os-11-rehearse-and-package-the-hackathon-submission) | Lead | `docs/os-11-hackathon-submission` | OS-04 through OS-10 | — | BLOCKED | — |

## Session handoffs

Keep the latest durable handoff for each active or blocked ticket here, with PR links for deeper history. Add a release checkpoint when OS-04 and OS-11 land. For unexpected blockers, record the missing input, who owns it, and the first action to take when it clears.

```text
Ticket and timestamp (UTC):
Status and owner:
Branch, last commit SHA and PR:
What changed and where:
Contract changes or decisions:
Verification command, result and evidence:
Remaining checks or blockers:
Next action:
```

### OS-01 · 2026-11-30 00:16 UTC · MERGED

The lead's branch head `c431d9b` landed as `462d765` via [PR #1](https://github.com/sujal-suhaas/ordersir/pull/1). The [OpenAPI contract](contracts/v1.openapi.json), 22 example responses, generated TypeScript client and [Python draft interface](apps/api/app/service/draft_contract.py) are ready for both feature owners. Provider configuration distinguishes missing keys from outages. The client sends recorded files as multipart data.

Verification on the PR head with no `.env`:

- `docker compose config --quiet` and `docker compose up --build -d --wait` passed. Both services were healthy, only app port 3000 was published, and the readiness endpoint returned `{"status":"ok"}`. Chromium rendered the OrderSir heading without page errors. The served stylesheet included the expected Tailwind utility.
- API `python -m pytest -p no:cacheprovider -q` passed 13 tests. Ruff passed. The web build, typecheck, lint and both Playwright multipart request tests passed. Regeneration reproduced the checked-in TypeScript types.
- The first runnable screen is the scaffold. Demo logins and seeded role screens belong to OS-02 and OS-03, followed by the clean-clone acceptance run in OS-04.

### OS-02 to OS-04 · 2026-11-30 · MERGED

- **OS-02.** PostgreSQL 16 full API suite passed 23 tests. Coverage includes repeatable seed, 40 dishes and eight tables, role and tenant isolation, login/refresh/logout, disabled demo mode and role deep links.
- **OS-03.** Five fixture browser journeys passed, plus two upload serialization tests. The packaged app passed all four live entry journeys on OS-02. Visual checks covered 360–1280 px layouts, keyboard focus, touch targets and reduced motion.
- **OS-04.** Fresh public checkout at `2c1a85d`, no `.env`, new Compose volumes. `python scripts/check_launch.py` with installed Edge Chromium completed successfully. Both containers were healthy. Port 3000 served OrderSir, health returned `{"status":"ok"}` and all three provider states were keyless. Four live browser journeys passed in 13.7 seconds. Demo roles and normal waiter PIN are documented in the [README](README.md).

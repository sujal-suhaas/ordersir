# OrderSir implementation state

**Read this file first in every new implementation session.** The [implementation plan](docs/superpowers/plans/2026-11-30-ordersir-implementation.md) contains ticket scope, specs, acceptance checks and commit messages. This ledger records actual progress. The [MVP](docs/MVP.md) controls release scope. The [design spec](docs/DESIGN.md) and [reference images](design-inspo/) guide every frontend ticket.

## Current checkpoint

- The public [Railway URL](https://ordersir-production.up.railway.app) currently serves the keyless judge demo with one-tap roles. Local Docker Compose also offers demo access. The [Railway setup guide](docs/RAILWAY.md) covers provider variables and switching back to staff-only access.
- All eleven implementation tickets have merged. The public release at [31d56b4](https://github.com/sujal-suhaas/ordersir/commit/31d56b4) contains the [searchable pitch PDF](docs/OrderSir-pitch.pdf), [judge walkthrough](README.md#try-a-keyless-order), reviewed voice and keyless flows, kitchen acknowledgment and explicit table closure.
- **Next actions:** Team lead can submit the public repository and PDF through the team dashboard. For human validation, rehearse with consenting teammates and optional live provider keys, compare with paper, and delete volunteer clips after judging.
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
| [OS-05](docs/superpowers/plans/2026-11-30-ordersir-implementation.md#os-05-confirm-the-first-reviewed-order-through-the-api) | Backend | `feat/backend/os-05-first-ticket` | OS-04 | — | MERGED | [#5](https://github.com/sujal-suhaas/ordersir/pull/5) / `2d5f795` |
| [OS-06](docs/superpowers/plans/2026-11-30-ordersir-implementation.md#os-06-review-and-send-the-first-order-in-the-browser) | Frontend | `feat/frontend/os-06-first-ticket` | OS-04 | OS-05 | MERGED | [#6](https://github.com/sujal-suhaas/ordersir/pull/6) / `94a5847` |
| [OS-07](docs/superpowers/plans/2026-11-30-ordersir-implementation.md#os-07-change-orders-and-close-the-table-through-the-api) | Backend | `feat/backend/os-07-ticket-lifecycle` | OS-05 | — | MERGED | [#7](https://github.com/sujal-suhaas/ordersir/pull/7) / `4cf7b5f` |
| [OS-08](docs/superpowers/plans/2026-11-30-ordersir-implementation.md#os-08-manage-a-changed-order-through-the-browser) | Frontend | `feat/frontend/os-08-ticket-lifecycle` | OS-06 | OS-07 | MERGED | [#8](https://github.com/sujal-suhaas/ordersir/pull/8) / `cba1dd2` |
| [OS-09](docs/superpowers/plans/2026-11-30-ordersir-implementation.md#os-09-turn-stored-audio-into-a-reviewable-draft) | Lead | `feat/voice/os-09-recording-to-draft` | OS-05, OS-06 | — | MERGED | [#9](https://github.com/sujal-suhaas/ordersir/pull/9) / `7942f04` |
| [OS-10](docs/superpowers/plans/2026-11-30-ordersir-implementation.md#os-10-capture-and-correct-speech-from-the-waiters-device) | Frontend | `feat/frontend/os-10-capture-and-review` | OS-06 | OS-09 | MERGED | [#10](https://github.com/sujal-suhaas/ordersir/pull/10) / `174dd0d` |
| [OS-11](docs/superpowers/plans/2026-11-30-ordersir-implementation.md#os-11-rehearse-and-package-the-hackathon-submission) | Lead | `docs/os-11-hackathon-submission` | OS-04 through OS-10 | — | MERGED | [#11](https://github.com/sujal-suhaas/ordersir/pull/11) / `31d56b4` |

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

### OS-05 and OS-06 · 2026-11-30 · MERGED

- **OS-05.** Backend PR [#5](https://github.com/sujal-suhaas/ordersir/pull/5) landed as `2d5f795`. The full API suite passed 91 tests against PostgreSQL 16. It covers concurrent starts and confirmations, draft visibility, edited instructions, authenticated socket delivery and restaurant isolation. The [evaluation corpus](eval/first-orders.tsv) includes 63 synthetic English, Hindi, Telugu and mixed-language text examples. These exercise menu extraction. Speech recognition accuracy still needs a volunteer audio evaluation.
- **OS-06.** Frontend PR [#6](https://github.com/sujal-suhaas/ordersir/pull/6) landed as `94a5847`. The packaged build on a fresh Compose volume passed four live entry checks and all three [first-ticket browser journeys](apps/web/e2e/first-ticket.spec.ts). Kitchen remained empty during review, then displayed Chicken Lollipop ×2 with “Sauce on the side” and Chicken Biryani ×1. The first confirmation committed with its response dropped. A same-key retry returned the original ticket. Ambiguous biryani required a choice and manual entry produced an editable draft.
- The fixture suite passed all ten checks. Web lint, typecheck and production build passed. Browser review covered 360, 390, 1024 and 1280 px widths, touch targets, keyboard focus and reduced motion. The lead-account approvals were automated.
- Rebuilt the merged app from the project root with no runtime `.env`. The root Compose project serves port 3000 using new volumes, both services are healthy, all optional provider states are keyless and its four live entry checks passed. The ordering tests ran on a separate disposable database, leaving the root demo tables available. Voice capture, ticket changes and the final submission PDF remain open.

### OS-07 and OS-08 · 2026-11-30 · MERGED

Backend [PR #7](https://github.com/sujal-suhaas/ordersir/pull/7) passed 98 tests on PostgreSQL 16, including English, Hindi and Telugu replacements, quantity and instruction changes, stale ticket recovery and reuse of a closed table. Frontend [PR #8](https://github.com/sujal-suhaas/ordersir/pull/8) passed 11 fixture checks. The packaged two-browser journey on its disposable database passed in 10.2 seconds. A Preparing change required waiter acknowledgment, survived kitchen disconnect and reload, and remained highlighted until the kitchen acknowledged it. The waiter saw the Served status and closed the table. Browser review also verified focus return, Escape and reduced motion.

### OS-09 and OS-10 · 2026-11-30 · MERGED

- [PR #9](https://github.com/sujal-suhaas/ordersir/pull/9) passed 109 tests on PostgreSQL 16.9, including real FFmpeg normalization, simulated vendor transport failures, retry deduplication, private playback with Range, owner deletion and superseded-draft rejection. Sarvam, Gemini and remote Supabase were tested with simulated responses.
- [PR #10](https://github.com/sujal-suhaas/ordersir/pull/10) passed all 13 fixture checks and two packaged voice journeys on the final UI. A synthetic browser microphone produced actual audio, playback succeeded after a dropped upload reply and reload, and a corrected transcript changed the draft before confirmation. Mic denial still allowed a sample order. At 360 and 390 px the recording action stayed in place, focus followed the queued clip, saved recording and player, and reduced motion kept the timer visible. All PR approvals in this delivery were automated under the lead account.

### OS-11 · 2026-11-30 · MERGED

- **Judge launch.** Clone the public repo and run `docker compose up --build`. Open `http://localhost:3000`. A clean public checkout of runtime commit `174dd0d` with fresh volumes and no runtime `.env` or provider keys passed `python scripts/check_launch.py`. Build plus startup took 72.6 seconds. Both services were healthy and all four live entry checks passed. Then `npm run test:e2e -- first-ticket.spec.ts ticket-lifecycle.spec.ts voice-capture.spec.ts --workers=1` passed six live journeys in 21.1 seconds. Release `31d56b4` adds the pitch, walkthrough, env comments, Git PDF handling and ledger; the app source, container and Compose definitions match the rehearsed runtime.
- **Delivery and persistence.** With two Edge browser contexts on localhost, elapsed times from the waiter’s click to the kitchen displaying a correct card were 621.7, 263.6, 251.0, 255.7 and 440.4 ms (median 263.6 ms, five synthetic sample orders). Each preserved Chicken Lollipop ×2, its edited instruction and Chicken Biryani ×1. A subsequent Preparing replacement and kitchen acknowledgment survived an app-container restart; fresh logins recovered all five tickets from the same database volume. Measured at OS-08 build `cba1dd2`. Recording, transcription and waiter review time are outside that interval.
- **Pitch and limitations.** The five-page PDF in [PR #11](https://github.com/sujal-suhaas/ordersir/pull/11) was rendered, visually inspected, text-extracted and fetched from the public release. The browser used synthetic microphone audio; external Sarvam, Gemini and Supabase calls used simulated transports in the API suite. No volunteer audio was collected. Speech accuracy in noise, paper comparison, training time, food waste and restaurant outcomes remain unmeasured. The hackathon portal submission is a team action.

### Railway production · 2026-11-30

- [PR #12](https://github.com/sujal-suhaas/ordersir/pull/12) landed as `27dd2e0`. Railway deployed this commit from GitHub `main` to [OrderSir](https://ordersir-production.up.railway.app) with a private PostgreSQL service, a persistent audio volume and the app health check. The lead-account approval was automated.
- All 113 API tests passed against local PostgreSQL. The public deployment returned 403 for demo login, 401 for the built-in demo PIN and unauthenticated data endpoints, and 404 for interactive API docs. Browser checks verified the production staff form, redirect from the protected kitchen page, and one-tap waiter entry in local mode.
- Production provider credentials are operator-managed. Create the restaurant and its first non-demo staff accounts from the app service shell using the [deployment guide](docs/RAILWAY.md). The live authenticated waiter-to-kitchen flow still needs a check once those accounts exist.

### Railway judge demo

- [PR #13](https://github.com/sujal-suhaas/ordersir/pull/13) landed as `26b146f` and deployed successfully on Railway with `HOSTED_DEMO_MODE=true`. The lead-account approval was automated. All provider keys were absent during hosted verification.
- All 114 PostgreSQL API tests passed. The public HTTPS deployment passed four entry journeys and the waiter-to-kitchen lifecycle check, including a confirmed sample, a Preparing replacement, kitchen reconnect and acknowledgment, and table closure.

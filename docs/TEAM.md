# OrderSir team plan

The team lead owns `main` at [sujal-suhaas/ordersir](https://github.com/sujal-suhaas/ordersir). The repository is public. The private roster is recorded locally in `.env.team.local`. Start each agent session with [`state.md`](../state.md).

| Owner | Branch | Owns | Handoff |
| --- | --- | --- | --- |
| Frontend teammate | `feat/frontend/os-*` | `apps/web/`. Build the demo login, mobile waiter flow, review and recording controls, kitchen board, and read-only admin view. | Use shared contract fixtures and the [design spec](DESIGN.md) with its references. Own browser smoke tests and verify each feature against the live API. |
| Backend teammate | `feat/backend/os-*` | `apps/api/`. Build identity, sessions, reviewed drafts, ticket state and real-time events. Own the shared deterministic parser in OS-05 and extend its context rules with OS-07. | Review the OpenAPI contract and response examples. Own server tests for confirmation, concurrency, tenant boundaries and event delivery. |
| Team lead | Ticket-specific delivery and voice branches | Project structure and contract freeze, audio/provider adapters, Docker, README, integration checks, pitch and submission. | Agree on the draft and provider boundaries with both teammates. Run keyless and live demos, maintain the ledger and merge PRs. |

## Merge order

1. The lead creates the first commit on `main` with the planning handoff. OS-01 scaffolds the project and freezes the contract with both teammates. OS-02 through OS-04 qualify the keyless Docker launch before feature work.
2. Follow the branch, blocker and merge conditions in the [implementation plan](superpowers/plans/2026-11-30-ordersir-implementation.md). Build and test the keyless order flow before live voice. Run the [acceptance checks](MVP.md#acceptance-checks) from a fresh checkout and record actual results in the ledger.
3. Each teammate pushes from their own account and opens a PR into `main`. The lead approves eligible PRs and merges. Follow the plan’s reviewer rule when GitHub requires independent approval of lead-authored PRs.

## GitHub and local credentials

- Invite the two GitHub usernames through the repository’s **Settings → Collaborators**. After accepting, each teammate uses their own GitHub session or SSH key to push. The lead uses their own account for integration commits and merges. Each teammate sets their own Git author name and GitHub no-reply email or verified email locally. [Inviting collaborators](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/repository-access-and-collaboration/inviting-collaborators-to-a-personal-repository)
- Keep the roster and any account-specific details out of commits, pull requests, the pitch, Docker and the runtime `.env.example`. Leave team token fields empty for ordinary collaborator pushes. Any delegated automation should use its own narrowly scoped credential held in a credential manager. [Keeping API credentials secure](https://docs.github.com/en/rest/authentication/keeping-your-api-credentials-secure)

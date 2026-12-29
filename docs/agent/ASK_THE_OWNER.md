# When to stop and ask

Open an issue labelled `needs-owner`: what is needed, why, exact steps for the owner, cost, what is blocked,
and what can continue meanwhile. Also put it in the status report. Never work around it or simulate it.

Always ask for: merges; protected files; new dependency or paid service; credentials or accounts
(GitHub, PyPI, crates.io, npm, GHCR, IdP, secret manager, model API keys); hardware time; anything
destructive or published externally; licence, legal or trademark; ABI or language semantics; dropping or
changing an acceptance criterion; design partners and pilots.

Never ask for secrets in an issue or chat. The owner sets them as environment or CI secrets.

## Likely needs
| Need | For |
| --- | --- |
| Branch protection, bot account, limited token | before any agent writes code |
| Model access or a local model | live-agent evaluation (U14) |
| Machine that can run 24-72 h, and a cluster (kind is enough to start) | U4, U13 |
| External human security reviewer | U11; agents cannot substitute |
| 2 pilot teams | Gate A |
| Publishing accounts and signing setup | U3 |

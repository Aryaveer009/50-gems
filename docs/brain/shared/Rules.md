# Rules

Owner: both
Source files: docs/plan.md sections 3 and 8
Last checked: 2026-12-16

## The 10 safety rules that must never be broken [docs]
1. Paper trading is the default. Real money needs the account owner's explicit setting and confirmation, broker authorisation and independent risk approval.
2. No AI agent or management agent can override or loosen a hard risk limit.
3. No trade if market data is stale, risk checks fail, the broker connection is uncertain, an order's status cannot be verified or information is missing.
4. An order accepted by a broker is not a filled order. Always read the status back.
5. Protect against duplicate orders, handle retries and lost connections, and keep an emergency kill switch. Only the account owner releases it, by typing it themselves.
6. No keys, tokens or passwords in source code, in the project folder or in the browser. They live in a `.gems` folder in the user's home folder.
7. Never invent prices, results, performance, confidence or agent messages. Label sample data clearly.
8. The screens never enforce money rules. The server and execution do.
9. Never scrape the National Stock Exchange website, and never build in a tool that collects data that way.
10. The first real money needs the owner's authorisation, a very small limit and their approval of every order.

## How we work together [docs]
- Private GitHub repository. Nobody pushes straight to `main`: work on a branch, open a pull request, and the other person approves it.
- Change only your own half. If you need something in the other half, write the request for your partner instead of editing it.
- Both must agree on: the trade idea format, `config/risk.yaml`, storage changes and code both halves share.
- Keys, holdings files and downloaded price data never go into git.
- Commit with your own name and email, with no AI co-author or attribution.
- At the end of each work session, add a few lines to `docs/progress-A.md` or `docs/progress-B.md` (your half only).

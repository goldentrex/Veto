# DISCLAIMER

**VETO is a paper-trading research project built for the Moomoo x Qoder AI Paper Trading Agent
Challenge (Nov 2026). It is NOT financial advice, NOT a live trading system, and NOT a
solicitation to buy or sell any security.**

- **Virtual funds only.** All trading is simulated in a Moomoo paper-trading account starting
  with USD 100,000 of virtual money. No real capital is at risk. No live-trading, crypto or
  futures tools are used — not even to read.
- **Competition account is read-only during the build.** The dedicated "Qoder AI Trading Agent
  Challenge" account is never sent orders by the overnight build. Any test orders are limited to
  1 share of SPY/QQQ on a *separate* practice account and are cancelled/closed immediately.
- **No performance claims are real until measured.** Any Sharpe, return, drawdown or "capital
  saved" figure shown in the cockpit UI (`src/`) is **mock/placeholder data** from the initial
  scaffold and must NOT be interpreted as results. The dashboard is wired to real ledger/state
  data in a later step (prompt 03). Backtest numbers in `docs/backtest-report.md` are historical
  simulations on limited out-of-sample data, explicitly labelled, and are not predictions.
- **Markets involve risk.** Simulated results do not account for all real-world frictions
  (liquidity, partial fills, slippage, halts, corporate actions). Past/backtested performance is
  not indicative of future results. Strategies can and do lose money.
- **Human approval required.** In stage 1 every order requires explicit human approval. The
  deterministic risk gate (`scripts/risk_gate.py`) fail-closes: missing evidence, an unpinned
  account, or a stale quote ⇒ HOLD/VETO, never an automatic order.
- **No warranty.** Provided "as is" for educational/competition purposes. The authors accept no
  liability for any loss arising from use of this software or reliance on its outputs.
- **Not affiliated.** Moomoo and Qoder are trademarks of their respective owners. This is an
  independent competition entry, not an official product.

By using this repository you acknowledge that it is a simulation and research tool only.
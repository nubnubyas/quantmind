# QuantMind 2.0

**AI-Native Quantitative Research & Trading Platform**

Version: 0.2
Date: 21 December 2026  
Status: Phase 0 implemented for local review. Sections 1–8 describe the target platform. Only the assistant, retrieval and safety foundation exist today. See the [verification report](reports/PHASE_0_REPORT.md) for evidence and [roadmap](ROADMAP.md) for sequencing.

The initial research proposal uses daily SPY and BTC/USD, long-only without leverage, buy-and-hold and moving-average trend, next available open after a decision, explicit costs and synthetic data first. A local CLI must work without AI. No simulator or trading adapter is approved for Phase 0.

## 1. Project Vision

QuantMind aims to become an end-to-end quantitative research and algorithmic trading platform that integrates artificial intelligence with rigorous financial research, strategy development, backtesting, risk management and trade execution.

The platform will move beyond its original purpose as a quantitative finance learning and career assistant.

Its primary objective is to enable users to investigate financial markets, formulate research hypotheses, develop trading strategies, conduct reproducible experiments and eventually deploy validated strategies into live trading environments.

AI will assist throughout the research and development process, while critical financial calculations, risk management and trade execution remain deterministic, reproducible and testable.

## 2. Project Objectives

- Develop a practical understanding of quantitative finance and financial markets.
- Build reliable quantitative research and trading infrastructure.
- Support systematic, hypothesis-driven strategy development.
- Integrate AI into quantitative research workflows.
- Enable reproducible experiments and rigorous strategy validation.
- Support historical backtesting, paper trading and eventually live trading.
- Follow modern quantitative research and software engineering practices.
- Provide an extensible foundation for future research and development.

## 3. Supported Markets

### 3.1 Cryptocurrency

The platform will support cryptocurrency markets, initially focusing on spot trading.

Potential future extensions include:

- Perpetual futures.
- Funding rate strategies.
- Cross-exchange arbitrage.
- Market microstructure research.
- Market making.
- Decentralised finance and on-chain analytics.

### 3.2 US Financial Markets

The platform will support US financial markets, initially focusing on:

- US equities.
- Exchange-traded funds (ETFs).
- Equity indices as research benchmarks.

Potential future extensions include options, futures and other derivatives.

### 3.3 Multi-Asset Design

The architecture should support multiple asset classes without requiring major structural changes.

Market-specific differences must be handled explicitly, including:

- Trading calendars and market hours.
- Exchange and brokerage fees.
- Instrument specifications.
- Order types.
- Liquidity and execution characteristics.
- Corporate actions.
- Market data availability.
- Short-selling and leverage constraints.

Cryptocurrency and US equities will share common research interfaces where appropriate, while retaining market-specific behaviour.

## 4. Architectural Principles

### 4.1 Separation of AI and Financial Logic

AI agents may:

- Investigate research questions.
- Retrieve and interpret financial literature.
- Formulate trading hypotheses.
- Generate strategy implementations.
- Configure research experiments.
- Analyse backtesting results.
- Identify potential methodological weaknesses.
- Produce research reports.

AI agents must not bypass deterministic controls for:

- Portfolio accounting.
- Order validation.
- Position sizing constraints.
- Risk limits.
- Financial calculations.
- Live trade execution.

AI is a research and orchestration layer, not the source of financial truth.

### 4.2 Research Integrity

Research results must be reproducible and auditable.

The platform must explicitly address:

- Look-ahead bias.
- Survivorship bias.
- Data leakage.
- Overfitting.
- Multiple hypothesis testing.
- Transaction costs.
- Slippage.
- Market impact where relevant.
- Out-of-sample validation.
- Walk-forward testing.

A profitable backtest alone is insufficient evidence of a viable trading strategy.

### 4.3 Modular Architecture

The system should consist of independently testable modules with clearly defined responsibilities.

Core quantitative services should remain usable without requiring an LLM or agent framework.

### 4.4 Progressive Development

The system should evolve from historical research and backtesting towards paper trading and live execution.

Live trading must not be enabled until the necessary risk controls, execution safeguards and operational monitoring are implemented.

### 4.5 Avoid Unnecessary Complexity

Technology choices should be driven by actual requirements rather than popularity or novelty.

Existing components should be retained when they remain suitable. New dependencies and infrastructure should only be introduced when they provide clear benefits.

## 5. High-Level System Architecture

```text
                    User Interface
                          |
                     FastAPI API
                          |
               AI Research Orchestration
                     (LangGraph)
                          |
        +-----------------+-----------------+
        |                 |                 |
    Knowledge          Research          Analysis
      Layer            Workflows         Workflows
        |                 |                 |
        +-----------------+-----------------+
                          |
               Quantitative Services
                          |
    +----------+----------+----------+----------+
    |          |          |          |          |
  Market    Research   Backtest   Portfolio    Risk
   Data      Engine     Engine     Engine     Engine
    |          |          |          |          |
    +----------+----------+----------+----------+
                          |
                   Trading Engine
                          |
               +----------+----------+
               |                     |
          Paper Trading         Live Trading
               |                     |
               +----------+----------+
                          |
                Broker / Exchange Adapters
```

The AI orchestration layer and user interface should interact with quantitative services through well-defined interfaces.

Quantitative services must also support direct programmatic access without AI involvement.

## 6. Core System Components

### 6.1 Market Data Layer

Responsibilities:

- Historical market data ingestion.
- Real-time market data ingestion.
- Data validation and cleaning.
- Data normalisation.
- Instrument metadata management.
- Corporate action handling.
- Dataset versioning.
- Market calendar management.

Supported data may eventually include OHLCV bars, trades, quotes, order book data, funding rates, fundamental data and alternative datasets.

Initial implementation should prioritise reliable historical OHLCV data.

### 6.2 Quantitative Research Engine

Responsibilities:

- Exploratory data analysis.
- Statistical analysis.
- Technical indicator computation.
- Factor research.
- Feature engineering.
- Hypothesis testing.
- Signal generation.
- Parameter exploration.
- Machine learning experimentation.

Initial strategy examples should include:

- Buy-and-hold benchmarks.
- Moving average crossover.
- Time-series momentum.
- Mean reversion.
- Cross-sectional momentum.
- Pairs trading.

These strategies serve as research examples and infrastructure validation cases, not guaranteed profitable strategies.

### 6.3 Backtesting Engine

Responsibilities:

- Historical strategy simulation.
- Order and fill simulation.
- Position and cash accounting.
- Transaction cost modelling.
- Slippage modelling.
- Performance measurement.
- Benchmark comparison.
- Out-of-sample evaluation.
- Walk-forward testing.

The system may support two complementary approaches:

**Vectorised backtesting:** Efficient exploration of strategy ideas and parameters.

**Event-driven backtesting:** More realistic simulation of market events, order lifecycles and execution behaviour.

Both approaches should have explicit assumptions and documented limitations.

### 6.4 Portfolio Engine

Responsibilities:

- Portfolio construction.
- Asset allocation.
- Position management.
- Cash management.
- Portfolio rebalancing.
- Exposure calculation.
- Profit and loss accounting.
- Performance attribution.

### 6.5 Risk Engine

Responsibilities:

- Position limits.
- Portfolio exposure limits.
- Leverage limits.
- Drawdown monitoring.
- Volatility analysis.
- Concentration risk.
- Correlation analysis.
- Stress testing.
- Pre-trade risk checks.
- Emergency trading suspension.

Risk controls must operate independently of AI agents.

### 6.6 Trading Engine

Responsibilities:

- Order lifecycle management.
- Order submission and cancellation.
- Execution reporting.
- Fill reconciliation.
- Position reconciliation.
- Paper trading.
- Live trading.
- Broker and exchange connectivity.
- Recovery after failures.

Live trading must require explicit configuration and authorisation.

### 6.7 Strategy Registry

Each strategy should have:

- Unique strategy identifier.
- Strategy version.
- Source code or implementation reference.
- Strategy parameters.
- Supported instruments.
- Required datasets.
- Execution assumptions.
- Development and deployment status.

Strategies should be version-controlled and independently testable.

### 6.8 Experiment Tracking

Each experiment should record:

- Experiment identifier.
- Research hypothesis.
- Strategy version.
- Dataset version.
- Parameter configuration.
- Backtesting period.
- Training and validation periods, where applicable.
- Transaction cost assumptions.
- Performance metrics.
- Generated artifacts.
- Execution logs.
- Research conclusions.

Experiments should be reproducible using the same inputs and configuration.

## 7. AI Research Layer

The existing AI capabilities will be redesigned around quantitative research.

### 7.1 Research Assistant

Retrieves financial literature, explains concepts, investigates research questions and identifies relevant methodologies.

### 7.2 Research Planner

Converts research questions into structured research plans, including hypotheses, data requirements, experimental procedures and validation criteria.

### 7.3 Strategy Developer

Assists in translating research hypotheses into executable strategy implementations.

Generated Python is display-only. The assistant can propose configurations. Only independently reviewed, trusted implementations may eventually execute validated configurations.

### 7.4 Backtest Analyst

Interprets experimental results, compares strategies against benchmarks and identifies performance drivers and methodological weaknesses.

### 7.5 Risk Analyst

Interprets deterministic risk calculations and helps users understand portfolio exposures, drawdowns and potential vulnerabilities.

### 7.6 Research Critic

Challenges research conclusions and checks for potential biases, overfitting, unsupported assumptions and insufficient evidence.

These are logical responsibilities. They do not necessarily require six independently implemented agents.

The orchestration design should remain as simple as possible while supporting reliable research workflows.

## 8. Example Research Workflow

Research question:

Does cross-sectional momentum generate risk-adjusted excess returns in liquid cryptocurrency markets after accounting for transaction costs?

Workflow:

1. Formulate a testable hypothesis.
2. Identify the required historical market data.
3. Review relevant academic literature.
4. Define the asset universe and eligibility criteria.
5. Specify signal generation and portfolio construction rules.
6. Implement the strategy.
7. Validate the implementation.
8. Execute historical backtests.
9. Evaluate transaction costs and execution assumptions.
10. Conduct out-of-sample and robustness testing.
11. Compare results against appropriate benchmarks.
12. Analyse portfolio risk and performance.
13. Generate a reproducible research report.
14. Determine whether further research or paper trading is justified.

AI may assist at every stage, but research conclusions must be grounded in actual experimental results.

## 9. Accepted stack and boundaries

Python 3.12, FastAPI, Streamlit, LangGraph, Qdrant, local SQLite, existing PostgreSQL usage, provider abstraction, pytest and Docker remain. LangSmith requires opt-in. NumPy, pandas, Parquet and versioned JSON are accepted for future research artifacts. No new market connectivity or simulator is deployed.

Each request supplies its latest message, server-bound principal and route to isolated branches. Only each branch’s named output returns to the supervisor. Chat history remains in SQLite. A single local bearer credential gates access. Profile memory can be process-local. External web retrieval and traces default off. See [setup](../README.md) and [decisions](adr/001-direction.md).

DuckDB, Polars, VectorBT, NautilusTrader and CCXT remain candidates. Backtrader is a legacy comparison example only. Additional databases and agent frameworks require a demonstrated need.

## 10. Existing Feature Migration

### Retain and improve

- Research paper retrieval.
- Research paper summarisation.
- Quantitative concept explanations.
- Retrieval-augmented generation.
- Research planning.
- AI orchestration.
- Conversation persistence.
- Code examples for inspection.
- Observability and evaluation.

### Redesign

- Backtesting code generation.
- Agent tool interfaces.
- Research memory.
- Experiment persistence.
- Evaluation framework.
- Typed configuration validation for future trusted strategies.

### Retire after separate approval

- Job application tracking.
- Resume feedback.
- Career management workflows.
- Interview preparation features.
- Career-specific prompts, tools and database models.

Preserve application records and shared components. Review the inventory and rollback plan in the roadmap before any removal.

## 11. Testing Strategy

### Software Engineering Tests

- Unit tests.
- Integration tests.
- API contract tests.
- Database tests.
- Data ingestion tests.
- Regression tests.

### Quantitative Correctness Tests

- No access to future market information.
- Correct transaction cost accounting.
- Correct cash and position accounting.
- Correct order fill behaviour.
- Correct portfolio valuation.
- Deterministic results for identical inputs.
- Correct market calendar handling.
- Correct handling of corporate actions where applicable.
- Correct benchmark and performance metric calculations.

### AI Evaluation

- Research accuracy.
- Citation correctness.
- Tool selection.
- Strategy implementation correctness.
- Research plan completeness.
- Numerical interpretation accuracy.
- Detection of methodological weaknesses.
- Resistance to unsupported financial conclusions.

## 12. Development Roadmap

### Phase 0 — Safety and reliability

Local access controls, inert generation, isolated requests, disposable tests, dependency pins and private defaults. Independent review is required before proceeding.

### Phase 1 — Proposed first vertical slice

Start with one end-to-end synthetic example from data validation through next-open fills, reconciliation and artifact replay. Treat subsequent sections as capability goals. The [roadmap](ROADMAP.md) governs priorities, including basic risk checks before AI reporting.

### Phase 2 — Quantitative Research Foundation

- Implement strategy and signal interfaces.
- Establish research notebooks and workflows.
- Implement baseline strategies.
- Implement statistical and performance metrics.
- Establish experiment tracking.

### Phase 3 — Backtesting and Validation

- Integrate vectorised backtesting.
- Evaluate and integrate event-driven backtesting.
- Implement transaction cost and slippage models.
- Implement out-of-sample and walk-forward validation.
- Establish quantitative correctness tests.

### Phase 4 — AI Research Integration

- Refactor existing AI workflows.
- Integrate quantitative research tools.
- Enable structured research planning.
- Enable strategy development assistance.
- Enable automated backtest analysis.
- Introduce research critique and evaluation.

### Phase 5 — Portfolio and Risk Management

- Implement portfolio accounting.
- Implement position and exposure limits.
- Implement risk analytics.
- Implement pre-trade validation.
- Establish portfolio-level research workflows.

### Phase 6 — Paper Trading

- Integrate live market data.
- Implement simulated order execution.
- Implement operational monitoring.
- Validate consistency between backtesting and paper trading.

### Phase 7 — Live Trading

- Integrate selected exchanges and brokers.
- Implement execution safeguards.
- Implement order and position reconciliation.
- Implement failure recovery.
- Introduce explicit trading authorisation and emergency controls.

## 13. Non-Goals

The project will not initially attempt to:

- Build a high-frequency trading system.
- Guarantee profitable trading strategies.
- Replace professional financial research with LLM-generated opinions.
- Support every financial instrument or exchange.
- Build proprietary infrastructure where reliable existing solutions are sufficient.
- Allow unrestricted autonomous AI trading.
- Introduce distributed microservices without demonstrated requirements.

## 14. Outstanding Technical Decisions

The following decisions remain open:

- Initial cryptocurrency exchange and data provider.
- Initial US equity data provider and brokerage.
- Final event-driven trading engine.
- Strategy implementation interface.
- Dataset schemas and storage conventions.
- Exact manifest fields and compatibility rules.
- Frontend and visualisation requirements.
- Deployment beyond one local user.
- LLM provider and model selection.
- Any future generated execution requires a separate security decision.
- Optional, independently verified fixtures only. No runtime coupling.

These decisions should be informed by the repository audit, practical requirements and technical experiments.

## 15. Definition of Success

QuantMind should ultimately enable a user to formulate a quantitative research question, obtain suitable market data, develop a strategy, execute reproducible experiments, evaluate results rigorously and deploy a validated strategy into a controlled trading environment.

The platform should provide meaningful research assistance while maintaining transparency, correctness, reproducibility and operational safety.

The success of the project will be measured by the quality and reliability of its research and trading infrastructure, rather than the number of AI agents, technologies or features it contains.


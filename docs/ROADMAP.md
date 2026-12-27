# QuantMind 2.0 decision roadmap

[Architecture v0.3](ARCHITECTURE.md) incorporates the [audit](audits/CODEBASE_AUDIT.md) and [technology review](audits/TECHNOLOGY_REVIEW.md). [Phase 0](reports/PHASE_0_REPORT.md) is merged. [Phase 1](reports/PHASE_1_REPORT.md) is complete for the synthetic slice only. [Phase 2A](reports/PHASE_2A_REPORT.md) is independently accepted and closed for synthetic verification. [Phase 2B.1](PHASE_2B_1_QUALIFICATION.md) covers provider research only. Acquisition remains blocked. [QM-DAILY-001](QM_DAILY_001.md) is the active daily-first pilot.

**First milestone** — Reproduce a daily ETF experiment with the assistant turned off. A reader should be able to explain every change in wealth. Start with a synthetic case and then a licensed snapshot. Use a spot pair as the second compatibility test before freezing the data model.

| Priority and dependency | Deliverable | Exit evidence |
|---|---|---|
| P0 implemented | Make generated code display-only in chat and evaluation. Restrict thread access, isolate test storage and disable external traces by default. | A fake runner records zero calls on normal, retry and auto-resume paths. Wrong-owner resume fails. Database tests refuse shared URLs. |
| P0 implemented | Repair branch payloads, per-request retrieval depth and dependency manifests. Preserve current UI contract. | Fresh installation starts. Real compiled branches receive distinct questions and identities across fan-out, repeated threads and SQLite resume. The verification report lists skipped integrations. |
| P1 synthetic complete | Define immutable snapshots, calendar rules and a minimal run manifest. Add a single offline command. | Reject duplicate timestamps, impossible prices and unknown adjustment status. Demonstrate one early close and one missing spot bar. A revision creates a new hash. |
| P1 synthetic complete | Implement a trusted long-only benchmark, cash ledger, fee model and basic risk constraints before AI involvement. | Reconcile the example below, no-trade and split cases. Reject insufficient cash, mistimed observations and invalid target units. A change to future prices leaves past decisions unchanged. |
| P1 synthetic complete | Pre-register one trend rule. Compare with buy-and-hold and cash under identical timing, walk-forward splits and cost stress. | Reproduce each fixed synthetic run from its config. Report drawdown, turnover and exposure. Defer statistical inference. Repeat on spot with venue-specific conventions. |
| P2A accepted | Reconcile SMA and fractional spot independently. | 27 events and 26 summary values matched. All 82 tests passed. |
| P2B.1 proposed | Qualify Singapore data rights and local isolation before any download. | Written evidence, verified controls, independent review and explicit authorization including free downloads. |
| P2C synthetic review | [Test distributions and cutoff timing](reports/PHASE_2C_REPORT.md) independently of provider access. | Frozen accounting and replay evidence. |
| P2B acquisition and P2D execution deferred | Qualify each permitted snapshot for QM-DAILY-001 at zero cost. | Require separate authority. [QM-HIST-001](PHASE_2_PROPOSAL.md) remains an unexecuted alternative. |
| Later, separately approved | Add AI planning and evidence-based reporting. Evaluate one simulator challenger only if necessary. | Every numerical claim links to a run artifact. Unsupported claims are declined. Changing the model cannot change a frozen run. |
| Later, after single-asset checks | Add multi-asset allocation, concentration limits, portfolio valuation and stress scenarios. | Shared cash reconciles under concurrent signals. Test missing quotes, correlated losses and drawdown breaches. |
| P3 separately approved | Paper-only adapter behind a deterministic risk gate. | Simulate duplicate events, partial fills, reconnect, stale prices and emergency stop. Reconcile broker and internal records with no unresolved discrepancies. |
| Deferred | Live readiness review only. | Require separate explicit authorisation, venue and compliance review, agreed limits, monitoring, recovery rehearsal and a tested stop procedure. No automatic transition. |

## Independent first acceptance case

Start with $1,000. A signal at close 100 buys two units at the next open 103. Charge $1 per filled order. Cash becomes $793. Mark at 105 for equity of $1,003. Sell both at the following open 101 and pay $1. Final cash is $994, a $6 loss including $2 fees. A fill at the signal close must fail this test. This synthetic case assumes no spread, taxes or fractional rounding. Add each separately.

## Migration and decisions for approval

- **Career retirement** — Approve a data export and retention policy before removing interview routing, tracker tools, prompts, tests or application tables. Separate UI retirement from any destructive migration. Retain a rollback path and verify research notes survive.
- **Scope** — Daily SPY and BTC/USD are provisional, long-only without leverage. Decide instruments, budget, data rights, venue and eventual broker. The existing SPY CSV has no verified adjustment provenance in this audit.
- **Interfaces** — Local single-user deployment, an independent CLI, Parquet and JSON are accepted. Review the exact schema and typed strategy interface. Revisit SQL storage and an event engine after the comparison gates.
- **AI and privacy** — Review permitted providers before sending private material. Web and trace export are opt-in. Default to no external export for private research. Keep arbitrary generated execution unavailable until an independent isolation review.
- **Learning boundary** — Keep QuantLearning independent. Import selected versioned synthetic cases with permissions and independent expected values. Consider opt-in retrieval later. Do not ingest personal progress or require a shared runtime.

This sequence advances minimum accounting and risk checks ahead of AI integration in architecture §12. Without them, a polished report can obscure a wrong fill. It defers portfolio optimisation, a strategy database and additional agents until a concrete consumer exists.

## Career retirement inventory and rollback proposal

The supervisor route and state Mode, API graph construction, interview_agent, generate_interview_questions, UserMemory target_roles, tool exports, evaluation scripts and benchmark cases depend on interview support. Application tracking runs through track_application, ApplicationRepo and the Application model. No separate resume-feedback handler was identified. Search prompts and data/benchmark before changing coverage. Keep shared profiles, notes, session handling, graph interfaces and research planning intact.

First inventory owners and record counts. Offer an owner-only encrypted export including IDs, dates, statuses, notes and JSON interview data. Record schema version, counts and checksum and verify a sample restore in a disposable store. Agree retention period and access policy before changing availability. Disable routing in a reviewed release, retain the tables under restricted access and preserve a rollback version. Restore routing and compare counts if needed. Any deletion or migration requires separate approval. No export, removal or migration was performed.

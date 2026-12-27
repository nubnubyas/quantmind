# Independent arithmetic before implementation · baseline 28bfdd0

Derived from synthetic fixture prices and rule definitions with rational arithmetic for ratios. Earlier Phase 2A outputs are known. No new simulator outputs used. Dates below in 2025. Initial 1000, fee 1 per actual fill, zero slippage.

## D · ETF roll 1 SMA3 extended through Dec 3

Warm 96, 98. Compare triple latest to sum. Nov 26 300 > 294 buy two. Nov 28 312 > 302 already held. Dec 1 306 = 306 target flat. Dec 2 297 < 305 already flat. Dec 3 309 > 304 request expires. Entry-day action X (rate 1, payable Nov 28) gives zero. A ex Dec 1 pays Dec 2 at 0.33333333 per unit. B ex Dec 2 pays Dec 6 at 0.41666667. Two units earn 0.66666666 and 0.83333334. Cash events deliberately omit marks.

| Event | Cash | Units | Outstanding | Mark | Wealth |
|---|---:|---:|---:|---:|---:|
| Nov 26 close |1000|0|0|100|1000|
| Nov 28 X excluded |1000|0|0|—|—|
| buy 2 × 103 + 1 |793|2|0|103|999|
| Nov 28 close |793|2|0|104|1001|
| Dec 1 A earned |793|2|0.66666666|—|—|
| Dec 1 close |793|2|0.66666666|102|997.66666666|
| Dec 2 B earned |793|2|1.5|—|—|
| sell 2 × 101 less 1 |994|0|1.5|101|995.5|
| Dec 2 close |994|0|1.5|99|995.5|
| Dec 3 A settled |994.66666666|0|0.83333334|—|—|
| Dec 3 close |994.66666666|0|0.83333334|103|995.5|

P&L = −4 − 2 + 1.5 = −4.5, return −0.0045. Notional 408, turnover 0.408. Exposure (208/1001 + 204/997.66666666)/5 = 0.082453864212. Maximum drawdown uses the lowest close after 1001, (1001 − 995.5)/1001 = 0.005494505495. A remains unpaid through Dec 2. Extending flat through Monday Dec 8 settles B after Saturday, cash 995.5. Removing Dec 3 as a synthetic holiday shifts A to Dec 4. Use a flat-after-sale rule or suppress re-entry for those extended payment checks.

## Four changed paths · original windows without actions

Change one field per run and widen high/low if necessary. Same targets as original. ETF exits flat and pays 2. Spot holds 0.02 and pays 1. Exposure is mean marked position divided by wealth over four closes. Turnover and return divide notional and net change by 1000.

| Change | Cash calculation | Close equities | Notional | P&L | Exposure | Drawdown |
|---|---|---|---:|---:|---:|---:|
| ETF entry 107 | 1000−214−1+202−1=986 |1000,993,989,986|416|−14|(208/993+204/989)/4 = 0.103933805598|0.014|
| ETF exit 108 |793+216−1=1008|1000,1001,997,1008|422|8|(208/1001+204/997)/4 = 0.103101512329|4/1001 = 0.003996003996|
| Spot entry 10800 |1000−216−1=783|1000,1000,987,981|216|−19|(204/987+198/981)/4 = 0.102130448119|0.019|
| Spot final mark 10100 |1000−208−1=791|1000,1000,995,993|208|−7|(204/995+202/993)/4 = 0.102112273351|0.007|

## Boundary checks

Delay Nov 26 ETF publication to Nov 28 15:00 UTC, after the 14:30 opening. Hold enters Dec 1 at 104, cash 791, terminal 791 + 198 = 989. For D, publication one second after final close removes the last request and expiry without affecting wealth. With 10 cash and 1 unpaid, buying one at 10 plus fee 1 fails. After settlement it succeeds with zero cash. Three units at 0.00333333 earn 0.00999999 without rounding. A move from 100 to 99 on one unit earning 1 keeps wealth 100 before costs.

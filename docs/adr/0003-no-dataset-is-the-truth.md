# 0003. Treat no dataset as the truth

**Status:** Accepted by Kit Macleod, 1 January 2027

## Context
All rainfall data have errors. Most British products also share the same gauges. Testing HadUK-Grid against Met Office gauges mostly tests whether it read its own input.

## Decision
- Record for every product which gauges it used. Count a gauge as independent only if it was not used.
- Rest verdicts on independent evidence: gauges the product did not use, COSMOS-UK sites and, later, river flow.
- Comparing two products shows where they disagree. It never shows which one is right, and results pages must say so.

## Alternative not used
Triple collocation estimates errors from three products without a truth. It assumes their errors are unrelated, which is false for products sharing gauges. It may be tried with gauge, satellite and reanalysis products only.

## Consequences
Few independent hourly gauges remain, so verdicts on storms will be less certain than daily ones. Gauge lists must be requested from the data's authors.

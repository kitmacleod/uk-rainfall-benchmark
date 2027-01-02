# 0006. Use GR models and HBV first, then TOPMODEL

**Status:** Accepted by Kit Macleod, 2 January 2027, for a later stage. Rain against rain comes first

## Context
The GR models are open source and widely used, so results with them mean more to other hydrologists than results with TOPMODEL. [airGR](https://hydrogr.github.io/airGR/) has daily models (GR4J, GR5J and GR6J), hourly ones (GR4H and GR5H) and a snow module. HBV and TOPMODEL already run in the UK hydrology model, at a daily step only.

## Decision
- **First:** GR4J and GR6J from airGR with its snow module, and HBV.
- **Hourly floods:** GR4H, or GR5H if it does better.
- **Later:** TOPMODEL, as a check that a finding does not depend on the kind of model.
- Run each product both with fixed parameters and refitted. Then compare the spread between products with the spread between models.

## Alternative not used
Writing GR models again in Python would allow faster fitting, but would need checking against airGR first.

## Consequences
Hourly work no longer has to wait for hourly versions of HBV and TOPMODEL. The project will need R as well as Python for this stage. airGR is under the GPL 2 licence, so it is called as a separate program and not copied into this code.

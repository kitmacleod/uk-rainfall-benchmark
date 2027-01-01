# 0008. Publish scores and code, not copies of the rainfall

**Status:** Accepted by Kit Macleod, 1 January 2027

## Context
Licences differ. Met Office files on AWS are CC BY-SA, one UKV archive forbids commercial use, MSWEP's terms are unconfirmed, and no open copy of the GRaD-GB grids was found. The radar archive is about 14 to 17 GB a year.

## Decision
Store recipes that fetch each product from its source, reduce it to what is needed and drop the raw files. Publish scores and verdicts for all products. Publish catchment averages only where the licence allows, with the credit it asks for.

## Consequences
Others can repeat the work only if they have their own access. About 300 GB of radar must be downloaded in total, but only a few GB kept.

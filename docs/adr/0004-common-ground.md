# 0004. Compare on catchments first, then at each product's own detail

**Status:** Accepted by Kit Macleod, 1 January 2027

## Context
Products range from 1 km to about 30 km, and use different days. British daily rain runs from 09:00 to 09:00, and most global products use midnight to midnight.

## Decision
- Average every product over the 671 CAMELS-GB v2 catchments, and build daily totals from 09:00 UTC.
- Use only hours or days that every product in a comparison has.
- Test each product's time labels before using it.
- Show results on a map as well as in tables, because the best product may differ from place to place.
- For storms, compare at gauge points too.

## Consequences
Small catchments put coarse products at a disadvantage, so results are split by catchment size. Products supplied only as daily totals from midnight cannot be realigned, and are compared by month.

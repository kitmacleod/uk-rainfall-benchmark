# 0005. Use fixed periods, and keep one locked

**Status:** Accepted by Kit Macleod, 1 January 2027. The recent period was added later that day and is proposed

## Context
CEH-GEAR1hr ends in 2016, the radar archive is steady from 2006, and EURADCLIM starts in 2013. Open archives of the Met Office's UKV model start in 2016 or 2017.

The UK hydrology model kept January 2009 to September 2022 locked for a final test, which covers most of the radar years.

## Decision
| Period | Use | Products |
| --- | --- | --- |
| October 2006 to September 2016 | Main comparison | All except EURADCLIM and UKV |
| October 2016 to September 2022 | Locked. Checks the verdicts once, at the end | All except CEH-GEAR1hr. CEH-GEAR stops in 2019 |
| October 2022 to December 2025 | Recent comparison, which adds UKV | HadUK-Grid, radar, UKV, ERA5 family, EURADCLIM and satellites |

## Alternative not used
Keeping 2009 onwards locked would leave about two years of radar data, which is too little.

## Consequences
The hydrology model's record 0007 must shrink its locked period to match. UKV is judged on about three years, so its verdicts will be less certain, above all for rare storms.

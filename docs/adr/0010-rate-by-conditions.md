# 0010. Rate every dataset by scale, season, rain type and place

**Status:** Accepted by Kit Macleod, 2 January 2027

## Context
One average can hide a product that is good in winter and poor in summer. Frontal rain is widespread and fairly even. Convective rain is local and short, so gauges can miss it and coarse models blur it. Radar sees it but can misjudge its amount.

## Decision
Report every rain-against-rain measure by:

| Condition | Groups |
| --- | --- |
| Area | Catchments under 50, 50 to 200, 200 to 1,000 and over 1,000 km². On grids: 1, 5, 10 and 25 km |
| Time step | Hour, day, month |
| Season | Winter, spring, summer, autumn |
| Rain type | Mostly frontal, mixed, mostly convective |
| Place | Nine regions, and a map |

Rain type comes from the share of ERA5 rain that its convection scheme produces, averaged over a region for a day. Under one third is *mostly frontal*, and two thirds or more is *mostly convective*. The limits were set before any results were seen. The sorting is checked against [Lamb weather types](https://crudata.uea.ac.uk/cru/data/lwt/).

Days are also sorted into *widespread*, *mixed* and *patchy*, from how many catchments in a region are wet.

## Alternative not used
Using season alone for rain type is simple, but British summers have many fronts and showers also fall in winter.

## Consequences
ERA5 both sorts the days and is tested, so its own results by rain type need the Lamb types as a check. Splitting the data many ways leaves some groups small, so groups with too few catchments or days are left blank.

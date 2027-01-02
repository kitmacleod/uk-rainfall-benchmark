# 0012. Cover the whole island of Ireland, on a 10 km grid

**Status:** Accepted by Kit Macleod, 2 January 2027

## Context
Radar, ERA5 and UKV already cover both islands. Gauge products stop at the border: HadUK-Grid and CEH-GEAR cover Northern Ireland, and [Met Éireann's 1 km daily grid](https://cli.fusio.net/cli/grids_daily) covers Ireland. CAMELS-GB has no catchments on the island, and no Irish equivalent was found.

## Decision
- Compare products on squares of 10 km as well as on catchments. Use one grid for both islands.
- Use squares for Ireland and Northern Ireland from the start. Add Irish catchments with the river models.
- Report Ireland, Northern Ireland and Great Britain separately.
- Check for jumps in rain at the border. A jump there is a fault in the data, because weather does not stop at a border.
- Download radar, ERA5 and UKV for both islands.

## Alternatives not used
- Waiting for an Irish catchment dataset would delay results that need no river data.
- A 1 km grid would hide less, but ERA5 has no detail at that size. Products with 1 km detail are also compared with each other at 1 and 5 km ([record 0010](0010-rate-by-conditions.md)).

## Consequences
ERA5 squares are about 28 by 17 km here, so neighbouring 10 km squares often share one ERA5 value. Results count regions, not squares, as separate evidence. The gauge networks differ, so a finding from one country may not hold in another.

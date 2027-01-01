# 0011. Build on UKCEH's rainfall tools

**Status:** Proposed, 1 January 2027, from Kit Macleod's review

## Context
Tom Keel at UKCEH maintains [RainfallQC](https://github.com/NERC-CEH/RainfallQC), with 33 checks for gauge data, and [RainfallGridder](https://github.com/NERC-CEH/RainfallGridder), built for a 15-minute CEH-GEAR product. [Notebooks on rain radar](https://github.com/NERC-CEH/access-FDRI-catchment-rain-radar) read open copies for three FDRI catchments: the Chess, the Severn at Dolwen and the Tweed at Peebles.

## Decision
- Check every independent gauge with RainfallQC before using it, and report what was removed.
- Use the three FDRI catchments as the first test of radar, before downloading the national archive.
- Add the 15-minute CEH-GEAR product when it is released.
- Report faults found in these tools to their own repositories.

## Consequences
All three are under the GPL 3 licence, and this code is under MIT. They are run as separate steps and not copied here. If a later version has to import them, the licence of the combined work must be settled first.

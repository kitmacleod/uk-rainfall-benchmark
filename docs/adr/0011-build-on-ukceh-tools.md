# 0011. Build on UKCEH's rainfall tools

**Status:** Accepted by Kit Macleod, 2 January 2027, with Tom Keel's work to be credited

## Context
Tom Keel at UKCEH maintains [RainfallQC](https://github.com/NERC-CEH/RainfallQC), with 33 checks for gauge data, and [RainfallGridder](https://github.com/NERC-CEH/RainfallGridder), built for a 15-minute CEH-GEAR product. [Notebooks on rain radar](https://github.com/NERC-CEH/access-FDRI-catchment-rain-radar) read open copies for three FDRI catchments: the Chess, the Severn at Dolwen and the Tweed at Peebles.

## Decision
- Check every independent gauge with RainfallQC before using it, and report what was removed.
- Use the three FDRI catchments as the first test of radar, before downloading the national archive.
- Add the 15-minute CEH-GEAR product when it is released.
- Credit Tom Keel and UKCEH by name in the README, on the [datasets page](../../datasets.qmd#credits) and beside every result that uses the tools. Cite the published version of each tool.
- Report faults found in these tools to their own repositories.

## Consequences
All three are under the GPL 3 licence, and this code is under MIT. They are run as separate steps and not copied here. If a later version has to import them, the licence of the combined work must be settled first.

# 0009. Keep this in its own open repository

**Status:** Accepted by Kit Macleod, 1 January 2027

## Context
The UK hydrology model already has catchment averaging, measures and calibration. Its own purpose is forecasting flow.

## Decision
Use a separate open repository, with the same tools: Python, `uv`, Quarto and GitHub Pages. It has an open licence (MIT for code), a changelog and documentation that is updated in the same change as the work. Each product gets one small adapter and a data card. The hydrology model is used at a fixed version when river models are added.

## Alternatives not used
- Adding this to the hydrology model would blur two purposes.
- [Scharfmann's precipitation benchmark](https://github.com/EmmaScharfmann/precipitation-benchmark) is built for forecasts on a 28 km grid, and states no licence.

## Consequences
There are two repositories to keep in step. Improvements to shared code go back to the hydrology model.

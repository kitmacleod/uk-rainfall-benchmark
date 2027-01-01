# 0001. Answer by question, not with one ranking

**Status:** Accepted by Kit Macleod, 1 January 2027

## Context
A product that is best for yearly totals can be poor for storms. CEH-GEAR1hr has fewer wet hours than GRaD-GB but heavier rain in them, so neither is simply better.

## Decision
Give a separate verdict for each question and set of conditions: *use*, *as good as*, *use with care*, *avoid* or *not tested*. Publish no overall score.

## Alternative not used
A weighted total is easier to quote, but the weights would be arbitrary. The UK hydrology model's [scorecard record](https://github.com/kitmacleod/uk-hydrology-model/blob/main/docs/adr/0015-scorecard.md) reached the same view.

## Consequences
There is more to explain, so the website must lead with the question. "Not tested" will appear often at first.

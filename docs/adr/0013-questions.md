# 0013. Organise results by four questions about rain

**Status:** Accepted by Kit Macleod, 2 January 2027

## Context
The first list of questions mixed rain with rivers, and treated wet hours and intense storms as two questions.

## Decision
Four questions about rain come first:

1. How much rain falls here?
2. How well does each dataset capture intense rain, as single events and as wet periods of several days?
3. How small an area can it be trusted for?
4. Which dataset performs best in which years and decades?

Three uses follow at a later stage: daily flow and droughts, flood peaks, and live systems. Anyone can [suggest a question](https://github.com/kitmacleod/uk-ireland-rainfall-benchmark/issues/new?template=question.yml), which becomes a public issue.

## Alternative not used
Letting visitors type a question and get an instant answer needs a server and a language model, and could give advice that the scores do not support.

## Consequences
Question 4 needs scores for each year, so results files grow. It can only say which dataset is *best* where there are gauges that the datasets did not use. Before those are added, it shows how agreement changes over time.

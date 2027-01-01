# 0007. Set the rules for a verdict before seeing results

**Status:** Accepted by Kit Macleod, 1 January 2027

## Context
With many products, questions and catchments, something will look best by chance. Neighbouring catchments share weather, so they are not separate evidence.

## Decision
- Write down the measures, and the smallest difference that matters, before a run that leads to verdicts. The first proposal is 5% in yearly rain and 0.02 in median KGE.
- Resample whole regions, not single catchments, to get uncertainty ranges.
- Call products "as good as" each other when the range falls inside that difference.
- Report the number of catchments and the spread, as well as the median.

## Consequences
Many verdicts may be ties. That is useful, because people can then choose on period, licence or speed. Early comparisons that lead to no verdict are labelled as exploratory.

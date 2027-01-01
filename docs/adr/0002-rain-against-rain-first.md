# 0002. Keep two tests apart, and start with rain against rain

**Status:** Accepted by Kit Macleod, 1 January 2027, with rain against rain as the priority

## Context
A river model can hide a rainfall error by adjusting its parameters. Rain gauges can share errors with the product under test. Each test has a blind spot that the other lacks.

## Decision
Compare rain against rain first. Later, feed the same rain through river models and compare the flow. Report the two side by side. Where they disagree, say so and do not average them.

## Consequences
The first results need no river model. Agreement between the two tests is the strongest evidence this benchmark can give. Disagreement is a finding, not a failure.

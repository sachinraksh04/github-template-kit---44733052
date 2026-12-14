# Offline logic tests (no API calls)

| # | Test | Result |
|---|---|---|
| 1 | Valid one-day plan accepted | Pass |
| 2 | More than 8 hours rejected | Pass |
| 3 | Closed attraction rejected (museum on Friday) | Pass |
| 4 | Unknown place rejected | Pass |
| 5 | Repeated place rejected | Pass |
| 6 | Over-budget plan rejected | Pass |
| 7 | City with no attractions gives empty result | Pass |
| 8 | 1-day, many interests keeps only Chennai matches | Pass |
| 9 | Zero budget keeps only free places | Pass |
| 10 | Empty file rejected | Pass |
| 11 | Missing column rejected | Pass |
| 12 | Invalid AI output is regenerated | Pass |

# Dengue in Campinas: can you tell in February whether an epidemic is coming?

[Português](README.md) | English

Partly, and with a wide error margin. Using cases from January up to epidemiological week 8 (end of February), a simple regression predicts the size of the season with a typical error of **1.95 times** either way (95% bootstrap interval: 1.49 to 2.98 times). Guessing the average of the other seasons misses by 3.96 times, but with 13 seasons that difference does not pass the two-sided test (p = 0.078). As an epidemic alarm, it caught **3 of the 5 epidemics** and missed 2013/14 and 2018/19. Counting the smaller seasons too, it was right in 11 of 13; a rule that never calls an epidemic would be right in 8 of 13. The estimate arrives about 7 weeks before the typical peak, around April 12.

The data: 340,187 probable dengue cases among residents of Campinas, Brazil, over 13 seasons (2013/14 to 2025/26), from SINAN notifications. The week-by-week calendar and the forecast test are in the [interactive dashboard](https://carvalhoo3.github.io/dengue-campinas/painel.html) (in Portuguese).

![Dengue calendar for Campinas: one row per season, the dark cells repeat from March to May](graficos/calendario_dengue.png)

## Why February

Whoever plans staff shifts, stocks of saline and tests, or campaigns against mosquito breeding sites has to decide before the peak, and the timing of the peak in Campinas is predictable. In the 5 epidemic seasons (20,000 cases or more) it fell between weeks 14 and 19 (April 5 to May 10 on the 2026 calendar), and 74.0% to 92.7% of cases fell between March and May. Those 5 seasons hold 88.5% of all cases; the largest, 2023/24, had 120,005 cases and 8,518 in a single week. No other season passed 10,858.

What changes from year to year is the size. The question behind the project: what is the earliest week in which the cases themselves tell you whether the season will be an epidemic, and with what error?

## Attempt 1: the end of the previous year

The earliest warning would be August to December. I fitted a line between the log of cases up to the cutoff and the log of the season total, predicting each season with a model fitted without it (leave-one-out). The error is a factor: 2 times means the forecast was half or double the actual value.

It failed. Log correlation 0.45, typical error 7.91 times, worse than guessing the average. In 2018/19 there were 73 cases from August to December, and the season ended with 26,139.

## Attempt 2: January, two weeks at a time

| Cases used | Weeks before typical peak | Typical error | 95% CI (bootstrap) | Beat the average | p (one-sided) | Epidemic call right |
|---|---|---|---|---|---|---|
| August to December | | 7.91 times | 1.91 to 10.14 | 8 of 13 | 0.569 | 8 of 13 |
| January to week 2 | 13 | 4.92 times | 1.82 to 5.53 | 7 of 13 | 0.161 | 10 of 13 |
| January to week 4 | 11 | 3.08 times | 1.68 to 5.62 | 7 of 13 | 0.122 | 10 of 13 |
| January to week 6 | 9 | 2.37 times | 1.70 to 4.54 | 8 of 13 | 0.074 | 11 of 13 |
| **January to week 8** | **7** | **1.95 times** | **1.49 to 2.98** | **8 of 13** | **0.039** | **11 of 13** |
| January to week 10 | 5 | 1.87 times | 1.38 to 2.49 | 9 of 13 | 0.015 | 11 of 13 |
| January to week 12 | 3 | 1.53 times | 1.14 to 2.12 | 12 of 13 | 0.004 | 12 of 13 |

Source: [`resultados/08_previsao_tamanho.csv`](resultados/08_previsao_tamanho.csv). The error drops with each cutoff, and so does the lead time. I kept week 8. In the last column, the baseline is a rule that never calls an epidemic: it gets 8 of 13, because 8 of the 13 seasons were smaller.

## The query behind the forecast

Cumulative cases at each cutoff come from [`sql/07_acumulado_por_corte.sql`](sql/07_acumulado_por_corte.sql), which `analise.py` runs in SQLite before fitting the regression. One CTE counts weekly cases (a `LEFT JOIN` to a calendar keeps weeks with zero cases); the next uses two window functions, `SUM() OVER (PARTITION BY temporada, ano ORDER BY semana_temporada ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)` for the running total inside each part of the season and `SUM() OVER (PARTITION BY temporada)` for the season total; a third CTE lists the cutoffs with `VALUES`. The script recomputes the same sums in pandas and stops if they differ. The Portuguese README shows the full query.

## How much to trust the 1.95

The interval comes from a bootstrap: 10,000 resamples of the 13 tested seasons, recomputing the median each time, with a fixed seed. With 13 points the interval is coarse. At week 8 it runs from 1.49 to 2.98. That interval covers the model error only and cannot be compared with the average; the comparison is the test below.

The comparison with the average is fair because both forecasts are made on the same seasons, each without seeing the season it predicts. An exact paired permutation test (all 8,192 sign flips of the 13 log-error differences) gives p = 0.039 one-sided and 0.078 two-sided at week 8. The model beat the average in 8 of 13 seasons. It lost in 2015/16, 2018/19, 2021/22, 2022/23 and 2025/26; apart from 2018/19 these were mid-sized seasons, where the average is already close. The worst case was 2021/22: 180 cases by week 8, a forecast of 1,546 and a final count of 10,858, 7.02 times higher ([`resultados/09_previsao_fevereiro_por_temporada.csv`](resultados/09_previsao_fevereiro_por_temporada.csv)).

The epidemic call (11 of 13) has an exact Clopper-Pearson interval of 55% to 98%, and much of it comes from the smaller seasons: a rule that never calls an epidemic already gets 8 of 13, the same as the August to December cutoff. Among epidemics, it caught 3 of 5. Never flagging a smaller season says little too, since the model rarely calls an epidemic at all. Both missed epidemics were underestimated and peaked later than usual (weeks 16 and 19).

## Choices I made

A probable case is any notification not discarded by surveillance (classification other than 5), the rule used in Ministry of Health bulletins; it works both for yearly files that already exclude discarded cases and for those that include them. A season runs from week 31 (early August) to week 30 of the next year. Cases are counted by municipality of residence.

The August to December cutoff was my mistake, and I kept it in the project because it explains why the cutoff ended up in February. An earlier version of this README said "1.9 times" for a value of 1.95; the script now writes two decimals and the text uses the CSV value.

I picked week 8 before running the tests, balancing error and lead time. The two-sided test only drops below 0.05 from week 10 on (p = 0.029), with 5 weeks of lead time. I kept week 8 and show both in the table.

Neighbors as an early warning: in epidemic seasons the other 19 municipalities of the metropolitan region peaked 0 to 4 weeks before Campinas, and in 1 of 13 seasons they peaked later. Useful to confirm a rise, with little lead time.

## What the source does not tell you

SINAN records notifications, so more testing or more people seeking care can make a season look bigger. 2026 data is preliminary and arrives with a delay: the 2026/27 season had 1,240 cases by week 45 of 2026, more than any season before 2023/24 at that point, which alone predicts nothing (2018/19 had 46 and ended with 26,139). The files have no population or weather data, so the numbers are counts and the forecast uses cases only. This is a historical data analysis and gives no medical advice.

## Next steps

Correct the reporting delay of the latest weeks (nowcasting) before running the February check. Pool the 20 municipalities of the metropolitan region to get more than 13 data points. Test rainfall and temperature from INMET to catch late-peaking epidemics. Use IBGE population estimates to compare rates.

## Source and license

Data: [Arboviroses: Dengue, SUS Open Data Portal](https://dadosabertos.saude.gov.br/dataset/arboviroses-dengue) (SINAN, Brazilian Ministry of Health), files `DENGBR13.csv.zip` to `DENGBR26.csv.zip`, downloaded on 2026-12-07. Reuse relies on [Decree 8,777/2016](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm) (art. 2, III, and art. 3, IV), the federal open data policy, which allows reuse citing the source. When checked on 2026-12-14, the dataset page showed no license of its own, only a generic placeholder in the license field. The portal footer reads: "Todo o conteúdo deste site está publicado sob a licença Creative Commons Atribuição-SemDerivações 3.0" (all content on this site is published under CC BY-ND 3.0). Only aggregated numbers are published, with the source cited; no personal data is stored.

Code: [MIT license](LICENSE).

## Run it again

Python 3.9+ with pandas, numpy and matplotlib. Download the yearly files to `dados/` (see the PowerShell loop in the Portuguese README) and run `python -I analise.py`. To rerun without reading the files again: `python -I analise.py --reusar-banco`.

# Dengue in Campinas: which month tells you an epidemic is coming

[Português](README.md) | English

The end of February. Using cases from January up to epidemiological week 8, a simple regression predicts the size of the season with a typical error of about 1.9 times either way, against 4.0 times for someone who just guesses the average, and the answer comes about 7 weeks before the typical peak. The first cutoff I tested, cases from August to December, missed by 7.9 times: worse than looking at no data at all.

The data: 340,187 probable dengue cases over 13 seasons (2013/14 to 2025/26) in Campinas, Brazil, from SINAN notifications. The interactive calendar and the forecast are in the [dashboard](https://carvalhoo3.github.io/dengue-campinas/painel.html) (in Portuguese).

![Dengue calendar for Campinas: one row per season, the dark cells repeat from March to May](graficos/calendario_dengue.png)

## Notebook

1. Source. [Arboviroses: Dengue, SUS Open Data Portal](https://dadosabertos.saude.gov.br/dataset/arboviroses-dengue) (SINAN, Brazilian Ministry of Health), one zipped CSV per year, downloaded on 2026-12-07. The dataset page lists "Creative Commons Atribuição" (CC BY), and federal open data also follows [Decree 8,777/2016](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm) (free reuse, citing the source). The portal footer notice (Creative Commons Attribution-NoDerivatives 3.0, CC BY-ND 3.0) applies to the site's texts and pages; the dataset has its own license (CC BY). The first version of this README cited only CC BY; I added this explanation in a later commit. The project uses only the data, copies no text from the site and publishes aggregated numbers only. Only municipality, week, classification, hospitalization and outcome are kept.

2. What counts as a case. Some yearly files come without discarded notifications and others include them, so I count every notification not discarded (classification other than 5), the rule used in Ministry of Health bulletins. A season runs from epidemiological week 31 (early August) to week 30 of the next year.

3. The calendar repeats. The 5 epidemic seasons (20,000 cases or more) account for 88.5% of all cases, and in all of them the peak fell between weeks 14 and 19 (April 5 to May 10). [`sql/01_temporadas.sql`](sql/01_temporadas.sql) counts weekly cases in a CTE (weeks with no cases count as zero) and uses `ROW_NUMBER() OVER (PARTITION BY temporada ...)` to find each season's peak week and `SUM() OVER` for the season total. The Portuguese README shows the query.

4. First cutoff, August to December: it did not work. Each season is predicted by a log-log regression fitted without it (leave-one-out). Correlation 0.45, typical error 7.9 times, within a factor of 2 in only 30.8% of seasons. Guessing the average of the other seasons misses by 4.0 times.

5. I moved the cutoff to January, every two weeks. With cases up to week 8 the correlation is 0.88, the typical error is 1.95 times and the forecast lands within a factor of 2 in 54% of seasons, about 7 weeks before the typical peak. Later cutoffs are more accurate but leave less time. Full table in `resultados/07_previsao_tamanho.csv`.

6. Neighbors. In epidemic seasons, the other 19 municipalities of the metropolitan region peaked 0 to 4 weeks before Campinas, so they add little lead time.

7. Current season. 1,240 probable cases by week 45 of 2026 (preliminary), more than any season before 2023/24 at the same point. That alone predicts nothing: 2018/19 had 46 at that point and ended with 26,139.

## Weak spots

Only 13 seasons, so the forecast is a rough guide. 2026 data is preliminary. SINAN has no population or weather data, so the numbers are counts and the forecast uses cases only. This is a historical data analysis and gives no medical advice.

## Run it

Download the 14 yearly files into `dados/` (PowerShell loop in the Portuguese README), then:

```
python -m pip install pandas numpy matplotlib
python -I analise.py
```

It checks the files, builds a SQLite database, runs the queries in `sql/`, tests the forecast and rewrites the CSVs, `resultados/numeros.json`, the charts and `painel.html`.

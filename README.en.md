# Dengue in Campinas: when cases rise and how early you can see it coming

[Português](README.md) | English

**Question:** when in the year does dengue rise in Campinas (Brazil), and how early can you tell whether the season will become an epidemic?

**Result in 30 seconds** (340,187 probable cases over 13 seasons, 2013/14 to 2025/26):

- **88.5% of cases** came from 5 of the 13 seasons, the epidemic ones; in those, the peak fell between April 5 and May 10 (epidemiological weeks 14 to 19).
- With cases from January to the end of February, a simple forecast misses the season size by a typical factor of **about 1.9** (4.0 without looking at cases), about **7 weeks before** the typical peak.
- Cases from August to December say almost nothing: forecasting from them misses by a factor of 7.9, worse than guessing the average.

**[Open the dashboard](https://carvalhoo3.github.io/dengue-campinas/painel.html)** (in Portuguese)

![Dengue calendar for Campinas: one row per season, the dark cells repeat from March to May](graficos/calendario_dengue.png)

## SQL highlight

[`sql/01_temporadas.sql`](sql/01_temporadas.sql) counts cases per week in a CTE (weeks with no cases count as zero) and uses `ROW_NUMBER() OVER (PARTITION BY temporada ...)` to find each season's peak week and `SUM() OVER` for the season total. The README in Portuguese shows the query.

## Statistics in Python

For each cutoff (August to December; January up to week 2, 4, ..., 12), a linear regression on log cases predicts the log of the season total. Each season is predicted by a model fitted without it (leave-one-out). With cases up to week 8, the correlation is 0.88 and the forecast lands within a factor of 2 in 54% of seasons. Results in `resultados/07_previsao_tamanho.csv`.

## Data

- Source: [Arboviroses: Dengue, SUS Open Data Portal](https://dadosabertos.saude.gov.br/dataset/arboviroses-dengue) (SINAN, Brazilian Ministry of Health), one zipped CSV per year.
- License: the dataset page lists "Creative Commons Atribuição" (CC BY). Federal open data also follows [Decree 8,777/2016](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm) (free reuse, citing the source). The portal footer notice (Creative Commons Attribution-NoDerivatives 3.0, CC BY-ND 3.0) applies to the site's texts and pages; the dataset itself has its own license (CC BY). This project uses only the data, copies no text from the site, and publishes aggregated numbers only.
- Only municipality, week, classification, hospitalization and outcome are kept. No personal data enters the database; the repository holds aggregated numbers only.

## How to run

Download the 14 yearly files into `dados/` (PowerShell commands in the Portuguese README), then:

```
python -m pip install pandas numpy matplotlib
python -I analise.py
```

`analise.py` checks the files, builds a SQLite database, runs the queries in `sql/`, tests the forecast and writes the CSVs, `resultados/numeros.json`, the charts and `painel.html`.

Main caveats: only 13 seasons, so the forecast is a rough guide; 2026 data is preliminary; counts are not rates (no population in SINAN); no rainfall or temperature data. This is a historical data analysis and gives no medical advice.

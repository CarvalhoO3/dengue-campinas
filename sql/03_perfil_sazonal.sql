-- Em que semanas do ano a dengue de Campinas se concentra.
-- Para cada semana epidemiológica: a parte média dos casos da temporada que cai
-- nela (média entre as temporadas, para que um ano enorme não domine) e em
-- quantas temporadas ela foi a semana do pico. Só temporadas completas (2014 a 2026).
WITH semanal AS (
    SELECT s.temporada, s.semana_temporada, s.semana,
           COUNT(n.municipio) AS casos
    FROM semanas s
    LEFT JOIN notificacoes n
           ON n.se = s.se
          AND n.municipio = '350950'
          AND (n.classificacao IS NULL OR n.classificacao <> 5)
    WHERE s.temporada BETWEEN 2014 AND 2026
    GROUP BY s.se
),
fatias AS (
    SELECT *,
           100.0 * casos / SUM(casos) OVER (PARTITION BY temporada) AS pct_da_temporada,
           ROW_NUMBER() OVER (PARTITION BY temporada ORDER BY casos DESC, semana_temporada) AS posicao,
           SUM(casos) OVER (PARTITION BY temporada) >= 20000 AS epidemia
    FROM semanal
)
SELECT
    semana,
    MIN(semana_temporada)                                   AS ordem,
    ROUND(AVG(pct_da_temporada), 2)                         AS pct_medio,
    ROUND(AVG(CASE WHEN epidemia THEN pct_da_temporada END), 2)     AS pct_medio_epidemias,
    ROUND(AVG(CASE WHEN NOT epidemia THEN pct_da_temporada END), 2) AS pct_medio_menores,
    SUM(posicao = 1)                                        AS temporadas_com_pico,
    COUNT(*)                                                AS temporadas_com_a_semana
FROM fatias
GROUP BY semana
ORDER BY ordem;

-- Temporada 2027 (começou em ago/2026), comparada com as anteriores no mesmo ponto.
-- O último dado do arquivo é preliminar: casos recentes ainda estão sendo digitados.
-- Por isso o corte fica 2 semanas antes da última semana com casos.
WITH corte AS (
    SELECT semana_temporada - 2 AS ate
    FROM semanas
    WHERE se = (SELECT MAX(se) FROM notificacoes WHERE municipio = '350950')
),
acumulado AS (
    SELECT s.temporada, COUNT(n.municipio) AS casos_ate_o_corte
    FROM semanas s
    LEFT JOIN notificacoes n
           ON n.se = s.se
          AND n.municipio = '350950'
          AND (n.classificacao IS NULL OR n.classificacao <> 5)
    WHERE s.temporada >= 2014
      AND s.semana_temporada <= (SELECT ate FROM corte)
    GROUP BY s.temporada
)
SELECT a.temporada, a.casos_ate_o_corte,
       (SELECT semana FROM semanas WHERE temporada = 2027
         AND semana_temporada = (SELECT ate FROM corte)) AS ate_a_semana
FROM acumulado a
ORDER BY a.temporada;

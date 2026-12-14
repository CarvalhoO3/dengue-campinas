-- Campinas faz o pico antes ou depois dos vizinhos?
-- Por temporada, a semana de pico de Campinas, do resto da RMC (soma dos outros
-- 19 municípios) e do resto do estado, e a diferença em semanas
-- (negativo = o vizinho fez o pico antes de Campinas).
WITH semanal AS (
    SELECT s.temporada, s.semana_temporada, s.semana,
           SUM(n.municipio = '350950') AS campinas,
           SUM(n.municipio <> '350950' AND n.municipio IN (SELECT municipio FROM municipios_rmc)) AS rmc,
           SUM(n.municipio NOT IN (SELECT municipio FROM municipios_rmc)) AS estado
    FROM semanas s
    JOIN notificacoes n ON n.se = s.se
    WHERE (n.classificacao IS NULL OR n.classificacao <> 5)
      AND s.temporada BETWEEN 2014 AND 2026
    GROUP BY s.se
),
picos AS (
    SELECT temporada,
           FIRST_VALUE(semana_temporada) OVER (PARTITION BY temporada ORDER BY campinas DESC, semana_temporada) AS ord_campinas,
           FIRST_VALUE(semana)           OVER (PARTITION BY temporada ORDER BY campinas DESC, semana_temporada) AS pico_campinas,
           FIRST_VALUE(semana_temporada) OVER (PARTITION BY temporada ORDER BY rmc DESC, semana_temporada)      AS ord_rmc,
           FIRST_VALUE(semana)           OVER (PARTITION BY temporada ORDER BY rmc DESC, semana_temporada)      AS pico_rmc,
           FIRST_VALUE(semana_temporada) OVER (PARTITION BY temporada ORDER BY estado DESC, semana_temporada)   AS ord_estado,
           FIRST_VALUE(semana)           OVER (PARTITION BY temporada ORDER BY estado DESC, semana_temporada)   AS pico_estado,
           SUM(campinas) OVER (PARTITION BY temporada) AS casos_campinas,
           SUM(rmc)      OVER (PARTITION BY temporada) AS casos_rmc,
           SUM(estado)   OVER (PARTITION BY temporada) AS casos_estado
    FROM semanal
)
SELECT DISTINCT temporada, casos_campinas, casos_rmc, casos_estado,
       pico_campinas, pico_rmc, pico_estado,
       ord_rmc - ord_campinas    AS rmc_menos_campinas,
       ord_estado - ord_campinas AS estado_menos_campinas
FROM picos
ORDER BY temporada;

-- Série semanal para os gráficos: Campinas, o resto da Região Metropolitana de
-- Campinas (19 municípios) e o resto do estado de SP, de ago/2013 até o último dado.
-- As 2 últimas semanas com casos ficam de fora, o mesmo corte de 06_temporada_atual.sql,
-- porque os casos recentes ainda estão sendo digitados.
WITH por_semana AS (
    SELECT n.se,
           SUM(n.municipio = '350950')                                       AS campinas,
           SUM(n.municipio <> '350950'
               AND n.municipio IN (SELECT municipio FROM municipios_rmc))    AS rmc_sem_campinas,
           SUM(n.municipio NOT IN (SELECT municipio FROM municipios_rmc))    AS estado_sem_rmc
    FROM notificacoes n
    WHERE n.classificacao IS NULL OR n.classificacao <> 5
    GROUP BY n.se
)
SELECT s.temporada, s.semana_temporada, s.ano, s.semana, s.se, s.inicio,
       COALESCE(p.campinas, 0)         AS campinas,
       COALESCE(p.rmc_sem_campinas, 0) AS rmc_sem_campinas,
       COALESCE(p.estado_sem_rmc, 0)   AS estado_sem_rmc
FROM semanas s
LEFT JOIN por_semana p ON p.se = s.se
WHERE s.temporada >= 2014
  AND s.se <= (SELECT se FROM semanas
               WHERE se < (SELECT MAX(se) FROM notificacoes WHERE municipio = '350950')
               ORDER BY se DESC LIMIT 1 OFFSET 1)
ORDER BY s.se;

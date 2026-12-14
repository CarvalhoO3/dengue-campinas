-- Visão geral de Campinas nas 13 temporadas completas (2014 a 2026).
-- Caso provável = toda notificação de morador de Campinas que a vigilância não
-- descartou (classificação 5). É a mesma regra dos boletins do Ministério da Saúde.
-- Temporada = da semana epidemiológica 31 (começo de agosto) até a semana 30 do ano
-- seguinte; leva o nome do ano em que termina.
SELECT
    COUNT(*)                                             AS casos_provaveis,
    COUNT(DISTINCT s.temporada)                          AS temporadas,
    MIN(s.inicio)                                        AS primeira_semana,
    MAX(s.inicio)                                        AS ultima_semana,
    SUM(n.classificacao IN (10, 11, 12, 1, 2, 3, 4))     AS confirmados_dengue,
    ROUND(100.0 * SUM(n.classificacao IN (10, 11, 12, 1, 2, 3, 4)) / COUNT(*), 1)
                                                         AS pct_confirmados,
    SUM(n.classificacao IS NULL)                         AS sem_classificacao,
    SUM(n.evolucao = 2)                                  AS obitos_por_dengue
FROM notificacoes n
JOIN semanas s ON s.se = n.se
WHERE n.municipio = '350950'
  AND (n.classificacao IS NULL OR n.classificacao <> 5)
  AND s.temporada BETWEEN 2014 AND 2026;

-- Uma linha por temporada em Campinas: tamanho, semana do pico e os sinais que
-- aparecem antes do pico. É a base da pergunta "dá para ver o surto chegando?".
WITH semanal AS (
    -- casos prováveis por semana (semanas sem caso entram com zero pelo LEFT JOIN)
    SELECT s.temporada, s.semana_temporada, s.ano, s.semana, s.se, s.inicio,
           COUNT(n.municipio) AS casos,
           SUM(n.evolucao = 2) AS obitos
    FROM semanas s
    LEFT JOIN notificacoes n
           ON n.se = s.se
          AND n.municipio = '350950'
          AND (n.classificacao IS NULL OR n.classificacao <> 5)
    WHERE s.temporada BETWEEN 2014 AND 2026
    GROUP BY s.se
),
ordenado AS (
    -- função de janela: posição de cada semana dentro da temporada pelo número de casos
    -- (em empate, vale a semana que veio primeiro)
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY temporada ORDER BY casos DESC, semana_temporada) AS posicao,
           SUM(casos)   OVER (PARTITION BY temporada) AS total_temporada
    FROM semanal
)
SELECT
    temporada,
    total_temporada                                                     AS casos,
    CASE WHEN total_temporada >= 20000 THEN 'epidemia' ELSE 'menor' END AS tipo,
    MAX(CASE WHEN posicao = 1 THEN casos END)                           AS casos_semana_pico,
    MAX(CASE WHEN posicao = 1 THEN semana END)                          AS semana_pico,
    MAX(CASE WHEN posicao = 1 THEN inicio END)                          AS inicio_semana_pico,
    -- agosto a dezembro: semanas 31 a 52/53 do ano anterior
    SUM(CASE WHEN ano < temporada THEN casos ELSE 0 END)                AS casos_ago_dez,
    -- janeiro e fevereiro: semanas 1 a 8 do ano da temporada
    SUM(CASE WHEN ano = temporada AND semana BETWEEN 1 AND 4 THEN casos ELSE 0 END) AS casos_se1_4,
    SUM(CASE WHEN ano = temporada AND semana BETWEEN 5 AND 8 THEN casos ELSE 0 END) AS casos_se5_8,
    SUM(CASE WHEN ano = temporada AND semana BETWEEN 1 AND 8 THEN casos ELSE 0 END) AS casos_se1_8,
    -- março a maio, aproximado pelas semanas 9 a 22
    ROUND(100.0 * SUM(CASE WHEN ano = temporada AND semana BETWEEN 9 AND 22 THEN casos ELSE 0 END)
          / total_temporada, 1)                                         AS pct_se9_22,
    SUM(obitos)                                                         AS obitos_por_dengue
FROM ordenado
GROUP BY temporada
ORDER BY temporada;

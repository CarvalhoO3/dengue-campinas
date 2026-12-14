-- Os 20 municípios da RMC em cada temporada: casos prováveis e semana do pico,
-- para a tabela do painel. Diferença de pico em semanas contra Campinas
-- (negativo = antes de Campinas). Municípios com menos de 100 casos na temporada
-- ficam sem semana de pico, porque o pico de poucos casos é ruído.
WITH semanal AS (
    SELECT n.municipio, s.temporada, s.semana_temporada, s.semana, COUNT(*) AS casos
    FROM notificacoes n
    JOIN semanas s ON s.se = n.se
    WHERE (n.classificacao IS NULL OR n.classificacao <> 5)
      AND s.temporada BETWEEN 2014 AND 2026
      AND n.municipio IN (SELECT municipio FROM municipios_rmc)
    GROUP BY n.municipio, s.se
),
ordenado AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY municipio, temporada ORDER BY casos DESC, semana_temporada) AS posicao,
           SUM(casos)   OVER (PARTITION BY municipio, temporada) AS total
    FROM semanal
)
SELECT m.nome AS municipio, o.temporada, o.total AS casos,
       CASE WHEN o.total >= 100 THEN o.semana END AS semana_pico,
       CASE WHEN o.total >= 100 AND c.total >= 100
            THEN o.semana_temporada - c.semana_temporada END AS semanas_vs_campinas
FROM ordenado o
JOIN municipios_rmc m ON m.municipio = o.municipio
JOIN ordenado c ON c.municipio = '350950' AND c.temporada = o.temporada AND c.posicao = 1
WHERE o.posicao = 1
ORDER BY o.temporada, o.total DESC;

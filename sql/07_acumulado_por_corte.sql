-- Entrada da previsão: para cada temporada completa e cada ponto de corte, quantos
-- casos Campinas já tinha acumulado e com quantos a temporada fechou.
-- Corte 0 = agosto a dezembro inteiro (ano anterior). Corte k = janeiro até a
-- semana epidemiológica k do ano da temporada (sem somar agosto a dezembro).
-- O analise.py lê este resultado e testa a regressão em cima dele.
WITH semanal AS (
    -- casos prováveis por semana; semana sem caso entra com zero pelo LEFT JOIN
    SELECT s.temporada, s.ano, s.semana, s.semana_temporada,
           COUNT(n.municipio) AS casos
    FROM semanas s
    LEFT JOIN notificacoes n
           ON n.se = s.se
          AND n.municipio = '350950'
          AND (n.classificacao IS NULL OR n.classificacao <> 5)
    WHERE s.temporada BETWEEN 2014 AND 2026
    GROUP BY s.se
),
acumulado AS (
    -- duas janelas: o acumulado dentro de cada pedaço da temporada (o ano anterior,
    -- de agosto a dezembro, e o ano da temporada, a partir de janeiro) e o total
    SELECT temporada, ano, semana,
           SUM(casos) OVER (PARTITION BY temporada, ano
                            ORDER BY semana_temporada
                            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS casos_no_trecho,
           SUM(casos) OVER (PARTITION BY temporada)                          AS casos_temporada
    FROM semanal
),
cortes(semana_corte) AS (
    VALUES (0), (2), (4), (6), (8), (10), (12)
)
SELECT c.semana_corte,
       a.temporada,
       MAX(a.casos_no_trecho) AS casos_ate_o_corte,  -- o acumulado só cresce: o máximo é o valor no corte
       MAX(a.casos_temporada) AS casos_temporada
FROM cortes c
JOIN acumulado a
  ON (c.semana_corte = 0 AND a.ano < a.temporada)
  OR (c.semana_corte > 0 AND a.ano = a.temporada AND a.semana <= c.semana_corte)
GROUP BY c.semana_corte, a.temporada
ORDER BY c.semana_corte, a.temporada;

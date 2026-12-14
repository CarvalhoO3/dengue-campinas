# Dengue em Campinas: dá para saber em fevereiro se vem epidemia?

Português | [English](README.en.md)

Em parte, e com margem de erro larga. Com os casos de janeiro até a semana epidemiológica 8 (fim de fevereiro), uma regressão simples prevê o tamanho da temporada com erro típico de **1,95 vezes** para mais ou para menos (intervalo de 95% por bootstrap: 1,49 a 2,98 vezes). Quem só chuta a média das outras temporadas erra 3,96 vezes, mas com 13 temporadas essa diferença não passa no teste bilateral (p = 0,078). Como alarme, a conta reconheceu **3 das 5 epidemias** e deixou passar 2013/14 e 2018/19. Somando as temporadas menores, acertou 11 de 13; a regra que nunca aponta epidemia acertaria 8 de 13. A estimativa chega cerca de 7 semanas antes do pico típico, que cai perto de 12 de abril.

São 340.187 casos prováveis de dengue de moradores de Campinas em 13 temporadas (2013/14 a 2025/26), das notificações do SINAN. O calendário semana a semana, as temporadas e o teste da previsão estão no [painel interativo](https://carvalhoo3.github.io/dengue-campinas/painel.html).

![Calendário da dengue em Campinas: cada linha é uma temporada, e a cor escura se repete de março a maio](graficos/calendario_dengue.png)

## Por que fevereiro

Quem organiza plantão, estoque de soro e testes e mutirão contra criadouros precisa decidir antes do pico, e o pico de Campinas é previsível no calendário. Nas 5 temporadas de epidemia (20 mil casos ou mais), ele caiu entre as semanas 14 e 19 (de 5 de abril a 10 de maio, no calendário de 2026), e de 74,0% a 92,7% dos casos ficaram entre março e maio. Essas 5 temporadas somam 88,5% de todos os casos do período; a maior, 2023/24, teve 120.005 casos e 8.518 numa só semana. Fora delas, nenhuma passou de 10.858.

O que muda de um ano para outro é o tamanho. A pergunta que guiou o projeto foi: qual é a semana mais cedo em que os próprios casos já dizem se a temporada vai ser uma epidemia, e com que erro?

## Tentativa 1: o fim do ano anterior

O aviso mais cedo possível seria olhar agosto a dezembro. Ajustei uma reta entre o logaritmo dos casos até o corte e o logaritmo do total da temporada (as temporadas vão de 286 a 120.005 casos, por isso o log) e previ cada temporada com um modelo ajustado sem ela, a validação "deixa uma de fora". O erro é medido em vezes: 2 vezes quer dizer que a previsão deu metade ou o dobro do real.

Deu errado. A correlação em log ficou em 0,45 e o erro típico em 7,91 vezes, pior do que chutar a média. Em 2018/19 foram 73 casos de agosto a dezembro, e a temporada fechou com 26.139.

## Tentativa 2: janeiro, de duas em duas semanas

Mudei o corte para os casos de janeiro em diante e fui avançando a semana. O resultado completo está em [`resultados/08_previsao_tamanho.csv`](resultados/08_previsao_tamanho.csv):

| Casos usados | Semanas até o pico típico | Erro típico | IC 95% (bootstrap) | Ganhou da média | p (unilateral) | Acertou epidemia ou não |
|---|---|---|---|---|---|---|
| agosto a dezembro | | 7,91 vezes | 1,91 a 10,14 | 8 de 13 | 0,569 | 8 de 13 |
| janeiro até a semana 2 | 13 | 4,92 vezes | 1,82 a 5,53 | 7 de 13 | 0,161 | 10 de 13 |
| janeiro até a semana 4 | 11 | 3,08 vezes | 1,68 a 5,62 | 7 de 13 | 0,122 | 10 de 13 |
| janeiro até a semana 6 | 9 | 2,37 vezes | 1,70 a 4,54 | 8 de 13 | 0,074 | 11 de 13 |
| **janeiro até a semana 8** | **7** | **1,95 vezes** | **1,49 a 2,98** | **8 de 13** | **0,039** | **11 de 13** |
| janeiro até a semana 10 | 5 | 1,87 vezes | 1,38 a 2,49 | 9 de 13 | 0,015 | 11 de 13 |
| janeiro até a semana 12 | 3 | 1,53 vezes | 1,14 a 2,12 | 12 de 13 | 0,004 | 12 de 13 |

O erro cai a cada corte, e a folga até o pico também. Fiquei com a semana 8. Na última coluna, a régua de comparação é a regra que nunca aponta epidemia: ela acerta 8 de 13, porque 8 das 13 temporadas foram menores.

![Erro típico da previsão em cada ponto de corte, com o intervalo de 95% de cada um](graficos/antecedencia.png)

## A consulta que alimenta a previsão

Os casos acumulados até cada corte saem de [`sql/07_acumulado_por_corte.sql`](sql/07_acumulado_por_corte.sql), que o `analise.py` roda no SQLite antes de ajustar a regressão. A primeira CTE conta os casos por semana, com `LEFT JOIN` num calendário para que semana sem caso entre com zero. A segunda usa duas funções de janela: uma soma acumulada dentro de cada pedaço da temporada (agosto a dezembro, e depois janeiro em diante) e o total da temporada. A terceira lista os cortes.

```sql
WITH semanal AS (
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
       MAX(a.casos_no_trecho) AS casos_ate_o_corte,
       MAX(a.casos_temporada) AS casos_temporada
FROM cortes c
JOIN acumulado a
  ON (c.semana_corte = 0 AND a.ano < a.temporada)
  OR (c.semana_corte > 0 AND a.ano = a.temporada AND a.semana <= c.semana_corte)
GROUP BY c.semana_corte, a.temporada
ORDER BY c.semana_corte, a.temporada;
```

Como o acumulado só cresce, o `MAX` de cada grupo é o valor no corte. Para não confiar na consulta às cegas, o script refaz a mesma soma em pandas a partir da série semanal e para com erro se os dois resultados divergirem. As outras consultas da pasta `sql/` usam `ROW_NUMBER()` e `FIRST_VALUE()` por temporada para achar a semana do pico de Campinas e dos vizinhos.

## Quanto dá para confiar no 1,95

Com 13 temporadas, cada número tem incerteza grande, e preferi mostrar isso a esconder.

O intervalo do erro típico vem de bootstrap: sorteei 10.000 vezes, com reposição, as 13 temporadas já testadas e recalculei a mediana em cada sorteio (semente fixa, então o resultado se repete). Com tão poucos pontos a mediana sorteada só pode assumir os 13 valores observados, então o intervalo é grosseiro. Na semana 8 ele vai de 1,49 a 2,98 vezes. Esse intervalo é só do erro do modelo e não serve para comparar com a média; a comparação está no teste abaixo.

A comparação com a média é justa porque as duas previsões são feitas nas mesmas temporadas, cada uma sem ver a temporada prevista. Para testar se o modelo erra menos, usei um teste exato de permutação pareado: em cada temporada calculei a diferença entre os dois erros (em log) e listei as 8.192 maneiras de trocar os sinais dessas 13 diferenças. Na semana 8 o p é 0,039 na hipótese de que o modelo é melhor e 0,078 no teste bilateral. O modelo ganhou da média em 8 das 13 temporadas. Perdeu em 2015/16, 2018/19, 2021/22, 2022/23 e 2025/26; tirando 2018/19, eram temporadas de tamanho médio, em que chutar a média já acerta bem. O pior caso foi 2021/22: 180 casos até a semana 8, previsão de 1.546 e fechamento com 10.858, 7,02 vezes acima ([`resultados/09_previsao_fevereiro_por_temporada.csv`](resultados/09_previsao_fevereiro_por_temporada.csv)).

O acerto de "epidemia ou não" (11 de 13) tem intervalo exato de Clopper-Pearson de 55% a 98%, e boa parte dele vem das temporadas menores: a regra que nunca aponta epidemia já acerta 8 de 13, o mesmo que o corte de agosto a dezembro. Nas epidemias, a conta reconheceu 3 das 5. Não chamar de epidemia nenhuma temporada menor também diz pouco, porque a conta quase nunca aponta epidemia. As duas epidemias perdidas foram subestimadas: 2013/14 teve 1.473 casos até a semana 8, previsão de 14.236 e fechou com 42.465; 2018/19 teve 431, previsão de 4.020 e fechou com 26.139. Nas duas o pico veio mais tarde que o típico (semanas 16 e 19).

## Decisões que tomei, e as que eu mudaria

Chamei de caso provável toda notificação que a vigilância não descartou (classificação diferente de 5), a regra dos boletins do Ministério da Saúde. Os arquivos anuais não seguem um padrão só: 2014, 2015 e de 2022 em diante já vêm sem os descartados, e os outros trazem tudo. Essa regra dá o mesmo resultado nos dois formatos. O arquivo de 2013 usa a classificação antiga (dengue clássica, com complicações, hemorrágica) e entra pela mesma regra.

Defini a temporada da semana 31 (começo de agosto) até a semana 30 do ano seguinte, porque a dengue atravessa a virada do ano. Contei pelo município de residência, Campinas (código IBGE 350950).

A primeira régua, com agosto a dezembro, foi um erro meu: parecia o aviso mais útil e se mostrou pior do que não olhar nada. Deixei esse resultado no projeto porque ele explica por que o corte ficou em fevereiro.

Na primeira versão do README eu escrevi "erra 1,9 vezes" a partir de um valor de 1,95 arredondado no texto. Agora o script grava o número com duas casas e o texto usa o mesmo valor do CSV.

Escolhi a semana 8 antes de calcular os testes, pelo equilíbrio entre erro e folga: é o primeiro corte que acerta dentro do dobro em mais da metade das temporadas (54%) e ainda deixa cerca de 7 semanas até o pico. Depois de calcular, vi que o teste bilateral só fica abaixo de 0,05 a partir da semana 10 (p = 0,029), com 5 semanas de folga. Mantive a semana 8 e deixo as duas opções na tabela, para quem precisar de mais certeza trocar tempo por ela.

Testei os vizinhos como aviso antecipado. Nas epidemias, os outros 19 municípios da Região Metropolitana, somados, fizeram o pico de 0 a 4 semanas antes de Campinas, e em 1 das 13 temporadas fizeram depois. Servem para confirmar a subida, e rendem pouco tempo.

## O que a fonte não conta

O SINAN registra notificação. Uma temporada com mais procura por atendimento ou mais testagem pode parecer maior sem que a transmissão tenha mudado na mesma proporção, e o arquivo não permite separar as duas coisas.

Caso provável inclui notificações ainda em investigação. Das 340.187, 99,6% acabaram classificadas como dengue e 31 ficaram sem classificação.

O dado de 2026 é preliminar e entra com atraso. A temporada 2026/27 tinha 1.240 casos até a semana 45, mais do que qualquer temporada anterior a 2023/24 no mesmo ponto (no máximo 404), e isso sozinho não prevê nada: em 2018/19 eram 46 nesse ponto e a temporada fechou com 26.139. A conta que vale para 2026/27 é a do fim de fevereiro de 2027, e ela também vai sofrer com o atraso de digitação das últimas semanas.

O arquivo não traz população, chuva nem temperatura. Os números são contagens, sem taxa por 100 mil habitantes, e a previsão usa só os próprios casos.

Em município pequeno o pico é ruído; na tabela da região, quem teve menos de 100 casos na temporada fica sem semana de pico. As datas do texto ("perto de 12 de abril") usam o calendário de 2026 só para leitura.

Esta é uma análise de dados históricos de notificação e não traz orientação médica. Em caso de sintomas, procure um serviço de saúde.

## Próximos passos

Corrigir o atraso de notificação das últimas semanas (nowcasting) antes de rodar a conta em fevereiro, porque é exatamente ali que o dado está incompleto.

Juntar os 20 municípios da Região Metropolitana num modelo só, para ter mais do que 13 pontos e um intervalo mais estreito.

Testar chuva e temperatura do INMET como variáveis extras e ver se elas pegam as epidemias de pico tardio, como 2013/14 e 2018/19.

Trocar contagem por taxa com as estimativas de população do IBGE, para comparar Campinas com os vizinhos em pé de igualdade.

## Fonte e licença

Os dados vêm do conjunto [Arboviroses: Dengue, no Portal de Dados Abertos do SUS](https://dadosabertos.saude.gov.br/dataset/arboviroses-dengue) (SINAN, Ministério da Saúde), um CSV compactado por ano, de `DENGBR13.csv.zip` a `DENGBR26.csv.zip`, baixados em 07/12/2026.

O reuso se apoia no [Decreto 8.777/2016](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm) (art. 2º, III, e art. 3º, IV), que trata dos dados abertos do governo federal e prevê o reuso citando a fonte. Na consulta de 14/12/2026, a página do conjunto não informava uma licença própria: o campo de licença mostra só um texto genérico. O rodapé do portal diz: "Todo o conteúdo deste site está publicado sob a licença Creative Commons Atribuição-SemDerivações 3.0". Este projeto não copia texto do site, publica apenas números agregados e cita a fonte. Do arquivo, o `analise.py` guarda só município, semana dos primeiros sintomas, classificação, internação e evolução; nada que identifique uma pessoa entra no banco, que fica em `dados/`, fora do Git.

O código está sob a [licença MIT](LICENSE).

## Rodar de novo

Python 3.9 ou mais novo, com pandas, numpy e matplotlib. Na pasta do projeto, no PowerShell (os arquivos são grandes e levam alguns minutos):

```powershell
mkdir dados
foreach ($a in 13..26) {
  curl.exe -L -o "dados\DENGBR$a.csv.zip" "https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/SINAN/Dengue/csv/DENGBR$a.csv.zip"
}
python -I analise.py
```

O script confere cada arquivo, monta o banco SQLite, roda as consultas de `sql/`, testa a previsão e reescreve `resultados/`, `graficos/` e o `painel.html` (a partir de `painel_modelo.html`). Para repetir sem reler os arquivos, use `python -I analise.py --reusar-banco`. O Ministério da Saúde atualiza os arquivos de tempos em tempos, e baixar de novo pode mudar os números da temporada atual.

# Dengue em Campinas: em que mês dá para saber se vem epidemia

Português | [English](README.en.md)

No fim de fevereiro. Com os casos de janeiro até a semana 8, uma regressão simples prevê o tamanho da temporada com erro típico de cerca de 1,9 vezes para mais ou para menos, contra 4,0 vezes de quem só chuta a média, e a resposta chega umas 7 semanas antes do pico típico. A primeira régua que testei, com os casos de agosto a dezembro, errou 7,9 vezes: pior do que não olhar dado nenhum.

A base são 340.187 casos prováveis de dengue em 13 temporadas (2013/14 a 2025/26), das notificações do SINAN. O calendário interativo, as temporadas e a régua de previsão estão no [painel](https://carvalhoo3.github.io/dengue-campinas/painel.html).

![Calendário da dengue em Campinas: cada linha é uma temporada, e a cor escura se repete de março a maio](graficos/calendario_dengue.png)

Abaixo está o caminho até essa resposta, na ordem das dúvidas.

## 1. O que baixei e o que deixei de fora

Os dados vêm do conjunto [Arboviroses: Dengue, no Portal de Dados Abertos do SUS](https://dadosabertos.saude.gov.br/dataset/arboviroses-dengue) (SINAN, Ministério da Saúde): um CSV compactado por ano, de `DENGBR13.csv.zip` a `DENGBR26.csv.zip`, baixados em 07/12/2026. Cada linha é uma notificação.

Licença: a página do conjunto traz "Creative Commons Atribuição" (CC BY). Como dado aberto do governo federal, vale também o [Decreto 8.777/2016](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm) (art. 2º, III, e art. 3º, IV): reuso livre, citando a fonte. O rodapé do portal mostra outro aviso, Creative Commons Atribuição-SemDerivações 3.0 (CC BY-ND 3.0), que vale para os textos e as páginas do site; os dados do conjunto têm licença própria (CC BY). A primeira versão deste README só citava a CC BY, e acrescentei essa explicação num commit separado. O projeto usa só os dados, não copia texto do site e publica apenas números agregados. Fonte citada: SINAN, Ministério da Saúde.

Do arquivo, o `analise.py` guarda só município, semana dos primeiros sintomas, classificação, internação e evolução. Nada que identifique uma pessoa entra no banco SQLite, que fica em `dados/`, fora do Git.

## 2. Decidir o que conta como caso

Os arquivos anuais não seguem o mesmo padrão. Alguns anos (2014, 2015 e de 2022 em diante) já vêm sem as notificações descartadas, e os outros trazem tudo. Escolhi chamar de caso provável toda notificação que a vigilância não descartou (classificação diferente de 5), a regra dos boletins do Ministério da Saúde, porque ela dá o mesmo resultado nos dois formatos. O arquivo de 2013 usa a classificação antiga (dengue clássica, com complicações, hemorrágica) e também entra por essa regra.

A temporada vai da semana epidemiológica 31 (começo de agosto) até a semana 30 do ano seguinte, porque a dengue sobe no verão e atravessa a virada do ano. O filtro é o município de residência: Campinas, código IBGE 350950. Os outros 19 municípios da Região Metropolitana e o resto do estado entram só para comparação.

## 3. O calendário se repete

Cinco temporadas passaram de 20 mil casos (2013/14, 2014/15, 2018/19, 2023/24 e 2024/25) e somam 88,5% de todos os casos do período. A maior, 2023/24, teve 120.005 casos e 8.518 numa só semana; fora das cinco, nenhuma passou de 10.858. Nessas epidemias o pico caiu sempre entre as semanas 14 e 19 (de 5 de abril a 10 de maio, no calendário de 2026), e de 74,0% a 92,7% dos casos ficaram entre as semanas 9 e 22, de março a maio. Somando as 13 temporadas, a semana mediana do pico é a 15, perto de 12 de abril.

Para achar o pico de cada temporada, a consulta [`sql/01_temporadas.sql`](sql/01_temporadas.sql) conta os casos por semana numa CTE, com `LEFT JOIN` num calendário para que semana sem caso entre com zero, e depois ordena as semanas de cada temporada com uma função de janela. A semana que fica na posição 1 é o pico, e a mesma janela soma o total da temporada:

```sql
WITH semanal AS (
    SELECT s.temporada, s.ano, s.semana, s.inicio,
           COUNT(n.municipio) AS casos
    FROM semanas s
    LEFT JOIN notificacoes n
           ON n.se = s.se
          AND n.municipio = '350950'
          AND (n.classificacao IS NULL OR n.classificacao <> 5)
    WHERE s.temporada BETWEEN 2014 AND 2026
    GROUP BY s.se
),
ordenado AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY temporada ORDER BY casos DESC, semana_temporada) AS posicao,
           SUM(casos)   OVER (PARTITION BY temporada) AS total_temporada
    FROM semanal
)
SELECT temporada,
       total_temporada                                AS casos,
       MAX(CASE WHEN posicao = 1 THEN semana END)     AS semana_pico,
       SUM(CASE WHEN ano = temporada AND semana BETWEEN 1 AND 8
                THEN casos ELSE 0 END)                AS casos_se1_8
FROM ordenado
GROUP BY temporada;
```

O trecho está resumido. O arquivo completo também separa os casos de agosto a dezembro, a parte de março a maio e os óbitos, e as outras seis consultas da pasta `sql/` cobrem a série semanal, o perfil médio do ano, os vizinhos e a temporada atual.

## 4. Primeira régua: agosto a dezembro. Não serviu

Se o calendário se repete, a pergunta seguinte é se os primeiros casos já dizem o tamanho do que vem. O aviso mais cedo possível seria olhar o fim do ano anterior, e esse foi o primeiro corte do teste: somar os casos de agosto a dezembro e prever com eles o total da temporada.

O teste ajusta uma reta entre o logaritmo dos casos até o corte e o logaritmo do total (as temporadas vão de 286 a 120.005 casos, por isso o log). Cada temporada é prevista por um modelo ajustado sem ela, a validação "deixa uma de fora". O erro é medido em vezes: 2 vezes significa que a previsão deu metade ou o dobro do real. A base de comparação é chutar a média das outras temporadas, que erra tipicamente 4,0 vezes.

Com agosto a dezembro, a correlação em log ficou em 0,45 e o erro típico em 7,9 vezes. A previsão caiu dentro do dobro em só 30,8% das temporadas. O fim do ano anterior quase não diz nada: 2018/19 teve 73 casos de agosto a dezembro e fechou com 26.139; 2025/26 teve 3.376 e fechou com 7.132.

## 5. Mudei o corte para janeiro

Passei a cortar em janeiro, de duas em duas semanas. O resultado de cada corte está em [`resultados/07_previsao_tamanho.csv`](resultados/07_previsao_tamanho.csv):

| Casos usados | Semanas antes do pico típico | Correlação (log) | Erro típico | Dentro do dobro |
|---|---|---|---|---|
| agosto a dezembro | | 0,45 | 7,91 vezes | 30,8% |
| janeiro até a semana 2 | 13 | 0,75 | 4,92 vezes | 30,8% |
| janeiro até a semana 4 | 11 | 0,77 | 3,08 vezes | 38,5% |
| janeiro até a semana 6 | 9 | 0,82 | 2,37 vezes | 38,5% |
| janeiro até a semana 8 | 7 | 0,88 | 1,95 vezes | 53,8% |
| janeiro até a semana 10 | 5 | 0,92 | 1,87 vezes | 61,5% |
| janeiro até a semana 12 | 3 | 0,96 | 1,53 vezes | 69,2% |

O erro cai a cada semana, mas a antecedência também. Fiquei com a semana 8, o fim de fevereiro: é o primeiro corte que acerta dentro do dobro em mais da metade das temporadas (54%) e ainda deixa cerca de 7 semanas até o pico. Na primeira versão eu escrevi "erra 1,9 vezes"; como o CSV mostra 1,95, troquei por "cerca de 1,9" em todo o texto.

Essa régua separa temporada pequena de epidemia. O número exato ela não acerta.

![Erro da previsão para cada ponto de corte: cai de 7,9 vezes com agosto a dezembro para cerca de 1,9 vezes com janeiro até a semana 8](graficos/antecedencia.png)

## 6. Os vizinhos avisam antes? Pouco

Outra pergunta da lista era se os outros 19 municípios da Região Metropolitana, somados, mostram a subida antes de Campinas. Nas epidemias eles fizeram o pico de 0 a 4 semanas antes, e em 1 das 13 temporadas fizeram depois. Servem para confirmar a subida; como aviso antecipado, rendem pouco tempo.

## 7. A temporada que está começando

Até a semana 45 de 2026, a temporada 2026/27 tinha 1.240 casos prováveis (dado preliminar), mais do que qualquer temporada anterior a 2023/24 no mesmo ponto, que chegaram no máximo a 404. Esse número sozinho não prevê nada: em 2018/19 eram 46 nesse ponto e a temporada fechou com 26.139; em 2025/26 eram 2.350 e ela fechou com 7.132. A conta que vale para 2026/27 é a do fim de fevereiro de 2027.

## Para quem decide em fevereiro

Fevereiro é o mês de decisão. A ação contra criadouros e a comunicação rendem mais em janeiro e fevereiro, enquanto ainda dá para mudar a curva. No fim de fevereiro, rodar a conta com os casos das semanas 1 a 8; se ela apontar epidemia, preparar atendimento e equipes para o pico de abril.

O mesmo calendário serve a quem contrata em Campinas. Hospitais, clínicas e planos de saúde podem reforçar plantão e estoque de soro e testes para abril. Indústria, logística e energia podem planejar cobertura de faltas e turnos do fim de março ao começo de maio, com a decisão tomada em fevereiro.

É uma análise de dados históricos de notificação, sem orientação médica. Em caso de sintomas, procure um serviço de saúde.

## Onde essa conta é fraca

Treze temporadas é pouco. Uma temporada fora do padrão muda bastante o erro, então a régua é aproximada.

O dado de 2026 é preliminar e entra no sistema com atraso; por isso o corte da temporada atual fica 2 semanas antes da última semana com caso.

O SINAN não traz população nem clima. Os números são contagens de casos, sem taxa por 100 mil habitantes, e a previsão usa só os próprios casos, sem chuva ou temperatura.

Caso provável inclui notificações ainda em investigação.

Em município pequeno o pico é ruído: na tabela da região, quem teve menos de 100 casos na temporada fica sem semana de pico.

As datas do texto ("perto de 12 de abril") usam o calendário de 2026 só para leitura; em outros anos a semana começa alguns dias antes ou depois.

## Rodar de novo

Python 3.9 ou mais novo, com pandas, numpy e matplotlib (`python -m pip install pandas numpy matplotlib`). Baixe os 14 arquivos anuais para `dados/` (PowerShell, na pasta do projeto; são grandes) e rode o script:

```powershell
mkdir dados
foreach ($a in 13..26) {
  curl.exe -L -o "dados\DENGBR$a.csv.zip" "https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/SINAN/Dengue/csv/DENGBR$a.csv.zip"
}
python -I analise.py
```

O script confere cada arquivo, monta o banco, roda as consultas, testa a previsão e reescreve `resultados/`, `graficos/` e o `painel.html` (a partir de `painel_modelo.html`). Leva alguns minutos; para repetir sem reler os arquivos, use `--reusar-banco`. Se o `-I` esconder o pandas instalado só para o seu usuário, use um ambiente virtual.

O Ministério da Saúde atualiza os arquivos de tempos em tempos, e baixar de novo muda os números da temporada atual.

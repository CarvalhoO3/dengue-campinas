# Dengue em Campinas: quando os casos sobem e quanto antes dá para ver

Português | [English](README.en.md)

**Pergunta:** em que época do ano a dengue sobe em Campinas, e quanto antes dá para saber se a temporada vai virar epidemia?

**Resultado em 30 segundos** (340.187 casos prováveis em 13 temporadas, 2013/14 a 2025/26):

- **88,5% dos casos** vieram de 5 das 13 temporadas, as de epidemia; nelas o pico caiu entre 5 de abril e 10 de maio (semanas 14 a 19).
- Com os casos de janeiro até o fim de fevereiro, uma previsão simples erra o tamanho da temporada em **cerca de 1,9 vezes** (sem olhar os casos, 4,0 vezes), cerca de **7 semanas antes** do pico típico.
- Os casos de agosto a dezembro quase não dizem nada: prever por eles erra 7,9 vezes, pior do que chutar a média.

**[Ver o painel](https://carvalhoo3.github.io/dengue-campinas/painel.html)**

![Calendário da dengue em Campinas: cada linha é uma temporada, e a cor escura se repete de março a maio](graficos/calendario_dengue.png)

Projeto de portfólio de análise de dados com as notificações de dengue do SINAN (Ministério da Saúde): SQL em SQLite, Python com uma previsão testada e um painel interativo.

## Pergunta de negócio

Quando a dengue sobe em Campinas e quanto antes dá para ver o surto chegando?

1. Em que semanas do ano os casos se concentram.
2. Quantas temporadas viram epidemia e quanto pesam no total.
3. Com quantas semanas de antecedência dá para prever o tamanho da temporada.
4. Se os municípios vizinhos da Região Metropolitana avisam antes.
5. Como começou a temporada 2026/27.
6. O que fazer com isso: em que mês decidir.

## Dados

- **Fonte:** [Arboviroses: Dengue, Portal de Dados Abertos do SUS](https://dadosabertos.saude.gov.br/dataset/arboviroses-dengue) (SINAN, Ministério da Saúde), um arquivo CSV compactado por ano (`DENGBR13.csv.zip` a `DENGBR26.csv.zip`). Cada linha é uma notificação.
- **Licença:** a página do conjunto traz a licença "Creative Commons Atribuição" (CC BY). Como dado aberto do governo federal, vale também o [Decreto 8.777/2016](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm) (art. 2º, III, e art. 3º, IV): reuso livre, citando a fonte. Fonte citada: SINAN, Ministério da Saúde. O aviso no rodapé do portal (Creative Commons Atribuição-SemDerivações 3.0, ou CC BY-ND 3.0) vale para os textos e as páginas do site; os dados do conjunto têm licença própria (CC BY). Este projeto usa só os dados, sem copiar textos do site, e publica apenas números agregados.
- **Período:** temporadas de agosto a julho, de 2013/14 a 2025/26 (13 completas), mais a 2026/27 até a semana 45 de 2026, com dado preliminar. Arquivos baixados em 07/12/2026.
- **Filtros:** moradores de Campinas (código IBGE 350950) pela semana dos primeiros sintomas. Para a comparação com os vizinhos, os outros 19 municípios da Região Metropolitana de Campinas e o resto do estado de SP.
- **Privacidade:** o `analise.py` guarda só município, semana, classificação, internação e evolução. Nenhum dado que identifique pessoa entra no banco, e o repositório tem só números agregados.

## O que foi feito

O `analise.py` lê os 14 arquivos anuais em pedaços, confere cada um, monta um banco SQLite em `dados/` (fora do Git), roda as consultas da pasta `sql/` e salva cada resultado em `resultados/`:

- `00_visao_geral.sql`: casos prováveis, confirmados e óbitos no período.
- `01_temporadas.sql`: uma linha por temporada, com tamanho, semana do pico e os casos antes do pico.
- `02_semanal.sql`: série semanal de Campinas, do resto da região e do resto do estado.
- `03_perfil_sazonal.sql`: a parte média dos casos da temporada que cai em cada semana do ano.
- `04_picos_regiao.sql`: semana do pico de Campinas contra a dos vizinhos.
- `05_municipios_rmc.sql`: casos e pico de cada um dos 20 municípios da região.
- `06_temporada_atual.sql`: a temporada 2026/27 comparada com as anteriores no mesmo ponto.

Depois o Python testa a previsão (`resultados/07_previsao_tamanho.csv`), faz os gráficos de `graficos/` e gera `resultados/numeros.json`, `resultados/conclusoes.md` e o `painel.html`.

## SQL em destaque

Resumo de cada temporada, com CTE (`WITH`) e funções de janela (`ROW_NUMBER() OVER` e `SUM() OVER`). Arquivo completo em [`sql/01_temporadas.sql`](sql/01_temporadas.sql), executado pelo `analise.py`.

A primeira CTE conta os casos de cada semana (semanas sem caso entram com zero). A segunda numera as semanas de cada temporada pelo número de casos, e a semana número 1 é o pico. A mesma janela soma o total da temporada sem precisar de outra consulta.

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

(Versão resumida; a consulta completa também traz a maior semana, os casos de agosto a dezembro, a parte entre março e maio e os óbitos.)

## Estatística em Python: dá para prever o tamanho da temporada?

A pergunta é: olhando só os casos até um certo ponto do ano, dá para saber se a temporada vai ser pequena ou uma epidemia?

- Para cada ponto de corte (agosto a dezembro; janeiro até a semana 2, 4, 6, 8, 10 e 12), o script ajusta uma reta entre o logaritmo dos casos até o corte e o logaritmo do total da temporada. O logaritmo é usado porque as temporadas vão de 286 a 120.005 casos.
- O teste é honesto: cada temporada é prevista por um modelo feito sem ela (validação "deixa uma de fora"). O erro é medido em "vezes": 2 vezes quer dizer que a previsão deu metade ou o dobro do real.
- A comparação é com não olhar os casos: chutar a média das outras temporadas erra tipicamente 4,0 vezes.

Resultado (`resultados/07_previsao_tamanho.csv`): com agosto a dezembro, a correlação em log é 0,45 e o erro típico é 7,9 vezes, pior que o chute. Com janeiro até a semana 8, a correlação sobe para 0,88, o erro cai para cerca de 1,9 vezes e a previsão fica dentro do dobro em 54% das temporadas. Na prática, a conta separa bem "temporada pequena" de "epidemia", mas não acerta o número exato.

![Erro da previsão para cada ponto de corte: cai de 7,9 vezes com agosto a dezembro para cerca de 1,9 vezes com janeiro até a semana 8](graficos/antecedencia.png)

## Cuidados nas contas

- **Caso provável** é toda notificação que a vigilância não descartou (classificação diferente de 5), a mesma regra dos boletins do Ministério da Saúde. Inclui casos ainda em investigação.
- **Arquivos diferentes entre si.** Alguns anos (como 2014, 2015 e de 2022 em diante) já vêm publicados sem as notificações descartadas; os outros trazem tudo. Tirar a classificação 5 dá a mesma regra nos dois casos. O arquivo de 2013 usa a classificação antiga (dengue clássica, com complicações, hemorrágica), e também entra.
- **Temporada** vai da semana epidemiológica 31 (começo de agosto) até a semana 30 do ano seguinte, porque a dengue sobe no verão e atravessa a virada do ano.
- **Só 13 temporadas.** A previsão é uma régua aproximada; com tão poucos anos, uma temporada fora do padrão muda bastante o erro.
- **Dado de 2026 preliminar.** Casos recentes entram no sistema com atraso. Por isso o corte da temporada atual fica 2 semanas antes da última semana com caso.
- **Contagens, sem taxa.** O SINAN não traz população, então os números são de casos, não por 100 mil habitantes.
- **Sem chuva nem temperatura.** O SINAN não traz clima; a previsão usa só os próprios casos.
- **Pico de município pequeno é ruído.** Na tabela da região, município com menos de 100 casos na temporada fica sem semana de pico.
- **Data das semanas.** As datas do texto ("perto de 12 de abril") usam o calendário de 2026 só para leitura; em outros anos a semana começa alguns dias antes ou depois.

## Conclusões

Números gerados pelo `analise.py` (também em `resultados/conclusoes.md`):

1. Volume: Campinas teve 340.187 casos prováveis de dengue em 13 temporadas (de agosto a julho, 2013/14 a 2025/26). As 5 temporadas de epidemia, com 20 mil casos ou mais (2013/14, 2014/15, 2018/19, 2023/24, 2024/25), somam 88,5% de todos eles. A maior foi 2023/24, com 120.005 casos e 8.518 numa só semana. Nenhuma outra temporada passou de 10.858.
2. Quando sobe: nas 5 epidemias, o pico caiu entre as semanas epidemiológicas 14 e 19 (por volta de 5 de abril a 10 de maio), e de 74,0% a 92,7% dos casos da temporada ficaram entre as semanas 9 e 22 (março a maio). Somando todas as temporadas, a semana do pico mediana é a 15, perto de 12 de abril.
3. Quanto antes dá para ver: os casos de agosto a dezembro quase não dizem o tamanho da temporada (correlação 0,45 em escala log): prever por eles erra tipicamente 7,9 vezes, mais do que chutar a média das outras temporadas (4,0 vezes). Com os casos de janeiro até a semana 8 (fim de fevereiro), uma regressão simples erra tipicamente cerca de 1,9 vezes para mais ou para menos e acerta dentro do dobro em 54% das temporadas, testando cada temporada com um modelo que não a viu. São só 13 temporadas, então é uma régua aproximada. Isso dá cerca de 7 semanas de antecedência em relação ao pico típico.
4. Vizinhos: nas epidemias, os outros 19 municípios da Região Metropolitana, somados, fizeram o pico de 0 a 4 semanas antes de Campinas. Em 1 das 13 temporadas a região fez o pico depois. Olhar os vizinhos ajuda a confirmar a subida, mas dá pouca vantagem de tempo.
5. Temporada atual (2026/27, dado preliminar): até a semana 45 de 2026 foram 1.240 casos prováveis, mais do que qualquer temporada antes de 2023/24 no mesmo ponto (no máximo 404). Esse número sozinho não prevê epidemia: em 2018/19 eram 46 nesse ponto e a temporada fechou com 26.139; em 2025/26 eram 2.350 e ela fechou com 7.132.

## O que eu faria com isso

Usar fevereiro como mês de decisão. A ação contra criadouros e a comunicação valem mais em janeiro e fevereiro, quando ainda dá tempo de mudar a curva. No fim de fevereiro, rodar a conta com os casos das semanas 1 a 8; se ela apontar epidemia, preparar atendimento e equipes para o pico de abril.

Para empresas de Campinas, o mesmo calendário serve: hospitais, clínicas e planos de saúde podem reforçar plantão e estoque de soro e testes para abril; indústria, logística e energia podem planejar cobertura de faltas e turnos do fim de março ao começo de maio, decidindo em fevereiro.

Esta é uma análise de dados históricos de notificação. Não traz orientação médica: em caso de sintomas, procure um serviço de saúde.

## Como rodar

Precisa de Python 3.9 ou mais novo, com pandas, numpy e matplotlib:

```
python -m pip install pandas numpy matplotlib
```

O `-I` nos comandos abaixo faz o Python ignorar pacotes instalados só para o seu usuário. Se aparecer "No module named pandas", instale num ambiente virtual (`python -m venv .venv`, ative e rode o pip de novo) ou rode sem o `-I`.

Baixe os 14 arquivos anuais (são grandes) para a pasta `dados/` (PowerShell, dentro da pasta do projeto). Os links são os da página do conjunto no Portal de Dados Abertos do SUS:

```powershell
mkdir dados
foreach ($a in 13..26) {
  curl.exe -L -o "dados\DENGBR$a.csv.zip" "https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/SINAN/Dengue/csv/DENGBR$a.csv.zip"
}
```

Depois:

```
python -I analise.py
```

Leva alguns minutos, porque lê as notificações do Brasil inteiro. Ele imprime a conferência de cada arquivo e as conclusões, e atualiza `resultados/` (CSVs, `numeros.json`, `conclusoes.md`), `graficos/` e `painel.html` (a partir de `painel_modelo.html`). Para rodar de novo sem reler os arquivos, use `python -I analise.py --reusar-banco`.

O Ministério da Saúde atualiza os arquivos de tempos em tempos; baixar de novo e rodar o script muda os números da temporada atual.

## Ferramentas

- **SQL (SQLite):** CTEs, funções de janela (`ROW_NUMBER`, `SUM() OVER`, `FIRST_VALUE`), `LEFT JOIN` com um calendário de semanas para não perder semana sem caso.
- **Python:** pandas (leitura em pedaços e conferência), numpy (regressão e validação "deixa uma de fora"), matplotlib (gráficos estáticos).
- **Painel:** HTML, CSS e JavaScript sem biblioteca, com os dados embutidos em JSON, calendário interativo, filtros, tabelas ordenáveis e versão sem JavaScript com as imagens.

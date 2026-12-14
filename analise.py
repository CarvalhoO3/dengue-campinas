"""
Dengue em Campinas: quando os casos sobem e quanto antes dá para ver o surto chegando.

O que faz:
1. Lê os arquivos anuais do SINAN (dengue, um zip com CSV por ano) da pasta dados/
   em pedaços, confere cada um e guarda num banco SQLite (dados/dengue.sqlite,
   recriado a cada execução) só as notificações de quem mora no estado de SP,
   com as poucas colunas usadas e sem nenhum dado pessoal.
2. Monta o calendário de semanas epidemiológicas e as temporadas (agosto a julho).
3. Roda as consultas da pasta sql/ e salva cada resultado em resultados/.
4. Gera os gráficos em graficos/.
5. Escreve resultados/numeros.json, resultados/conclusoes.md e painel.html.

Como rodar:  python -I analise.py
"""
import datetime as dt
import html
import json
import math
import sqlite3
import sys
import zipfile
from pathlib import Path
from string import Template

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")

PASTA = Path(__file__).resolve().parent
DADOS = PASTA / "dados"
SQL = PASTA / "sql"
GRAFICOS = PASTA / "graficos"
RESULTADOS = PASTA / "resultados"
BANCO = DADOS / "dengue.sqlite"

# um arquivo por ano de início dos sintomas; 2013 entra só para completar a
# temporada 2014, que começa em agosto de 2013
ANOS = list(range(2013, 2027))
PRIMEIRA_TEMPORADA = 2014
ULTIMA_TEMPORADA_COMPLETA = 2026

# colunas do arquivo -> colunas do banco (dicionário de dados do SINAN dengue)
COLUNAS = {
    "SG_UF": "uf_residencia",
    "ID_MN_RESI": "municipio",      # código IBGE de 6 dígitos do município de residência
    "SEM_PRI": "se",                # semana epidemiológica dos primeiros sintomas (AAAASS)
    "CLASSI_FIN": "classificacao",  # 5 = descartado
    "HOSPITALIZ": "hospitalizado",  # 1 = sim
    "EVOLUCAO": "evolucao",         # 2 = óbito pelo agravo
}

# Região Metropolitana de Campinas, conforme a API de localidades do IBGE
# (servicodados.ibge.gov.br/api/v1/localidades/regioes-metropolitanas, RM 05101)
RMC = {
    "350160": "Americana", "350380": "Artur Nogueira", "350950": "Campinas",
    "351280": "Cosmópolis", "351515": "Engenheiro Coelho", "351905": "Holambra",
    "351907": "Hortolândia", "352050": "Indaiatuba", "352340": "Itatiba",
    "352470": "Jaguariúna", "353180": "Monte Mor", "353205": "Morungaba",
    "353340": "Nova Odessa", "353650": "Paulínia", "353710": "Pedreira",
    "354580": "Santa Bárbara d'Oeste", "354800": "Santo Antônio de Posse",
    "355240": "Sumaré", "355620": "Valinhos", "355670": "Vinhedo",
}
CAMPINAS = "350950"

# identidade deste projeto: papel quente, tinta verde-escura, terracota para epidemia
# e verde-água para a temporada em andamento
TERRACOTA = "#B4432B"
CINZA = "#A3A69B"
TEXTO = "#1E2A26"
VERDE_AGUA = "#2F8F83"
MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()
MESES_LONGOS = ("janeiro fevereiro março abril maio junho julho agosto setembro outubro "
                "novembro dezembro").split()

plt.rcParams.update({
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#B9B3A6",
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.titlepad": 12,
    "text.color": TEXTO,
    "axes.labelcolor": "#444444",
    "xtick.color": "#444444",
    "ytick.color": "#444444",
})


# ---------- formatação no padrão brasileiro ----------

def br(valor, casas=1):
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def inteiro(valor):
    return br(int(valor), 0)


def milhares(valor):
    if valor >= 1e3:
        return br(valor / 1e3, 1).replace(",0", "") + " mil"
    return inteiro(valor)


# ---------- 1. calendário epidemiológico ----------

def inicio_semana_1(ano):
    """A semana epidemiológica 1 é a de domingo a sábado que tem pelo menos
    4 dias em janeiro, ou seja, a que contém o dia 4 de janeiro."""
    dia4 = dt.date(ano, 1, 4)
    return dia4 - dt.timedelta(days=(dia4.weekday() + 1) % 7)


def calendario():
    linhas = []
    for ano in ANOS:
        inicio, fim = inicio_semana_1(ano), inicio_semana_1(ano + 1)
        for n in range((fim - inicio).days // 7):
            semana = n + 1
            comeco = inicio + dt.timedelta(weeks=n)
            linhas.append({
                "se": ano * 100 + semana, "ano": ano, "semana": semana,
                "inicio": comeco.isoformat(), "mes": (comeco + dt.timedelta(days=3)).month,
                # temporada = da semana 31 (fim de julho, começo de agosto) até a semana 30
                # do ano seguinte; leva o nome do ano em que termina
                "temporada": ano + 1 if semana >= 31 else ano,
            })
    df = pd.DataFrame(linhas)
    df["semana_temporada"] = df.groupby("temporada").cumcount() + 1
    return df


# ---------- 2. dados ----------

def carregar_banco():
    BANCO.unlink(missing_ok=True)
    con = sqlite3.connect(BANCO)
    semanas = calendario()
    semanas.to_sql("semanas", con, index=False)
    validas = set(semanas["se"])
    pd.DataFrame([{"municipio": c, "nome": n} for c, n in RMC.items()]).to_sql(
        "municipios_rmc", con, index=False)

    print("Conferência dos dados (um arquivo por ano)")
    for ano in ANOS:
        arquivo = DADOS / f"DENGBR{ano % 100:02d}.csv.zip"
        if not arquivo.exists():
            raise SystemExit(f"Não achei {arquivo.name} em dados/. Veja a parte 'Como rodar' do README.")
        linhas = linhas_sp = se_invalida = sem_municipio = descartados = 0
        with zipfile.ZipFile(arquivo) as z, z.open(z.namelist()[0]) as f:
            for df in pd.read_csv(f, usecols=list(COLUNAS), dtype=str, encoding="latin-1",
                                  chunksize=500_000):
                linhas += len(df)
                df = df.rename(columns=COLUNAS)
                df = df[df["uf_residencia"] == "35"].drop(columns="uf_residencia")
                linhas_sp += len(df)
                df["se"] = pd.to_numeric(df["se"], errors="coerce").astype("Int64")
                ruim = ~df["se"].isin(validas)
                se_invalida += int(ruim.sum())
                df = df[~ruim]
                vazio = df["municipio"].isna()
                sem_municipio += int(vazio.sum())
                df = df[~vazio]
                for col in ("classificacao", "hospitalizado", "evolucao"):
                    df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")
                descartados += int((df["classificacao"] == 5).sum())
                df["arquivo"] = ano
                df.to_sql("notificacoes", con, index=False, if_exists="append")
        print(f"  {ano}: {inteiro(linhas)} notificações no Brasil, {inteiro(linhas_sp)} de moradores de SP; "
              f"{se_invalida} com semana de sintomas fora de 2013-2026 (descartadas), "
              f"{sem_municipio} sem município (descartadas), {inteiro(descartados)} casos descartados "
              f"pela vigilância (ficam no banco, fora das contas)")
    con.execute("CREATE INDEX idx_mun_se ON notificacoes (municipio, se)")
    con.commit()
    return con


def rodar_consultas(con):
    RESULTADOS.mkdir(exist_ok=True)
    resultados = {}
    for arquivo in sorted(SQL.glob("*.sql")):
        df = pd.read_sql_query(arquivo.read_text(encoding="utf-8"), con)
        df.to_csv(RESULTADOS / f"{arquivo.stem}.csv", index=False, encoding="utf-8-sig")
        resultados[arquivo.stem] = df
        print(f"\n{arquivo.name} ({len(df)} linhas)\n{df.head(30).to_string(index=False)}")
    return resultados


# ---------- 3. estatística: dá para prever o tamanho da temporada cedo? ----------

def rotulo_temporada(t):
    """Temporada 2024 = ago/2023 a jul/2024 -> '2023/24'."""
    return f"{t - 1}/{str(t)[2:]}"


def data_semana(semana):
    """Data aproximada em que a semana epidemiológica começa (calendário de 2026, só para leitura)."""
    inicio = inicio_semana_1(2026) + dt.timedelta(weeks=semana - 1)
    return f"{inicio.day} de {MESES_LONGOS[inicio.month - 1]}"


EPIDEMIA = 20000       # casos na temporada para chamar de epidemia (mesmo corte do sql/01)
SORTEIOS_BOOTSTRAP = 10000
SEMENTE = 2026


def intervalo_exato(acertos, n, nivel=0.95):
    """Intervalo de Clopper-Pearson para uma proporção, por bisseção na binomial
    (sem scipy): o menor e o maior p que ainda tornam 'acertos' plausível."""
    alfa = (1 - nivel) / 2

    def cauda_acima(p):   # P(X >= acertos)
        return sum(math.comb(n, i) * p**i * (1 - p)**(n - i) for i in range(acertos, n + 1))

    def cauda_abaixo(p):  # P(X <= acertos)
        return sum(math.comb(n, i) * p**i * (1 - p)**(n - i) for i in range(0, acertos + 1))

    def bissecao(f, alvo, crescente):
        lo, hi = 0.0, 1.0
        for _ in range(60):
            meio = (lo + hi) / 2
            if (f(meio) < alvo) == crescente:
                lo = meio
            else:
                hi = meio
        return (lo + hi) / 2

    inferior = 0.0 if acertos == 0 else bissecao(cauda_acima, alfa, True)
    superior = 1.0 if acertos == n else bissecao(cauda_abaixo, alfa, False)
    return inferior, superior


def teste_pareado(erro_log_modelo, erro_log_base):
    """Teste exato de permutação pareado (troca de sinais): em cada temporada, a
    diferença entre o erro (em log) de chutar a média e o erro do modelo. Se o
    modelo não fosse melhor, o sinal de cada diferença seria cara ou coroa; com 13
    temporadas dá para listar as 2^13 = 8.192 combinações. Devolve o p unilateral
    (modelo melhor) e o bilateral."""
    d = np.asarray(erro_log_base) - np.asarray(erro_log_modelo)
    n = len(d)
    sinais = ((np.arange(2**n)[:, None] >> np.arange(n)) & 1) * 2 - 1
    medias = (sinais * np.abs(d)).mean(axis=1)
    obs = d.mean()
    unilateral = float((medias >= obs - 1e-12).mean())
    bilateral = float((np.abs(medias) >= abs(obs) - 1e-12).mean())
    return unilateral, bilateral


def testar_previsao(acumulado, semanal, temporadas):
    """Para cada corte (só agosto a dezembro, ou janeiro até a semana k), ajusta uma
    regressão linear entre log(casos até o corte) e log(casos da temporada inteira)
    e mede o erro deixando uma temporada de fora de cada vez (validação cruzada
    'deixa um de fora'): o modelo nunca vê a temporada que está prevendo.
    O erro é o fator entre previsto e real (2 = metade ou o dobro).
    Os casos até o corte vêm do sql/07_acumulado_por_corte.sql; a soma refeita em
    pandas a partir da série semanal só confere a consulta."""
    completas = semanal[semanal["temporada"].between(PRIMEIRA_TEMPORADA, ULTIMA_TEMPORADA_COMPLETA)]
    total = temporadas.set_index("temporada")["casos"].astype(float)
    y = np.log(total)
    pico_tipico = float(temporadas["semana_pico"].median())
    epidemia_real = total.values >= EPIDEMIA
    rng = np.random.default_rng(SEMENTE)
    cortes = [("ago a dez", 0)] + [(f"jan até a semana {k}", k) for k in (2, 4, 6, 8, 10, 12)]
    linhas, ajustes, por_temporada = [], {}, {}
    for nome, k in cortes:
        sql_k = acumulado[acumulado["semana_corte"] == k].set_index("temporada")
        if k == 0:
            parte = completas[completas["ano"] < completas["temporada"]]
        else:
            parte = completas[(completas["ano"] == completas["temporada"]) & (completas["semana"] <= k)]
        conferencia = parte.groupby("temporada")["campinas"].sum().reindex(total.index)
        assert (conferencia.values == sql_k["casos_ate_o_corte"].reindex(total.index).values).all(), \
            f"sql/07 não bate com a série semanal no corte {k}"
        assert (sql_k["casos_temporada"].reindex(total.index).values == total.values).all()
        x = np.log(sql_k["casos_ate_o_corte"].reindex(total.index).astype(float) + 1)
        previsto, base = [], []
        for t in total.index:
            fora = x.index != t
            a, b = np.polyfit(x[fora], y[fora], 1)
            previsto.append(a * x[t] + b)
            base.append(y[fora].mean())  # sem dado nenhum: a média das outras
        previsto, base = np.array(previsto), np.array(base)
        erro_log, base_log = np.abs(previsto - y.values), np.abs(base - y.values)
        erros, base_fator = np.exp(erro_log), np.exp(base_log)
        # intervalo de 95% do erro mediano: bootstrap das 13 temporadas (semente fixa)
        sorteios = rng.choice(erros, size=(SORTEIOS_BOOTSTRAP, len(erros)), replace=True)
        ic_inf, ic_sup = np.percentile(np.median(sorteios, axis=1), [2.5, 97.5])
        p_uni, p_bi = teste_pareado(erro_log, base_log)
        epidemia_prevista = np.exp(previsto) >= EPIDEMIA
        acertos = int((epidemia_prevista == epidemia_real).sum())
        a, b = np.polyfit(x, y, 1)
        ajustes[k] = {"x": x, "a": a, "b": b}
        por_temporada[k] = pd.DataFrame({
            "temporada": total.index, "casos_ate_o_corte": sql_k["casos_ate_o_corte"].reindex(total.index).values,
            "casos_temporada": total.values.astype(int), "previsto": np.round(np.exp(previsto)).astype(int),
            "erro_fator": np.round(erros, 2), "previsto_sem_dado": np.round(np.exp(base)).astype(int),
            "erro_fator_sem_dado": np.round(base_fator, 2),
            "epidemia_real": epidemia_real, "epidemia_prevista": epidemia_prevista})
        linhas.append({
            "corte": nome, "semana_corte": k,
            "semanas_antes_do_pico": None if k == 0 else round(pico_tipico - k),
            "correlacao_log": round(float(np.corrcoef(x, y)[0, 1]), 2),
            "erro_mediano_fator": round(float(np.median(erros)), 2),
            "erro_ic95_inferior": round(float(ic_inf), 2),
            "erro_ic95_superior": round(float(ic_sup), 2),
            "pct_dentro_de_2x": round(100 * float((erros <= 2).mean()), 1),
            "erro_mediano_sem_dado": round(float(np.median(base_fator)), 2),
            "temporadas_melhor_que_media": int((erro_log < base_log).sum()),
            "p_vs_media_unilateral": round(p_uni, 3),
            "p_vs_media_bilateral": round(p_bi, 3),
            "acerto_epidemia": acertos,
        })
    return pd.DataFrame(linhas), ajustes, pico_tipico, por_temporada


# ---------- 4. gráficos ----------

def salvar(fig, nome):
    fig.savefig(GRAFICOS / nome, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def eixo_limpo(ax):
    ax.grid(axis="y", color="#ECE6DA")
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def marcas_de_mes(df):
    """Posição (semana da temporada) em que cada mês começa, pelo meio da semana.
    Julho, que só aparece na primeira semana, fica sem rótulo."""
    meio = pd.to_datetime(df["inicio"]) + pd.Timedelta(days=3)
    primeira = df.assign(mes=meio.dt.month).groupby("mes")["semana_temporada"].min().sort_values()
    primeira = primeira[primeira.index != 7]
    return list(primeira.values), [MESES[m - 1] for m in primeira.index]


def grafico_calendario(semanal):
    """Mapa de calor: cada linha uma temporada, cada coluna uma semana (de agosto a julho)."""
    from matplotlib.colors import LinearSegmentedColormap, LogNorm
    tabela = semanal.pivot_table(index="temporada", columns="semana_temporada", values="campinas")
    tabela = tabela.reindex(columns=range(1, 53))  # a semana 53 (rara) fica de fora do desenho
    mapa = LinearSegmentedColormap.from_list("febre", ["#F1EADC", "#EEAA78", TERRACOTA, "#4A140E"])
    mapa.set_bad("#F7F4EE")
    fig, ax = plt.subplots(figsize=(11, 5.6))
    img = ax.imshow(tabela.clip(lower=1), aspect="auto", cmap=mapa, norm=LogNorm(vmin=1, vmax=tabela.max().max()),
                    interpolation="nearest")
    ax.set_yticks(range(len(tabela)))
    ax.set_yticklabels([rotulo_temporada(t) + (" (até agora)" if t > ULTIMA_TEMPORADA_COMPLETA else "")
                        for t in tabela.index], fontsize=9.5)
    # marcas de mês: a semana da temporada em que cada mês começa (temporada 2026 como régua)
    posicoes, nomes = marcas_de_mes(semanal[semanal["temporada"] == ULTIMA_TEMPORADA_COMPLETA])
    ax.set_xticks([v - 1 for v in posicoes])
    ax.set_xticklabels(nomes)
    for lado in ("left", "bottom"):
        ax.spines[lado].set_visible(False)
    ax.tick_params(length=0)
    barra = fig.colorbar(img, ax=ax, fraction=0.025, pad=0.01)
    barra.set_label("casos prováveis na semana (escala log)")
    barra.outline.set_visible(False)
    ax.set_title("Casos de dengue por semana em Campinas: a cor escura se repete de março a maio\n"
                 "cada linha é uma temporada, de agosto a julho")
    salvar(fig, "calendario_dengue.png")


def grafico_temporadas(temporadas):
    fig, ax = plt.subplots(figsize=(10, 4.4))
    x = range(len(temporadas))
    cores = [TERRACOTA if t == "epidemia" else CINZA for t in temporadas["tipo"]]
    ax.bar(x, temporadas["casos"], color=cores, width=0.68)
    for i, (c, s) in enumerate(zip(temporadas["casos"], temporadas["semana_pico"])):
        ax.text(i, c + temporadas["casos"].max() * 0.015, milhares(c), ha="center", fontsize=9)
    ax.set_xticks(list(x))
    ax.set_xticklabels([rotulo_temporada(t) for t in temporadas["temporada"]], fontsize=9)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: milhares(v)))
    eixo_limpo(ax)
    ax.set_title("Casos prováveis por temporada em Campinas\n"
                 "terracota: temporadas de epidemia (20 mil casos ou mais)")
    salvar(fig, "temporadas.png")


def grafico_antecedencia(previsao):
    df = previsao
    fig, ax = plt.subplots(figsize=(10, 4.4))
    x = range(len(df))
    cores = [CINZA if k == 0 else TERRACOTA for k in df["semana_corte"]]
    ax.bar(x, df["erro_mediano_fator"], color=cores, width=0.62)
    ax.vlines(list(x), df["erro_ic95_inferior"], df["erro_ic95_superior"], color=TEXTO, linewidth=1.2)
    for i, (erro, topo) in enumerate(zip(df["erro_mediano_fator"], df["erro_ic95_superior"])):
        ax.text(i, topo + 0.15, f"{br(erro, 2)}x", ha="center", va="bottom", fontsize=10, fontweight="bold")
    base = df["erro_mediano_sem_dado"].iloc[0]
    ax.axhline(base, color=TEXTO, linewidth=1, linestyle=(0, (3, 3)), zorder=0)
    ax.text(len(df) - 0.6, base + 0.15, f"chutar a média das outras temporadas: {br(base, 2)}x",
            ha="right", fontsize=9, bbox=dict(facecolor="white", edgecolor="none", pad=1))
    rotulos = ["ago a dez\n(ano anterior)"] + [
        f"jan até sem. {int(k)}\n{int(a)} sem. antes\ndo pico" for k, a in
        zip(df["semana_corte"][1:], df["semanas_antes_do_pico"][1:])]
    ax.set_xticks(list(x))
    ax.set_xticklabels(rotulos, fontsize=9)
    ax.set_ylim(0, max(df["erro_ic95_superior"].max(), df["erro_mediano_sem_dado"].max()) * 1.12)
    ax.set_ylabel("erro típico da previsão (vezes)")
    eixo_limpo(ax)
    ax.set_title("Quanto mais perto de março, melhor a previsão do tamanho da temporada\n"
                 "erro mediano em temporadas que o modelo não viu (quanto menor, melhor)\n"
                 "o traço vertical é o intervalo de 95% por bootstrap")
    salvar(fig, "antecedencia.png")


def grafico_sinal(temporadas, ajustes):
    fig, eixos = plt.subplots(1, 2, figsize=(11, 4.8), sharey=True)
    for ax, k, titulo in ((eixos[0], 0, "Casos de agosto a dezembro"),
                          (eixos[1], 8, "Casos de janeiro até a semana 8 (fim de fevereiro)")):
        aj = ajustes[k]
        x = np.exp(aj["x"]) - 1
        y = temporadas.set_index("temporada")["casos"]
        cores = [TERRACOTA if t == "epidemia" else CINZA for t in temporadas["tipo"]]
        ax.scatter(x + 1, y, s=46, color=cores, edgecolor="white", linewidth=1.5, zorder=3)
        for t in y.index:
            desvio = (5, -11) if t in (2016, 2020) else (5, 3)
            ax.annotate(rotulo_temporada(t), (x[t] + 1, y[t]), xytext=desvio, textcoords="offset points", fontsize=8)
        linha_x = np.linspace(aj["x"].min(), aj["x"].max(), 50)
        ax.plot(np.exp(linha_x), np.exp(aj["a"] * linha_x + aj["b"]), color=TEXTO, linewidth=1, linestyle=(0, (3, 3)))
        ax.set_xscale("log")
        ax.set_yscale("log")
        r = np.corrcoef(aj["x"], np.log(y))[0, 1]
        ax.set_title(f"{titulo}\ncorrelação (em log) {br(r, 2)}", fontsize=11)
        ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: milhares(v)))
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: milhares(v)))
        ax.grid(color="#ECE6DA")
        ax.set_axisbelow(True)
    eixos[0].set_ylabel("casos da temporada inteira")
    fig.suptitle("O começo do ano diz mais sobre o tamanho da temporada que o fim do ano anterior",
                 x=0.01, ha="left", fontsize=13, fontweight="bold")
    fig.tight_layout()
    salvar(fig, "sinal_precoce.png")


def grafico_atual(atual):
    fig, ax = plt.subplots(figsize=(11.5, 4))
    x = range(len(atual))
    cores = [VERDE_AGUA if t > ULTIMA_TEMPORADA_COMPLETA else CINZA for t in atual["temporada"]]
    ax.bar(x, atual["casos_ate_o_corte"], color=cores, width=0.68,
           edgecolor=[TEXTO if t > ULTIMA_TEMPORADA_COMPLETA else "none" for t in atual["temporada"]])
    for i, c in enumerate(atual["casos_ate_o_corte"]):
        ax.text(i, c + atual["casos_ate_o_corte"].max() * 0.015, inteiro(c), ha="center", fontsize=9)
    ax.set_xticks(list(x))
    ax.set_xticklabels([rotulo_temporada(t) for t in atual["temporada"]], fontsize=8.5)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: inteiro(v)))
    eixo_limpo(ax)
    semana = int(atual["ate_a_semana"].iloc[0])
    ax.set_title(f"Casos prováveis de agosto até a semana {semana}, temporada por temporada\n"
                 "verde: temporada atual (dado preliminar)")
    salvar(fig, "temporada_atual.png")


def grafico_regiao(semanal, temporada):
    df = semanal[semanal["temporada"] == temporada]
    fig, ax = plt.subplots(figsize=(10, 4))
    for coluna, cor, nome, largura in (("estado_sem_rmc", CINZA, "resto do estado de SP", 1.6),
                                      ("rmc_sem_campinas", TEXTO, "outros 19 municípios da RMC", 1.6),
                                      ("campinas", TERRACOTA, "Campinas", 2.4)):
        serie = 100 * df[coluna] / df[coluna].max()
        ax.plot(df["semana_temporada"], serie, color=cor, linewidth=largura, label=nome)
    posicoes, nomes = marcas_de_mes(df)
    ax.set_xticks(posicoes)
    ax.set_xticklabels(nomes)
    ax.set_ylabel("% do pico de cada área")
    ax.legend(frameon=False, loc="upper left")
    eixo_limpo(ax)
    ax.set_title(f"Temporada {rotulo_temporada(temporada)}: a região sobe junto com Campinas\n"
                 "cada curva dividida pelo próprio pico, para caber na mesma escala")
    salvar(fig, "regiao.png")


# ---------- 5. números e conclusões ----------

def calcular_numeros(r, previsao, pico_tipico, fev):
    g = r["00_visao_geral"].iloc[0]
    temp = r["01_temporadas"]
    picos = r["04_picos_regiao"]
    atual = r["06_temporada_atual"]
    epid = temp[temp["tipo"] == "epidemia"]
    menores = temp[temp["tipo"] != "epidemia"]
    maior = temp.loc[temp["casos"].idxmax()]
    k8 = previsao[previsao["semana_corte"] == 8].iloc[0]
    agodez = previsao[previsao["semana_corte"] == 0].iloc[0]
    epid_picos = picos[picos["temporada"].isin(epid["temporada"])]
    agora = atual[atual["temporada"] > ULTIMA_TEMPORADA_COMPLETA].iloc[0]
    antes = atual[atual["temporada"] <= ULTIMA_TEMPORADA_COMPLETA]
    antes_2024 = antes[antes["temporada"] < 2024]
    t19 = antes[antes["temporada"] == 2019].iloc[0]
    t26 = antes[antes["temporada"] == 2026].iloc[0]
    semana_atual = int(agora["ate_a_semana"])
    acerto_ic = intervalo_exato(int(k8["acerto_epidemia"]), len(fev))

    t = {
        "periodo": f"{rotulo_temporada(PRIMEIRA_TEMPORADA)} a {rotulo_temporada(ULTIMA_TEMPORADA_COMPLETA)}",
        "casos": inteiro(g["casos_provaveis"]),
        "casos_curto": milhares(g["casos_provaveis"]),
        "temporadas": inteiro(g["temporadas"]),
        "obitos": inteiro(g["obitos_por_dengue"]),
        "n_epidemias": inteiro(len(epid)),
        "epidemias": ", ".join(rotulo_temporada(x) for x in epid["temporada"]),
        "pct_casos_epidemias": br(100 * epid["casos"].sum() / temp["casos"].sum()),
        "maior_temporada": rotulo_temporada(maior["temporada"]),
        "maior_casos": inteiro(maior["casos"]),
        "maior_pico_semana": inteiro(maior["casos_semana_pico"]),
        "maior_menor": inteiro(menores["casos"].max()),
        "pico_tipico": inteiro(pico_tipico),
        "pico_tipico_data": data_semana(int(pico_tipico)),
        "pico_epid_min": inteiro(epid["semana_pico"].min()),
        "pico_epid_max": inteiro(epid["semana_pico"].max()),
        "pico_epid_min_data": data_semana(int(epid["semana_pico"].min())),
        "pico_epid_max_data": data_semana(int(epid["semana_pico"].max())),
        "pct_mar_mai_epid_min": br(epid["pct_se9_22"].min()),
        "pct_mar_mai_epid_max": br(epid["pct_se9_22"].max()),
        "r_agodez": br(agodez["correlacao_log"], 2),
        "erro_agodez": br(agodez["erro_mediano_fator"], 2),
        "r_se8": br(k8["correlacao_log"], 2),
        "erro_se8": br(k8["erro_mediano_fator"], 2),
        "erro_se8_ic_inf": br(k8["erro_ic95_inferior"], 2),
        "sorteios": inteiro(SORTEIOS_BOOTSTRAP),
        "permutacoes": inteiro(2 ** len(fev)),
        "limiar_epidemia": inteiro(EPIDEMIA),
        "erro_se8_ic_sup": br(k8["erro_ic95_superior"], 2),
        "p_se8_uni": br(k8["p_vs_media_unilateral"], 3),
        "p_se8_bi": br(k8["p_vs_media_bilateral"], 3),
        "melhor_que_media_se8": inteiro(k8["temporadas_melhor_que_media"]),
        "p_agodez_uni": br(agodez["p_vs_media_unilateral"], 2),
        "acerto_epid_se8": inteiro(k8["acerto_epidemia"]),
        "acerto_epid_ic_inf": br(100 * acerto_ic[0], 0),
        "acerto_epid_ic_sup": br(100 * acerto_ic[1], 0),
        "epid_detectadas_se8": inteiro((fev["epidemia_real"] & fev["epidemia_prevista"]).sum()),
        "falsos_alarmes_se8": inteiro((~fev["epidemia_real"] & fev["epidemia_prevista"]).sum()),
        # régua de comparação: a regra que nunca aponta epidemia acerta todas as temporadas menores
        "acerto_nunca_epidemia": inteiro((~fev["epidemia_real"]).sum()),
        "epid_perdidas": " e ".join(rotulo_temporada(x) for x in
                                    fev.loc[fev["epidemia_real"] & ~fev["epidemia_prevista"], "temporada"]),
        "erro_se10": br(previsao.loc[previsao["semana_corte"] == 10, "erro_mediano_fator"].iloc[0], 2),
        "erro_se12": br(previsao.loc[previsao["semana_corte"] == 12, "erro_mediano_fator"].iloc[0], 2),
        "pct_2x_se8": br(k8["pct_dentro_de_2x"], 0),
        "erro_sem_dado": br(k8["erro_mediano_sem_dado"], 2),
        "semanas_antes_se8": inteiro(k8["semanas_antes_do_pico"]),
        "data_se8": data_semana(9),  # fim da semana 8 = começo da 9
        "rmc_antes_min": inteiro(-epid_picos["rmc_menos_campinas"].max()),
        "rmc_antes_max": inteiro(-epid_picos["rmc_menos_campinas"].min()),
        "rmc_depois": inteiro((picos["rmc_menos_campinas"] > 0).sum()),
        "semana_atual": inteiro(semana_atual),
        "casos_atual": inteiro(agora["casos_ate_o_corte"]),
        "max_antes_2024": inteiro(antes_2024["casos_ate_o_corte"].max()),
        "casos_2019_corte": inteiro(t19["casos_ate_o_corte"]),
        "casos_2026_corte": inteiro(t26["casos_ate_o_corte"]),
        "total_2019": inteiro(temp.loc[temp["temporada"] == 2019, "casos"].iloc[0]),
        "total_2026": inteiro(temp.loc[temp["temporada"] == 2026, "casos"].iloc[0]),
        "temporada_atual": rotulo_temporada(int(agora["temporada"])),
    }

    conclusoes = [
        f"Volume: Campinas teve {t['casos']} casos prováveis de dengue em {t['temporadas']} temporadas "
        f"(de agosto a julho, {t['periodo']}). As {t['n_epidemias']} temporadas de epidemia, com 20 mil casos "
        f"ou mais ({t['epidemias']}), somam {t['pct_casos_epidemias']}% de todos eles. A maior foi "
        f"{t['maior_temporada']}, com {t['maior_casos']} casos e {t['maior_pico_semana']} numa só semana. "
        f"Nenhuma outra temporada passou de {t['maior_menor']}.",
        f"Quando sobe: nas {t['n_epidemias']} epidemias, o pico caiu entre as semanas epidemiológicas "
        f"{t['pico_epid_min']} e {t['pico_epid_max']} (por volta de {t['pico_epid_min_data']} a "
        f"{t['pico_epid_max_data']}), e de {t['pct_mar_mai_epid_min']}% a {t['pct_mar_mai_epid_max']}% dos "
        f"casos da temporada ficaram entre as semanas 9 e 22 (março a maio). Somando todas as temporadas, a "
        f"semana do pico mediana é a {t['pico_tipico']}, perto de {t['pico_tipico_data']}.",
        f"Quanto antes dá para ver: os casos de agosto a dezembro quase não dizem o tamanho da temporada "
        f"(correlação {t['r_agodez']} em escala log): prever por eles erra tipicamente {t['erro_agodez']} vezes, mais "
        f"do que chutar a média das outras temporadas ({t['erro_sem_dado']} vezes). Com os casos de "
        f"janeiro até a semana 8 (fim de fevereiro), uma regressão simples erra tipicamente {t['erro_se8']} vezes "
        f"para mais ou para menos e acerta dentro do dobro em {t['pct_2x_se8']}% das temporadas, testando cada "
        f"temporada com um modelo que não a viu. O intervalo de 95% desse erro, por bootstrap das temporadas, vai "
        f"de {t['erro_se8_ic_inf']} a {t['erro_se8_ic_sup']} vezes. O modelo errou menos que a média em "
        f"{t['melhor_que_media_se8']} das {t['temporadas']} temporadas (teste exato de permutação pareado: "
        f"p = {t['p_se8_uni']} unilateral, {t['p_se8_bi']} bilateral). Separando epidemia (20 mil casos ou mais) "
        f"de temporada menor, reconheceu {t['epid_detectadas_se8']} das {t['n_epidemias']} epidemias e deixou passar "
        f"{t['epid_perdidas']}. No total acertou {t['acerto_epid_se8']} de {t['temporadas']} temporadas (intervalo "
        f"exato de 95%: {t['acerto_epid_ic_inf']}% a {t['acerto_epid_ic_sup']}%), contra "
        f"{t['acerto_nunca_epidemia']} de {t['temporadas']} da regra que nunca aponta epidemia; "
        f"{'nenhuma temporada menor foi apontada como epidemia' if t['falsos_alarmes_se8'] == '0' else t['falsos_alarmes_se8'] + ' temporadas menores foram apontadas como epidemia'}. São só {t['temporadas']} temporadas, então é uma régua aproximada. Isso dá cerca "
        f"de {t['semanas_antes_se8']} semanas de antecedência em relação ao pico típico.",
        f"Vizinhos: nas epidemias, os outros 19 municípios da Região Metropolitana, somados, fizeram o pico "
        f"de {t['rmc_antes_min']} a {t['rmc_antes_max']} semanas antes de Campinas. Em {t['rmc_depois']} das "
        f"{t['temporadas']} temporadas a região fez o pico depois. Olhar os vizinhos ajuda a confirmar a "
        f"subida, mas dá pouca vantagem de tempo.",
        f"Temporada atual ({t['temporada_atual']}, dado preliminar): até a semana {t['semana_atual']} de 2026 "
        f"foram {t['casos_atual']} casos prováveis, mais do que qualquer temporada antes de 2023/24 no mesmo ponto "
        f"(no máximo {t['max_antes_2024']}). Esse número sozinho não prevê epidemia: em 2018/19 eram "
        f"{t['casos_2019_corte']} nesse ponto e a temporada fechou com {t['total_2019']}; em 2025/26 eram "
        f"{t['casos_2026_corte']} e ela fechou com {t['total_2026']}.",
        f"Recomendação: usar fevereiro como mês de decisão. Ação contra criadouros e comunicação em janeiro e "
        f"fevereiro, quando ainda dá tempo de mudar a curva; no fim de fevereiro, rodar a conta com os casos das "
        f"semanas 1 a 8 e, se ela apontar epidemia, preparar atendimento e equipes para o pico de "
        f"abril. Para quem contrata em Campinas, o mesmo calendário serve: hospitais, clínicas e planos de saúde "
        f"podem reforçar plantão e estoque de soro e testes para abril; indústria, logística e energia podem "
        f"planejar cobertura de faltas e turnos para o fim de março ao começo de maio, decidindo em fevereiro.",
    ]
    return t, conclusoes


def destaques(t):
    """Os 3 números principais, já formatados, com texto que se entende sozinho."""
    return [
        {"numero": f"{t['semanas_antes_se8']} semanas",
         "texto": f"de antecedência: o fim de fevereiro dá uma estimativa do tamanho da temporada, que "
                  f"reconheceu {t['epid_detectadas_se8']} das {t['n_epidemias']} epidemias"},
        {"numero": f"{t['pct_casos_epidemias']}%",
         "texto": f"dos casos de dengue de Campinas vieram de {t['n_epidemias']} das {t['temporadas']} temporadas"},
        {"numero": f"{t['erro_se8']} vezes",
         "texto": f"é o erro típico da previsão de fevereiro (IC 95%: {t['erro_se8_ic_inf']} a "
                  f"{t['erro_se8_ic_sup']}); sem os casos, {t['erro_sem_dado']} vezes"},
    ]


def sem_nan(v):
    return None if pd.isna(v) else v


def gerar_painel(t, r, previsao, ajustes, pico_tipico):
    semanal = r["02_semanal"]
    temp = r["01_temporadas"].copy()
    temp["ano"] = temp["temporada"]
    temp["rotulo"] = temp["temporada"].map(rotulo_temporada)
    atual = r["06_temporada_atual"].copy()
    atual["rotulo"] = atual["temporada"].map(rotulo_temporada)
    mun = r["05_municipios_rmc"].astype(object).where(r["05_municipios_rmc"].notna(), None)
    dados = {
        "temporadas": temp.drop(columns="temporada").to_dict("records"),
        # uma lista por temporada: [semana, início da semana, Campinas, resto da região]
        "semanas": [
            {"temporada": int(tp), "rotulo": rotulo_temporada(int(tp)),
             "semanas": [[int(w.semana), w.inicio, int(w.campinas), int(w.rmc_sem_campinas)]
                         for w in g.sort_values("semana_temporada").itertuples()]}
            for tp, g in semanal.groupby("temporada")
        ],
        "perfil": r["03_perfil_sazonal"].to_dict("records"),
        "datas": {s: data_semana(s) for s in range(1, 54)},
        "pico_tipico": int(pico_tipico),
        "previsao": [{k: sem_nan(v) for k, v in linha.items()} for linha in previsao.to_dict("records")],
        "ajustes": {str(k): {"a": float(a["a"]), "b": float(a["b"]),
                             "casos": {str(tp): int(round(np.exp(v) - 1)) for tp, v in a["x"].items()}}
                    for k, a in ajustes.items()},
        "picos": r["04_picos_regiao"].to_dict("records"),
        "municipios": [{k: (int(v) if isinstance(v, float) else v) for k, v in m.items()}
                       for m in mun.to_dict("records")],
        "atual": atual.to_dict("records"),
        "semana_atual": int(atual["ate_a_semana"].iloc[0]),
        "temporada_atual": t["temporada_atual"],
        "temporada_padrao": 2025,
    }
    valores = {chave: html.escape(str(valor)) for chave, valor in t.items()}
    # tabela das temporadas já preenchida no HTML, para funcionar sem JavaScript
    valores["linhas_temporadas"] = "".join(
        f"<tr><td class=\"nome\">{rotulo_temporada(x.temporada)}{' (epidemia)' if x.tipo == 'epidemia' else ''}</td>"
        f"<td class=\"num\">{inteiro(x.casos)}</td><td class=\"num\">{inteiro(x.casos_semana_pico)}</td>"
        f"<td class=\"num\">{x.semana_pico}</td><td class=\"num\">{br(x.pct_se9_22)}%</td>"
        f"<td class=\"num\">{inteiro(x.obitos_por_dengue)}</td></tr>"
        for x in temp.itertuples())
    # "</" escapado para o JSON não fechar a tag <script> por engano
    valores["dados_json"] = json.dumps(dados, ensure_ascii=False, default=int).replace("</", "<\\/")
    modelo = Template((PASTA / "painel_modelo.html").read_text(encoding="utf-8"))
    (PASTA / "painel.html").write_text(modelo.substitute(valores), encoding="utf-8")


def main():
    GRAFICOS.mkdir(exist_ok=True)
    con = sqlite3.connect(BANCO) if "--reusar-banco" in sys.argv and BANCO.exists() else carregar_banco()
    r = rodar_consultas(con)
    con.close()

    semanal = r["02_semanal"]
    temporadas = r["01_temporadas"]
    previsao, ajustes, pico_tipico, por_temporada = testar_previsao(r["07_acumulado_por_corte"], semanal, temporadas)
    previsao.to_csv(RESULTADOS / "08_previsao_tamanho.csv", index=False, encoding="utf-8-sig")
    por_temporada[8].to_csv(RESULTADOS / "09_previsao_fevereiro_por_temporada.csv", index=False, encoding="utf-8-sig")
    print(f"\nTeste da previsão (deixa uma temporada de fora)\n{previsao.to_string(index=False)}")

    grafico_calendario(semanal)
    grafico_temporadas(temporadas)
    grafico_antecedencia(previsao)
    grafico_sinal(temporadas, ajustes)
    grafico_atual(r["06_temporada_atual"])
    grafico_regiao(semanal, 2025)

    t, conclusoes = calcular_numeros(r, previsao, pico_tipico, por_temporada[8])
    (RESULTADOS / "numeros.json").write_text(
        json.dumps({"destaques": destaques(t), "texto": t, "conclusoes": conclusoes},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    (RESULTADOS / "conclusoes.md").write_text(
        "\n".join(f"{i}. {c}" for i, c in enumerate(conclusoes, start=1)) + "\n", encoding="utf-8")
    if (PASTA / "painel_modelo.html").exists():
        gerar_painel(t, r, previsao, ajustes, pico_tipico)
    print("\nConclusões")
    for i, c in enumerate(conclusoes, start=1):
        print(f"  {i}. {c}")
    print("\nPronto: graficos/, resultados/ e painel.html atualizados.")


if __name__ == "__main__":
    main()

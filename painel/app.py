"""Painel da E3 (issue #45): responde à pergunta de gestão do BlackSpot.

Lê só tabelas de consumo do dbt, no schema analitico_marts, e não calcula métrica nenhuma
por conta própria (contrato da E4, docs/e4/README.md):
- mart_risco_trecho_ano (issue #43): acidentes graves por trecho de 10 km e ano;
- mart_persistencia_trecho (issue #53): em quantos anos cada trecho ficou entre os 50 mais graves;
- mart_risco_municipio_ano (issue #42): acidentes graves por município e ano;
- mapa_trecho, mapa_acidente_grave e mapa_municipio (issue #57): onde ficam no mapa;
- mart_perfil_trecho e mart_perfil_comparacao (issue #58): a ficha do trecho, se já existirem;
- mart_lista_trecho_ano, mart_lista_municipio_ano e mart_resumo_ano: as listas dos 20 piores e
  os números do topo das abas;
- mart_causa_ano, mart_causa_trecho_ano, mart_causa_trecho, mart_causa_municipio_ano e
  mart_causa_lista_municipio_ano: as causas dos acidentes graves.
O relevo (issue #59) fica fora do painel: é comparação, e não causa dos pontos negros.

Conecta com o papel painel_leitor, que só lê analitico_marts (issue #52, docs/e4/acesso.md).
Se uma tabela ainda não existir (o `dbt build` não rodou), a seção mostra um aviso.
"""

from __future__ import annotations

import json
from decimal import Decimal

import altair as alt
import pandas as pd
import psycopg
import pydeck as pdk
import streamlit as st

SCHEMA = "analitico_marts"

# Nome que cada coluna das tabelas do dbt mostra no painel.
ROTULOS = {
    "trecho": "Trecho",
    "municipio": "Município",
    "graves": "Acidentes graves",
    "mortos": "Mortos",
    "populacao": "População",
    "graves_por_100_mil": "Acidentes graves por 100 mil habitantes",
    "anos_no_top_50": "Anos entre os 50 mais graves",
    "graves_no_total": "Acidentes graves nos anos em que esteve no top 50",
    "graves_todos_os_anos": "Acidentes graves em todos os anos",
    "graves_bat": "Acidentes graves desde 2017",
    "pct_curva": "Em curva (%)",
    "pct_declive": "Em declive (%)",
    "pct_pista_simples": "Em pista simples (%)",
    "pct_urbano": "Em área urbana (%)",
    "pct_noite": "À noite (%)",
    "pct_chuva": "Com chuva (%)",
    "causa_principal": "Causa mais frequente",
    "causa_principal_desde_2021": "Causa mais frequente desde 2021",
    "tipo_principal": "Tipo de acidente mais frequente",
    "pct_pontos_negros": "Pontos negros (%)",
    "pct_demais_trechos": "Demais trechos (%)",
}


def rotular(df: pd.DataFrame) -> pd.DataFrame:
    return df.rename(columns=ROTULOS)


def ficha(df: pd.DataFrame) -> pd.DataFrame:
    """Uma linha da tabela virada de lado: cada coluna vira uma linha com o seu rótulo."""
    def texto(v):
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return "—"
        if isinstance(v, float):
            return br(v, 1)
        if isinstance(v, int):
            return br(v)
        return str(v)
    return df.T.rename(index=ROTULOS, columns={0: "Valor"}).map(texto)


def altura(df: pd.DataFrame) -> int:
    """Altura que mostra todas as linhas de uma tabela curta, sem barra de rolagem."""
    return 35 * (len(df) + 1) + 3


# --- Gráficos ----------------------------------------------------------------------
AZUL = "#257de0"         # a série principal (ou os pontos negros, na comparação)
CINZA = "#b8b8b8"        # a referência (os demais trechos)
TEXTO = "#444444"
GRADE = "#ececec"


def br(valor: float, casas: int = 0) -> str:
    """Número no formato brasileiro: 1.234 e 12,5."""
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def eixo_y(rotulo_limite: int = 340) -> alt.Axis:
    return alt.Axis(labelLimit=rotulo_limite, labelFontSize=12, labelColor=TEXTO, ticks=False,
                    domain=False, labelPadding=8, labelOverlap=False)


def eixo_x(titulo: str, passo_minimo: float | None = 1) -> alt.Axis:
    extra = {"tickMinStep": passo_minimo} if passo_minimo else {}
    return alt.Axis(title=titulo, grid=True, **extra, gridColor=GRADE, domain=False, ticks=False,
                    tickCount=5, labelColor=TEXTO, titleColor=TEXTO, titleFontWeight="normal",
                    labelExpr="replace(replace(replace(format(datum.value, ',~f'), ',', '_'), '.', ','), '_', '.')")


def barras(df: pd.DataFrame, categoria: str, valor: str, titulo_valor: str,
           dicas: list[tuple[str, str]], casas: int = 0, rotulo_limite: int = 340) -> alt.LayerChart:
    """Ranking em barras horizontais, do maior para o menor, com o valor na ponta da barra.

    dicas: (coluna, título) que aparecem ao passar o mouse.
    """
    df = df.copy()
    df["_valor"] = [br(v, casas) for v in df[valor]]
    ordem = df.sort_values(valor, ascending=False, kind="stable")[categoria].tolist()
    base = alt.Chart(df).encode(
        y=alt.Y(f"{categoria}:N", sort=ordem, title=None, axis=eixo_y(rotulo_limite)),
        x=alt.X(f"{valor}:Q", axis=eixo_x(titulo_valor, 1 if casas == 0 else None),
                scale=alt.Scale(nice=True)),
        tooltip=[alt.Tooltip(f"{c}:N", title=t) for c, t in dicas])
    barra = base.mark_bar(size=18, color=AZUL, cornerRadiusEnd=4)
    rotulo = base.mark_text(align="left", dx=5, fontSize=11, color=TEXTO).encode(text="_valor:N")
    return (barra + rotulo).properties(height=alt.Step(28)).configure_view(strokeWidth=0)


def comparacao(df: pd.DataFrame, categoria: str, titulo_valor: str,
               nomes: tuple[str, str] = ("Pontos negros", "Demais trechos")) -> alt.Chart:
    """Um grupo (azul) contra a referência (cinza), lado a lado em cada categoria.

    df traz as colunas pct_pontos_negros (o grupo) e pct_demais_trechos (a referência).
    """
    longo = df.melt(id_vars=categoria, value_vars=["pct_pontos_negros", "pct_demais_trechos"],
                    var_name="serie", value_name="pct")
    longo["Grupo"] = longo["serie"].map({"pct_pontos_negros": nomes[0], "pct_demais_trechos": nomes[1]})
    longo["_valor"] = [br(v, 1) + "%" for v in longo["pct"]]
    ordem = df.sort_values("pct_pontos_negros", ascending=False)[categoria].tolist()
    cor = alt.Color("Grupo:N", scale=alt.Scale(domain=list(nomes), range=[AZUL, CINZA]),
                    legend=alt.Legend(title=None, orient="top", labelColor=TEXTO, labelLimit=400))
    base = alt.Chart(longo).encode(
        y=alt.Y(f"{categoria}:N", sort=ordem, title=None, axis=eixo_y(420)),
        yOffset=alt.YOffset("Grupo:N", sort=list(nomes)),
        x=alt.X("pct:Q", axis=eixo_x(titulo_valor, None)),
        tooltip=[alt.Tooltip(f"{categoria}:N", title=" "), alt.Tooltip("Grupo:N", title="Grupo"),
                 alt.Tooltip("_valor:N", title="Percentual")])
    barra = base.mark_bar(size=11, cornerRadiusEnd=3).encode(color=cor)
    rotulo = base.mark_text(align="left", dx=4, fontSize=10, color=TEXTO).encode(text="_valor:N")
    return (barra + rotulo).properties(height=alt.Step(15)).configure_view(strokeWidth=0)


def evolucao(df: pd.DataFrame, titulo_valor: str) -> alt.Chart:
    """Acidentes graves ano a ano (colunas ano e graves)."""
    df = df.copy()
    df["_valor"] = [br(v) for v in df["graves"]]
    base = alt.Chart(df).encode(
        x=alt.X("ano:O", title=None, axis=alt.Axis(labelAngle=0, labelColor=TEXTO, ticks=False,
                                                   domain=False, labelOverlap=True)),
        y=alt.Y("graves:Q", axis=eixo_x(titulo_valor)),
        tooltip=[alt.Tooltip("ano:O", title="Ano"), alt.Tooltip("_valor:N", title=titulo_valor)])
    linha = base.mark_line(color=AZUL, strokeWidth=2)
    pontos = base.mark_point(color=AZUL, filled=True, size=50, stroke="white", strokeWidth=2)
    return (linha + pontos).properties(height=220).configure_view(strokeWidth=0)

st.set_page_config(page_title="BlackSpot", layout="wide")

ANO_CORRENTE = __import__("datetime").date.today().year


@st.cache_data(ttl=300)
def consultar(sql: str, params: tuple = ()) -> pd.DataFrame:
    with psycopg.connect() as conn, conn.cursor() as cur:
        cur.execute(sql, params)
        colunas = [c.name for c in cur.description]
        linhas = [[float(v) if isinstance(v, Decimal) else v for v in linha] for linha in cur.fetchall()]
        return pd.DataFrame(linhas, columns=colunas)


@st.cache_data(ttl=300)
def colunas_da_tabela(tabela: str) -> list[str]:
    df = consultar(
        "SELECT column_name FROM information_schema.columns WHERE table_schema = %s AND table_name = %s",
        (SCHEMA, tabela))
    return df["column_name"].tolist()


st.title("BlackSpot: onde estão os pontos negros das rodovias federais")
st.markdown(
    "> **Pergunta de gestão:** quais trechos de 10 km das rodovias federais concentraram mais "
    "acidentes com mortos ou feridos graves, e esses trechos se mantêm de um ano para o outro?")
st.caption("Dados abertos da PRF (2007–2026) e do IBGE. Acidente grave = com morto ou ferido grave.")

aba_mapa, aba_trechos, aba_municipios = st.tabs(
    ["Mapa dos pontos negros", "Trechos mais graves", "Municípios mais perigosos"])


def existe(tabela: str) -> bool:
    return bool(colunas_da_tabela(tabela))


# Cores do mapa. Só apresentação: os números vêm prontos das tabelas do dbt.
VERMELHO = [200, 30, 30]
ESCALA_TAXA = [  # graves por 100 mil habitantes -> cor do município
    (25, [254, 229, 217]), (50, [252, 174, 145]), (100, [251, 106, 74]),
    (200, [222, 45, 38]), (float("inf"), [165, 15, 21])]


def cor_da_taxa(taxa: float | None) -> list[int]:
    if taxa is None or pd.isna(taxa):
        return [200, 200, 200, 60]
    for limite, cor in ESCALA_TAXA:
        if taxa < limite:
            return cor + [150]
    return ESCALA_TAXA[-1][1] + [150]


def cor_da_persistencia(anos: float | None, maximo: int) -> list[int]:
    """Do amarelo (poucos anos no top 50) ao vermelho escuro (todos os anos)."""
    if anos is None or pd.isna(anos) or anos == 0:
        return [120, 120, 120, 140]
    f = min(anos / maximo, 1.0)
    return [int(255 - 90 * f), int(200 * (1 - f)), int(40 * (1 - f)), 220]


def poligonos(geojson: str) -> list:
    g = json.loads(geojson)
    if g["type"] == "Polygon":
        return [g["coordinates"]]
    if g["type"] == "MultiPolygon":
        return g["coordinates"]
    return []


# --- Mapa -------------------------------------------------------------------------
def causas_do_trecho(chave_trecho: str, ano: int | None) -> pd.DataFrame:
    """As 10 causas com mais acidentes graves do trecho, no ano ou (ano None) em todos os anos."""
    if ano is None:
        return consultar(
            f"""SELECT causa, grupo, graves, mortos FROM {SCHEMA}.mart_causa_trecho
                WHERE chave_trecho = %s ORDER BY graves DESC, causa LIMIT 10""", (chave_trecho,))
    return consultar(
        f"""SELECT causa, grupo, graves, mortos FROM {SCHEMA}.mart_causa_trecho_ano
            WHERE chave_trecho = %s AND ano = %s ORDER BY graves DESC, causa LIMIT 10""",
        (chave_trecho, ano))


def grafico_causas(causas: pd.DataFrame, rotulo_limite: int = 240) -> None:
    causas = causas.copy()
    causas["graves_txt"] = [br(v) for v in causas["graves"]]
    causas["mortos_txt"] = [br(v) for v in causas["mortos"]]
    st.altair_chart(barras(causas, "causa", "graves", "Acidentes graves",
                           [("causa", "Causa"), ("grupo", "Grupo"), ("graves_txt", "Acidentes graves"),
                            ("mortos_txt", "Mortos")], rotulo_limite=rotulo_limite),
                    width="stretch")


AVISO_CAUSA = ("A causa é a que a PRF registrou como principal. A PRF deixou de usar "
               "'Falta de atenção à condução' em 2020, por isso ela pesa mais nos anos antigos.")

with aba_mapa:
    if not existe("mapa_trecho"):
        st.info("As tabelas do mapa (`mapa_trecho`, `mapa_acidente_grave` e `mapa_municipio`) "
                "ainda não foram criadas. Rode `docker compose run --rm dbt build`.")
    else:
        anos = consultar(f"SELECT DISTINCT ano FROM {SCHEMA}.mart_risco_trecho_ano ORDER BY ano")["ano"].tolist()
        ufs = consultar(f"SELECT DISTINCT uf FROM {SCHEMA}.mapa_trecho ORDER BY uf")["uf"].tolist()
        c_ano, c_uf, c_camadas = st.columns([1, 1, 2])
        ano = c_ano.selectbox("Ano", anos, index=len(anos) - 2 if len(anos) > 1 else 0, key="ano_mapa")
        uf = c_uf.selectbox("UF", ["Brasil"] + ufs, key="uf_mapa")
        with c_camadas:
            ver_densidade = st.checkbox("Densidade dos acidentes graves", value=True, key="densidade")
            ver_municipios = st.checkbox("Municípios por graves a cada 100 mil habitantes",
                                         value=False, key="municipios")
        todas = uf == "Brasil"

        tem_persistencia = existe("mart_persistencia_trecho")
        trechos = consultar(
            f"""SELECT m.chave_trecho, m.rotulo, m.longitude, m.latitude, a.graves, a.mortos
                    {", p.anos_no_top_50" if tem_persistencia else ""}
                FROM {SCHEMA}.mapa_trecho m
                JOIN {SCHEMA}.mart_risco_trecho_ano a ON a.chave_trecho = m.chave_trecho AND a.ano = %s
                {f"LEFT JOIN {SCHEMA}.mart_persistencia_trecho p ON p.chave_trecho = m.chave_trecho"
                 if tem_persistencia else ""}
                WHERE a.graves > 0 AND (%s OR m.uf = %s)""", (ano, todas, uf))

        camadas = []
        if ver_municipios and existe("mapa_municipio"):
            mun = consultar(
                f"""SELECT m.cod_municipio, m.nome, m.uf, m.geojson, a.graves, a.mortos,
                           a.graves_por_100_mil, a.posicao_taxa
                    FROM {SCHEMA}.mapa_municipio m
                    LEFT JOIN {SCHEMA}.mart_risco_municipio_ano a
                           ON a.cod_municipio = m.cod_municipio AND a.ano = %s
                    WHERE %s OR m.uf = %s""", (ano, todas, uf))
            linhas = []
            for r in mun.itertuples():
                # A taxa só vale com 10 ou mais graves no ano (posicao_taxa não nula, E3).
                taxa = r.graves_por_100_mil if pd.notna(r.posicao_taxa) else None
                graves = int(r.graves) if pd.notna(r.graves) else 0
                texto = (f"{r.nome} ({r.uf})\n{graves} acidentes graves em {ano}\n"
                         + (f"{br(r.graves_por_100_mil, 1)} graves por 100 mil habitantes"
                            if taxa is not None else "menos de 10 graves no ano: taxa não comparável")
                         + "\nClique para ver a ficha")
                for p in poligonos(r.geojson):
                    linhas.append({"poligono": p, "cor": cor_da_taxa(taxa), "texto": texto,
                                   "cod_municipio": str(r.cod_municipio), "municipio": f"{r.nome} ({r.uf})"})
            camadas.append(pdk.Layer(
                "SolidPolygonLayer", pd.DataFrame(linhas), id="municipios", get_polygon="poligono",
                get_fill_color="cor", pickable=True, auto_highlight=True))
            # O contorno vai numa camada à parte: o PolygonLayer (composto) desenha o contorno,
            # mas o clique nele não chega ao Streamlit.
            contornos = [{"caminho": anel} for linha in linhas for anel in linha["poligono"]]
            camadas.append(pdk.Layer(
                "PathLayer", contornos, id="contornos", get_path="caminho",
                get_color=[255, 255, 255, 120], width_min_pixels=0.5, pickable=False))
        elif ver_municipios:
            st.info("A tabela `mapa_municipio` ainda não foi criada.")

        if ver_densidade:
            if ano < 2017:
                st.caption(f"Densidade: a PRF só publica a coordenada do acidente desde 2017, e o ano "
                           f"escolhido é {ano}.")
            else:
                pontos = consultar(
                    f"""SELECT longitude, latitude FROM {SCHEMA}.mapa_acidente_grave
                        WHERE ano = %s AND (%s OR uf = %s)""", (ano, todas, uf))
                camadas.append(pdk.Layer(
                    "HeatmapLayer", pontos, id="densidade", get_position=["longitude", "latitude"],
                    radius_pixels=25, intensity=1, threshold=0.05, opacity=0.6))

        if not trechos.empty:
            maximo = int(trechos["anos_no_top_50"].max()) if tem_persistencia else 1
            trechos["cor"] = [cor_da_persistencia(a, maximo) if tem_persistencia else VERMELHO + [200]
                              for a in (trechos["anos_no_top_50"] if tem_persistencia
                                        else [None] * len(trechos))]
            trechos["raio"] = trechos["graves"].astype(float) ** 0.5 * 1500
            trechos["texto"] = [
                f"{r.rotulo}\n{int(r.graves)} acidentes graves e {int(r.mortos)} mortos em {ano}"
                + (f"\n{int(r.anos_no_top_50 or 0)} anos entre os 50 trechos mais graves"
                   if tem_persistencia else "")
                + "\nClique para ver a ficha"
                for r in trechos.itertuples()]
            camadas.append(pdk.Layer(
                "ScatterplotLayer", trechos, id="trechos",
                get_position=["longitude", "latitude"],
                get_radius="raio", get_fill_color="cor", radius_min_pixels=3, radius_max_pixels=30,
                stroked=True, get_line_color=[255, 255, 255], line_width_min_pixels=0.5, pickable=True,
                auto_highlight=True))

        if todas or trechos.empty:
            vista = pdk.ViewState(latitude=-14.5, longitude=-52.0, zoom=3.4)
        else:
            vista = pdk.ViewState(latitude=float(trechos["latitude"].mean()),
                                  longitude=float(trechos["longitude"].mean()), zoom=5.6)
        dica = {"text": "{texto}", "style": {"backgroundColor": "white", "color": "#222",
                                            "fontSize": "13px", "border": "1px solid #ddd",
                                            "borderRadius": "6px", "padding": "8px 10px"}}
        evento = st.pydeck_chart(pdk.Deck(layers=camadas, initial_view_state=vista, map_provider="carto",
                                          map_style="light", tooltip=dica),
                                 height=560, on_select="rerun", selection_mode="single-object",
                                 key="mapa")

        # O que foi clicado: um trecho escolhe a ficha do trecho; um município abre a ficha dele.
        selecionados = (evento.selection.get("objects", {}) if evento else {}) or {}
        clicado_trecho = (selecionados.get("trechos") or [None])[0]
        clicado_municipio = (selecionados.get("municipios") or [None])[0]
        if clicado_trecho and clicado_trecho.get("rotulo") != st.session_state.get("_ultimo_clique"):
            st.session_state["_ultimo_clique"] = clicado_trecho["rotulo"]
            st.session_state["trecho_ficha"] = clicado_trecho["rotulo"]

        legenda = ["**Círculos:** os trechos de 10 km com acidente grave no ano; o tamanho é o "
                   "número de graves no ano."]
        if tem_persistencia:
            legenda.append("**Cor do círculo:** em quantos anos o trecho ficou entre os 50 mais "
                           "graves do país, do amarelo (poucos) ao vermelho escuro (todos).")
        if ver_densidade:
            legenda.append("**Mancha:** onde os acidentes graves do ano se concentram.")
        if ver_municipios:
            legenda.append("**Municípios:** graves por 100 mil habitantes no ano, do mais claro "
                           "(menos de 25) ao mais escuro (200 ou mais); cinza = menos de 10 "
                           "graves no ano, quando a taxa não é comparável.")
        legenda.append("Passe o mouse sobre um trecho ou município para ver o nome; **clique** para "
                       "abrir a ficha logo abaixo"
                       + ("." if ver_municipios else " (para clicar em municípios, ligue a camada "
                                                      "de municípios acima)."))
        st.markdown("  \n".join(legenda))
        st.caption("A coordenada do acidente só existe desde 2017 (sistema BAT da PRF). De 2019 a "
                   "2024, metade das coordenadas é um ponto padrão da PRF, e não o local do "
                   "acidente: esses pontos ficam fora do mapa. Por isso, o lugar de cada trecho é "
                   "o centro dos acidentes com coordenada confiável.")

        # --- Ficha do município (clicado no mapa) ---------------------------------------
        if clicado_municipio:
            cod = clicado_municipio["cod_municipio"]
            st.subheader(f"Ficha do município: {clicado_municipio['municipio']}")
            serie = consultar(
                f"""SELECT ano, graves, mortos, populacao, graves_por_100_mil, posicao_taxa
                    FROM {SCHEMA}.mart_risco_municipio_ano WHERE cod_municipio = %s ORDER BY ano""",
                (cod,))
            no_ano = serie[serie["ano"] == ano]
            if no_ano.empty:
                st.info(f"Nenhum acidente nas rodovias federais deste município em {ano}.")
            else:
                m = no_ano.iloc[0]
                c1, c2, c3, c4 = st.columns(4)
                c1.metric(f"Acidentes graves em {ano}", br(m["graves"]))
                c2.metric(f"Mortos em {ano}", br(m["mortos"]))
                c3.metric("Graves por 100 mil habitantes",
                          br(m["graves_por_100_mil"], 1) if pd.notna(m["posicao_taxa"]) else "—",
                          help="Só calculada com 10 ou mais acidentes graves no ano.")
                c4.metric("População", br(m["populacao"]))
            st.markdown("**Acidentes graves por ano**")
            st.altair_chart(evolucao(serie, "Acidentes graves"), width="stretch")
            st.caption(f"{ANO_CORRENTE} ainda está em andamento: o número vai subir.")

            st.markdown(f"**Principais causas dos acidentes graves em {ano}**")
            if existe("mart_causa_municipio_ano"):
                causas = consultar(
                    f"""SELECT causa, grupo, graves, mortos FROM {SCHEMA}.mart_causa_municipio_ano
                        WHERE cod_municipio = %s AND ano = %s
                        ORDER BY graves DESC LIMIT 10""", (cod, ano))
                if causas.empty:
                    st.caption("Sem acidentes graves neste ano.")
                else:
                    grafico_causas(causas, rotulo_limite=420)
                    st.caption(AVISO_CAUSA)
            else:
                st.info("A tabela `mart_causa_municipio_ano` ainda não foi criada. Rode "
                        "`docker compose run --rm dbt build`.")

        # --- Ficha do trecho ------------------------------------------------------------
        st.subheader("Ficha do trecho")
        if trechos.empty:
            st.info("Nenhum trecho com acidente grave nesse ano e UF.")
        else:
            ordem = trechos.sort_values("graves", ascending=False)
            opcoes = ordem["rotulo"].tolist()
            if st.session_state.get("trecho_ficha") not in opcoes:
                st.session_state.pop("trecho_ficha", None)
            escolha = st.selectbox("Trecho (do mais grave para o menos grave no ano; ou clique "
                                   "num círculo do mapa)", opcoes, key="trecho_ficha")
            t = ordem[ordem["rotulo"] == escolha].iloc[0]
            c1, c2, c3 = st.columns(3)
            c1.metric(f"Acidentes graves em {ano}", int(t["graves"]))
            c2.metric(f"Mortos em {ano}", int(t["mortos"]))
            if tem_persistencia:
                c3.metric("Anos entre os 50 mais graves", int(t["anos_no_top_50"] or 0))

            st.markdown("**Acidentes graves por ano**")
            serie = consultar(
                f"""SELECT ano, graves FROM {SCHEMA}.mart_risco_trecho_ano
                    WHERE chave_trecho = %s ORDER BY ano""", (t["chave_trecho"],))
            st.altair_chart(evolucao(serie, "Acidentes graves"), width="stretch")
            st.caption(f"{ANO_CORRENTE} ainda está em andamento: o número vai subir.")

            st.markdown("**Principais causas dos acidentes graves**")
            periodo = st.radio("Período das causas", [f"Em {ano}", "Em todos os anos"],
                               horizontal=True, key="periodo_causa", label_visibility="collapsed")
            causas = causas_do_trecho(t["chave_trecho"], ano if periodo == f"Em {ano}" else None)
            if causas.empty:
                st.caption("Sem acidentes graves no período.")
            else:
                grafico_causas(causas, rotulo_limite=420)
                st.caption(AVISO_CAUSA)

            st.markdown("**Perfil dos acidentes graves**")
            if existe("mart_perfil_trecho"):
                perfil = consultar(f"SELECT * FROM {SCHEMA}.mart_perfil_trecho WHERE chave_trecho = %s",
                                   (t["chave_trecho"],))
                if perfil.empty:
                    st.caption("Sem perfil para este trecho.")
                else:
                    tabela = ficha(perfil.drop(columns=["chave_trecho"])
                                   .rename(columns={"graves": "graves_todos_os_anos"}))
                    st.dataframe(tabela, width="stretch", height=altura(tabela))
            else:
                st.info("A tabela `mart_perfil_trecho` ainda não foi criada.")

        # --- Pontos negros x demais trechos ---------------------------------------------
        st.subheader("O que os pontos negros têm de diferente")
        if existe("mart_perfil_comparacao"):
            comp = consultar(f"""SELECT atributo, pct_pontos_negros, pct_demais_trechos
                                 FROM {SCHEMA}.mart_perfil_comparacao""")
            st.altair_chart(comparacao(comp, "atributo", "% dos acidentes graves"), width="stretch")
            st.caption("Em cada característica, a % dos acidentes graves dos pontos negros que a "
                       "têm, contra a % nos demais trechos.")
        else:
            st.info("A tabela `mart_perfil_comparacao` ainda não foi criada.")


# --- Trechos ----------------------------------------------------------------------
with aba_trechos:
    esperadas = {"br", "uf", "km_inicio", "ano", "graves"}
    colunas = set(colunas_da_tabela("mart_risco_trecho_ano"))
    if not colunas:
        st.info("A tabela de trechos (`mart_risco_trecho_ano`) ainda não foi criada. "
                "Rode `docker compose run --rm dbt build` depois que ela entrar na `main`.")
    elif not esperadas <= colunas or not all(existe(t) for t in (
            "mart_lista_trecho_ano", "mart_resumo_ano", "mart_causa_ano")):
        st.warning("As tabelas da aba (`mart_lista_trecho_ano`, `mart_resumo_ano` e `mart_causa_ano`) "
                   "ainda não foram criadas. Rode `docker compose run --rm dbt build`.")
    else:
        anos = consultar(f"""SELECT ano FROM {SCHEMA}.mart_resumo_ano
                             WHERE ano_completo ORDER BY ano""")["ano"].tolist()
        ano = st.selectbox("Ano", anos, index=len(anos) - 1, key="ano_trecho",
                           help="Só anos completos: o ano corrente ainda não fechou.")

        top = consultar(
            f"""SELECT chave_trecho, rotulo, municipio_principal, graves, mortos, anos_no_top_50
                FROM {SCHEMA}.mart_lista_trecho_ano WHERE ano = %s ORDER BY ordem""", (ano,))
        top["trecho"] = [f"{m or '?'} · {r}" for m, r in zip(top["municipio_principal"], top["rotulo"])]
        resumo = consultar(f"SELECT * FROM {SCHEMA}.mart_resumo_ano WHERE ano = %s", (ano,)).iloc[0]
        n_repetidos = resumo["lista_trechos_no_top_50_ano_anterior"]
        tem_anterior = pd.notna(n_repetidos)

        # --- 1. O resumo ------------------------------------------------------------
        st.subheader(f"Em {ano}, em poucas palavras")
        c1, c2, c3 = st.columns(3)
        c1.metric("Trechos de 10 km com acidente grave", br(resumo["trechos_com_grave"]))
        c2.metric("Acidentes graves nos 20 piores trechos",
                  f"{br(resumo['pct_graves_lista_trechos'], 1)}%",
                  help="Parcela de todos os acidentes graves do ano nas rodovias federais.")
        c3.metric(f"Dos 20 piores, já estavam no top 50 em {ano - 1}",
                  f"{int(n_repetidos)} de {len(top)}" if tem_anterior else "—",
                  help="Top 50: os 50 trechos com mais acidentes graves do país naquele ano.")
        st.markdown(
            f"Os 20 piores trechos são só {br(resumo['pct_trechos_lista'], 1)}% dos trechos com "
            f"acidente grave, mas reúnem {br(resumo['pct_graves_lista_trechos'], 1)}% desses "
            f"acidentes."
            + (f" E **{int(n_repetidos)} deles já estavam entre os 50 piores do país em {ano - 1}**: o "
               "problema se repete de um ano para o outro." if tem_anterior else ""))

        # --- 2. Quais são ----------------------------------------------------------
        st.subheader(f"1. Quais são os 20 trechos mais graves de {ano}")
        top["_valor"] = [br(v) for v in top["graves"]]
        top["mortos_txt"] = [br(v) for v in top["mortos"]]
        top["anos_txt"] = [br(v) for v in top["anos_no_top_50"]]
        ordem = top["trecho"].tolist()
        base = alt.Chart(top).encode(
            y=alt.Y("trecho:N", sort=ordem, title=None, axis=eixo_y(420)),
            x=alt.X("graves:Q", axis=eixo_x(f"Acidentes graves em {ano}")),
            tooltip=[alt.Tooltip("trecho:N", title="Trecho"), alt.Tooltip("_valor:N", title="Acidentes graves"),
                     alt.Tooltip("mortos_txt:N", title="Mortos"),
                     alt.Tooltip("anos_txt:N", title="Anos no top 50 (2007 em diante)")])
        grafico = (base.mark_bar(size=18, cornerRadiusEnd=4, color=AZUL)
                   + base.mark_text(align="left", dx=5, fontSize=11, color=TEXTO).encode(text="_valor:N"))
        st.altair_chart(grafico.properties(height=alt.Step(28)).configure_view(strokeWidth=0),
                        width="stretch")
        st.caption("O nome antes do trecho é o município onde mais acontecem os acidentes dele. "
                   "Acidente grave = com morto ou ferido grave.")

        # --- 3. Eles se mantêm? -----------------------------------------------------
        st.subheader("2. Eles se mantêm de um ano para o outro?")
        historico = consultar(
            f"""SELECT chave_trecho, ano, no_top_50, graves, posicao
                FROM {SCHEMA}.mart_risco_trecho_ano
                WHERE chave_trecho = ANY(%s) AND ano_completo""", (top["chave_trecho"].tolist(),))
        todos_anos = consultar(f"""SELECT DISTINCT ano FROM {SCHEMA}.mart_risco_trecho_ano
                                   WHERE ano_completo ORDER BY ano""")["ano"].tolist()
        grade = (pd.MultiIndex.from_product([top["chave_trecho"], todos_anos], names=["chave_trecho", "ano"])
                 .to_frame(index=False)
                 .merge(historico, on=["chave_trecho", "ano"], how="left")
                 .merge(top[["chave_trecho", "trecho"]], on="chave_trecho"))
        grade["Situação"] = ["Entre os 50 mais graves do país" if t is True else "Fora do top 50"
                             for t in grade["no_top_50"]]
        grade["graves_txt"] = [br(v) if pd.notna(v) else "0" for v in grade["graves"]]
        grade["posicao_txt"] = [f"{int(v)}º" if pd.notna(v) else "—" for v in grade["posicao"]]
        celulas = alt.Chart(grade).mark_rect(cornerRadius=2, stroke="white", strokeWidth=2).encode(
            x=alt.X("ano:O", title=None, axis=alt.Axis(orient="top", labelAngle=0, labelColor=TEXTO,
                                                       ticks=False, domain=False, labelOverlap=True)),
            y=alt.Y("trecho:N", sort=ordem, title=None, axis=eixo_y(420)),
            color=alt.Color("Situação:N", scale=alt.Scale(
                domain=["Entre os 50 mais graves do país", "Fora do top 50"], range=[AZUL, "#ececec"]),
                legend=alt.Legend(title=None, orient="bottom", labelColor=TEXTO, labelLimit=400)),
            tooltip=[alt.Tooltip("trecho:N", title="Trecho"), alt.Tooltip("ano:O", title="Ano"),
                     alt.Tooltip("posicao_txt:N", title="Posição no país"),
                     alt.Tooltip("graves_txt:N", title="Acidentes graves")])
        st.altair_chart(celulas.properties(height=alt.Step(26)).configure_view(strokeWidth=0),
                        width="stretch")
        st.caption("Cada linha é um dos 20 trechos acima, na mesma ordem. Cada quadrado azul é um ano em "
                   "que o trecho ficou entre os 50 mais graves do país. Linha quase toda azul = o problema "
                   "é antigo e não foi resolvido; azul só no fim = um problema novo.")

        # --- 4. Por quê -------------------------------------------------------------
        st.subheader(f"3. Por que acontecem? As causas dos acidentes graves em {ano}")
        causas = consultar(
            f"""SELECT causa, grupo, graves, pct_graves AS pct, pct_grupo
                FROM {SCHEMA}.mart_causa_ano WHERE ano = %s ORDER BY graves DESC, causa""", (ano,))
        principal = causas.sort_values(["pct_grupo", "grupo"], ascending=[False, True]).iloc[0]
        st.markdown(f"**{br(principal['pct_grupo'], 0)}% dos acidentes graves** têm como causa principal "
                    f"algo do grupo **{principal['grupo']}**. As 10 causas mais frequentes:")
        dez = causas.head(10).copy()
        dez["pct_txt"] = [br(v, 1) + "%" for v in dez["pct"]]
        dez["graves_txt"] = [br(v) for v in dez["graves"]]
        grafico_c = barras(dez, "causa", "pct", "% dos acidentes graves do ano",
                           [("causa", "Causa"), ("grupo", "Grupo"), ("pct_txt", "% dos graves"),
                            ("graves_txt", "Acidentes graves")], casas=1, rotulo_limite=420)
        st.altair_chart(grafico_c, width="stretch")
        st.caption(AVISO_CAUSA)

        with st.expander("Ver os trechos que mais se repetiram no top 50 desde 2007"):
            persistencia = consultar(
                f"""SELECT rotulo AS trecho, anos_no_top_50, graves_no_total
                    FROM {SCHEMA}.mart_persistencia_trecho
                    WHERE br <> 0 AND anos_no_top_50 > 0
                    ORDER BY anos_no_top_50 DESC, graves_no_total DESC LIMIT 20""")
            st.dataframe(rotular(persistencia[["trecho", "anos_no_top_50", "graves_no_total"]]),
                         hide_index=True, width="stretch")

# --- Municípios -------------------------------------------------------------------
with aba_municipios:
    if not all(existe(t) for t in ("mart_risco_municipio_ano", "mart_lista_municipio_ano",
                                    "mart_resumo_ano")):
        st.info("As tabelas da aba (`mart_risco_municipio_ano`, `mart_lista_municipio_ano` e "
                "`mart_resumo_ano`) ainda não foram criadas. Rode `docker compose run --rm dbt build`.")
    else:
        anos = consultar(f"""SELECT ano FROM {SCHEMA}.mart_resumo_ano
                             WHERE ano_completo AND municipios_na_lista > 0 ORDER BY ano""")["ano"].tolist()
        ano = st.selectbox("Ano", anos, index=len(anos) - 1, key="ano_mun",
                           help="Só anos completos: o ano corrente ainda não fechou.")

        absoluto = consultar(
            f"""SELECT cod_municipio, nome || ' (' || uf || ')' AS municipio, graves, mortos, populacao
                FROM {SCHEMA}.mart_lista_municipio_ano WHERE ano = %s ORDER BY ordem""", (ano,))
        resumo = consultar(f"SELECT * FROM {SCHEMA}.mart_resumo_ano WHERE ano = %s", (ano,)).iloc[0]
        repetidos = resumo["lista_municipios_no_top_20_ano_anterior"]
        tem_anterior = pd.notna(repetidos)
        parcela = resumo["pct_graves_lista_municipios"]

        # --- O resumo ---------------------------------------------------------------
        st.subheader(f"Em {ano}, em poucas palavras")
        c1, c2, c3 = st.columns(3)
        c1.metric("Municípios com acidente grave em rodovia federal", br(resumo["municipios_com_grave"]))
        c2.metric("Acidentes graves nos 20 municípios com mais graves", f"{br(parcela, 1)}%",
                  help="Parcela de todos os acidentes graves do ano nas rodovias federais.")
        c3.metric(f"Dos 20, já estavam entre os 20 em {ano - 1}",
                  f"{int(repetidos)} de {len(absoluto)}" if tem_anterior else "—")
        st.markdown(
            f"Só 20 dos {br(resumo['municipios_com_grave'])} municípios reúnem {br(parcela, 1)}% dos acidentes "
            "graves das rodovias federais."
            + (f" E **{int(repetidos)} deles já estavam nessa lista em {ano - 1}**: são quase sempre os "
               "mesmos." if tem_anterior else ""))

        # --- 1. Onde há mais acidentes graves ----------------------------------------
        st.subheader(f"1. Onde há mais acidentes graves em {ano}")
        absoluto["graves_txt"] = [br(v) for v in absoluto["graves"]]
        absoluto["mortos_txt"] = [br(v) for v in absoluto["mortos"]]
        absoluto["pop_txt"] = [br(v) for v in absoluto["populacao"]]
        st.altair_chart(barras(absoluto, "municipio", "graves", f"Acidentes graves em {ano}",
                               [("municipio", "Município"), ("graves_txt", "Acidentes graves"),
                                ("mortos_txt", "Mortos"), ("pop_txt", "População")],
                               rotulo_limite=420),
                        width="stretch")
        st.caption("Em número absoluto, lideram as capitais e as cidades grandes cortadas por BRs "
                   "movimentadas: mais tráfego, mais acidentes.")

        # --- 2. Pelo tamanho da cidade ----------------------------------------------
        st.subheader("2. E pelo tamanho da cidade? Acidentes graves por 100 mil habitantes")
        st.markdown("Contar só os acidentes favorece as cidades grandes. Dividindo pela população, "
                    "aparecem as **cidades pequenas atravessadas por uma rodovia federal**, onde poucos "
                    "acidentes já pesam muito para quem mora lá.")
        minimo = st.slider("Mostrar só municípios com pelo menos este número de acidentes graves no ano",
                           1, 50, 10,
                           help="Numa cidade muito pequena, um único acidente faz a taxa disparar. "
                                "O padrão do painel é 10, o mesmo do ranking oficial da tabela.")
        taxa = consultar(
            f"""SELECT nome || ' (' || uf || ')' AS municipio, graves, populacao, graves_por_100_mil
                FROM {SCHEMA}.mart_risco_municipio_ano
                WHERE ano = %s AND graves >= %s
                ORDER BY graves_por_100_mil DESC LIMIT 20""", (ano, minimo))
        taxa["rotulo"] = [f"{m} · {br(p)} hab." for m, p in zip(taxa["municipio"], taxa["populacao"])]
        taxa["graves_txt"] = [br(v) for v in taxa["graves"]]
        taxa["taxa_txt"] = [br(v, 1) for v in taxa["graves_por_100_mil"]]
        st.altair_chart(barras(taxa, "rotulo", "graves_por_100_mil",
                               f"Acidentes graves por 100 mil habitantes em {ano}",
                               [("municipio", "Município"), ("taxa_txt", "Por 100 mil habitantes"),
                                ("graves_txt", "Acidentes graves")], casas=1, rotulo_limite=420),
                        width="stretch")
        st.caption("A população aparece ao lado do nome. A de 2007 e 2023 é a do ano mais próximo: o "
                   "IBGE não publica estimativa para esses anos.")

        # --- 3. Eles se mantêm? -----------------------------------------------------
        st.subheader("3. Os mesmos municípios todo ano?")
        historico = consultar(
            f"""SELECT cod_municipio, ano, graves, posicao_graves, no_top_20
                FROM {SCHEMA}.mart_risco_municipio_ano
                WHERE cod_municipio = ANY(%s) AND ano = ANY(%s)""",
            (absoluto["cod_municipio"].tolist(), anos))
        grade = (pd.MultiIndex.from_product([absoluto["cod_municipio"], anos], names=["cod_municipio", "ano"])
                 .to_frame(index=False)
                 .merge(historico, on=["cod_municipio", "ano"], how="left")
                 .merge(absoluto[["cod_municipio", "municipio"]], on="cod_municipio"))
        grade["Situação"] = ["Entre os 20 com mais acidentes graves" if t is True else "Fora dos 20"
                             for t in grade["no_top_20"]]
        grade["graves_txt"] = [br(v) if pd.notna(v) else "0" for v in grade["graves"]]
        grade["posicao_txt"] = [f"{int(v)}º" if pd.notna(v) else "—" for v in grade["posicao_graves"]]
        celulas = alt.Chart(grade).mark_rect(cornerRadius=2, stroke="white", strokeWidth=2).encode(
            x=alt.X("ano:O", title=None, axis=alt.Axis(orient="top", labelAngle=0, labelColor=TEXTO,
                                                       ticks=False, domain=False, labelOverlap=True)),
            y=alt.Y("municipio:N", sort=absoluto["municipio"].tolist(), title=None, axis=eixo_y(420)),
            color=alt.Color("Situação:N", scale=alt.Scale(
                domain=["Entre os 20 com mais acidentes graves", "Fora dos 20"], range=[AZUL, "#ececec"]),
                legend=alt.Legend(title=None, orient="bottom", labelColor=TEXTO, labelLimit=400)),
            tooltip=[alt.Tooltip("municipio:N", title="Município"), alt.Tooltip("ano:O", title="Ano"),
                     alt.Tooltip("posicao_txt:N", title="Posição no país"),
                     alt.Tooltip("graves_txt:N", title="Acidentes graves")])
        st.altair_chart(celulas.properties(height=alt.Step(26)).configure_view(strokeWidth=0),
                        width="stretch")
        st.caption("Cada linha é um dos 20 municípios do gráfico 1, na mesma ordem. Cada quadrado azul é "
                   "um ano em que ele esteve entre os 20 com mais acidentes graves do país.")

        # --- 4. Por quê -------------------------------------------------------------
        if existe("mart_causa_lista_municipio_ano"):
            st.subheader("4. As causas mudam nesses municípios?")
            comp = consultar(
                f"""SELECT causa, pct_lista AS pct_pontos_negros, pct_demais AS pct_demais_trechos,
                           razao, pesa_mais
                    FROM {SCHEMA}.mart_causa_lista_municipio_ano WHERE ano = %s
                    ORDER BY graves_lista DESC, causa LIMIT 8""", (ano,))
            # Das 8, as duas que mais pesam a mais nesses municípios (regra pesa_mais, no dbt).
            destaque = comp[comp["pesa_mais"]].sort_values("razao", ascending=False).head(2)
            if not destaque.empty:
                st.markdown("Nesses municípios pesam mais: " + " e ".join(
                    f"**{r.causa.lower()}** ({br(r.razao, 1)} vezes o peso no resto do país)"
                    for r in destaque.itertuples()) + ".")
            st.altair_chart(comparacao(comp, "causa", "% dos acidentes graves",
                                       ("Os 20 municípios do gráfico 1", "Demais municípios")),
                            width="stretch")
            st.caption("As 8 causas mais frequentes nos 20 municípios, contra o peso delas no resto do "
                       "país. " + AVISO_CAUSA)

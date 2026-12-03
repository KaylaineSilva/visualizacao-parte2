import streamlit as st

from preparo import CORES_AREAS, TIPOS, carregar_eventos, cobertura_diaria
from visualizacoes.coodernadas_paralelas import ORDEM as ORDEM_EIXOS_Q4
from visualizacoes.painel_altair import construir

st.set_page_config(page_title="Acontece no ICMC", layout="wide")


@st.cache_data
def _carregar():
    df = carregar_eventos()
    cob = cobertura_diaria(df)
    areas = df["area"].value_counts().index.tolist()
    return df, cob, areas


df_todos, cob, areas = _carregar()

st.title("Acontece no ICMC: eventos e palestras")
st.subheader("Exploração interativa dos acontecimentos")

st.markdown("""
O **Acontece no ICMC** é um projeto de visualização de dados
que busca explorar a distribuição dos eventos e palestras
divulgados pelo ICMC-USP ao longo do tempo.

A análise utiliza dados extraídos de e-mails de divulgação
coletados entre **26 de abril de 2021 e 26 de outubro de 2026**,
permitindo investigar quais áreas temáticas concentram mais
acontecimentos, identificar padrões temporais e comparar
a programação de diferentes anos.

Explore os gráficos abaixo utilizando os filtros interativos.
""")

with st.sidebar:
    st.markdown("### Consultas dinâmicas")
    st.markdown("**Tipos de acontecimento**")
    tipos = [t for t, nome in TIPOS.items()
             if st.checkbox(nome, value=True, key=f"tipo_{t}")]

    st.divider()
    st.markdown("### Reconfiguração")
    criterio_ordem = st.selectbox(
        "Ordenação das áreas (Q1, Q3, Q4, Q5)",
        options=[
            "Maior volume total",
            "Alfabética (A–Z)",
            "Menor volume total",
            "Maior % de palestras",
        ],
        key="ordem_areas_painel",
    )
    ordem_eixos_q4 = st.multiselect(
        "Ordem dos eixos em Q4 (mín. 2)",
        options=ORDEM_EIXOS_Q4,
        default=ORDEM_EIXOS_Q4,
        key="ordem_eixos_q4",
    )
    layout_q5_label = st.selectbox(
        "Layout em Q5",
        options=[
            "Empilhado (base reta)",
            "Streamgraph (centralizado)",
            "Múltiplos pequenos",
        ],
        key="layout_q5",
    )
    area_base_q5 = st.selectbox(
        "Área na base / destaque em Q5",
        options=["Ordem padrão"] + list(CORES_AREAS.keys()),
        key="area_base_q5",
        help=(
            "No modo empilhado, apoia a área escolhida na linha de base reta "
            "(y = 0) para facilitar a leitura exata da sua evolução."
        ),
    )

    st.divider()
    st.markdown("### Re-codificação")
    metrica_painel = st.radio(
        "Métrica em Q2 e Q3",
        options=[
            "Contagem absoluta",
            "Média por mês coberto (normalizada)",
        ],
        key="metrica_painel",
        help=(
            "Divide a contagem pela fração de meses efetivamente cobertos na "
            "coleta, reduzindo o viés dos anos parciais (2021 e 2026)."
        ),
    )
    escala_q4_label = st.radio(
        "Escala dos indicadores em Q4",
        options=["Min-Max (0 a 1)", "Padronizada (Z-score)"],
        key="escala_q4",
        help=(
            "Min-Max projeta entre mínimo (0) e máximo (1). Z-score exibe o "
            "desvio-padrão em relação à média do recorte (linha tracejada = 0)."
        ),
    )
    eh_streamgraph = layout_q5_label == "Streamgraph (centralizado)"
    if eh_streamgraph:
        st.radio(
            "Métrica em Q5",
            options=["Contagem absoluta"],
            index=0,
            disabled=True,
            help=(
                "O Streamgraph utiliza contagem absoluta para exibir a variação "
                "simétrica do volume ao longo dos anos."
            ),
        )
        metrica_q5_label = "Contagem absoluta"
    else:
        metrica_q5_label = st.radio(
            "Métrica em Q5",
            options=["Participação (%)", "Contagem absoluta"],
            key="metrica_q5",
        )

    st.divider()
    st.caption("Dica: dê duplo clique sobre qualquer gráfico para limpar a "
               "seleção daquele gráfico.")

df = df_todos[df_todos["tipo"].isin(tipos)]
if df.empty:
    st.warning("Selecione pelo menos um tipo de acontecimento na barra lateral.")
    st.stop()

if len(ordem_eixos_q4) < 2:
    st.warning("Selecione pelo menos dois indicadores em Q4 na barra lateral.")
    st.stop()

if criterio_ordem == "Alfabética (A–Z)":
    areas_ordenadas = sorted(areas)
    ordem_q1_dinamica = False
elif criterio_ordem == "Menor volume total":
    areas_ordenadas = df["area"].value_counts(ascending=True).index.tolist()
    for a in areas:
        if a not in areas_ordenadas:
            areas_ordenadas.insert(0, a)
    ordem_q1_dinamica = False
elif criterio_ordem == "Maior % de palestras":
    taxa_palestras = (
        df.assign(eh_palestra=df["tipo"].str.lower().eq("palestra"))
        .groupby("area")["eh_palestra"]
        .mean()
        .sort_values(ascending=False)
    )
    areas_ordenadas = taxa_palestras.index.tolist()
    for a in areas:
        if a not in areas_ordenadas:
            areas_ordenadas.append(a)
    ordem_q1_dinamica = False
else:
    areas_ordenadas = areas
    ordem_q1_dinamica = True

mapa_layout_q5 = {
    "Empilhado (base reta)": "empilhado",
    "Streamgraph (centralizado)": "streamgraph",
    "Múltiplos pequenos": "pequenos_multiplos",
}

st.altair_chart(
    construir(
        df,
        cob,
        areas_ordenadas,
        normalizar=(metrica_painel != "Contagem absoluta"),
        modo_gran="auto",
        ordem_q1_dinamica=ordem_q1_dinamica,
        ordem_eixos_q4=ordem_eixos_q4,
        escala_q4="zscore" if "Z-score" in escala_q4_label else "minmax",
        metrica_q5="quantidade" if metrica_q5_label == "Contagem absoluta" else "participacao",
        layout_q5=mapa_layout_q5[layout_q5_label],
        area_base_q5=None if area_base_q5 == "Ordem padrão" else area_base_q5,
    ),
    theme=None,
    width="content",
)

import streamlit as st

from preparo import TIPOS, carregar_eventos, cobertura_diaria, periodo_coleta
from visualizacoes.painel_altair import construir

st.set_page_config(page_title="Acontece no ICMC", layout="wide")


@st.cache_data
def _carregar():
    df = carregar_eventos()
    cob = cobertura_diaria(df)
    areas = df["area"].value_counts().index.tolist()
    return df, cob, areas


df_todos, cob, areas = _carregar()
ini, fim = periodo_coleta(df_todos)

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

GRANULARIDADES = {
    "Automático (Ano → Mês → Dia)": "auto",
    "Ano": "ano",
    "Mês": "mes",
    "Dia": "dia",
}

with st.sidebar:
    st.markdown("### Consultas dinâmicas")
    rotulo_gran = st.radio(
        "Granularidade temporal (Q3)",
        options=list(GRANULARIDADES.keys()),
        index=0,
        help=("No modo automático, a escala de Q3 acompanha a largura do "
              "recorte em V0: Ano (> 2 anos), Mês (2 meses a 2 anos) e Dia "
              "(≤ 2 meses)."),
    )
    normalizar = st.toggle(
        "Média por mês coberto", value=True,
        help=(f"A coleta vai de {ini:%d/%m/%Y} a {fim:%d/%m/%Y}: 2021 e 2026 "
              "são anos parciais. Ligado, divide as contagens pelo número de "
              "meses efetivamente cobertos (nos modos Ano e Mês). No modo "
              "Dia, exibe a contagem diária real."),
    )
    st.markdown("**Tipos de acontecimento**")
    tipos = [t for t, nome in TIPOS.items()
             if st.checkbox(nome, value=True, key=f"tipo_{t}")]
    st.caption("Dica: dê duplo clique sobre qualquer gráfico para limpar a "
               "seleção daquele gráfico.")

df = df_todos[df_todos["tipo"].isin(tipos)]
if df.empty:
    st.warning("Selecione pelo menos um tipo de acontecimento na barra lateral.")
    st.stop()

st.altair_chart(
    construir(df, cob, areas, normalizar,
              modo_gran=GRANULARIDADES[rotulo_gran]),
    theme=None,
)

st.caption(
    "Em Q4, cada indicador é normalizado separadamente entre 0 e 1 (o hover "
    "apresenta os valores reais). Os anos de 2021 e 2026 possuem períodos de "
    "coleta parciais."
)

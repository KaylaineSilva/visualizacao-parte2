import streamlit as st

from preparo import TIPOS, carregar_eventos, cobertura_diaria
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
    st.caption("Dica: dê duplo clique sobre qualquer gráfico para limpar a "
               "seleção daquele gráfico.")

df = df_todos[df_todos["tipo"].isin(tipos)]
if df.empty:
    st.warning("Selecione pelo menos um tipo de acontecimento na barra lateral.")
    st.stop()

st.altair_chart(
    construir(df, cob, areas, normalizar=False, modo_gran="auto"),
    theme=None,
    width="content",
)

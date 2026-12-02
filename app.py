
import pandas as pd
import streamlit as st
from visualizacoes.painel_altair import construir

from visualizacoes.coodernadas_paralelas import grafico_coordenadas_paralelas
from visualizacoes.grafico_evolucao import grafico_evolucao

st.set_page_config(
    page_title="Acontece no ICMC",
    layout="wide",
    initial_sidebar_state="collapsed"
)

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

# Carregar os dados
df = pd.read_csv("dados/reais/eventos.csv")

df["data"] = pd.to_datetime(
    df["data"],
    errors="coerce",
    dayfirst=True
)

df = df.dropna(subset=["data", "area", "tipo"]).copy()

# Evitar contar repetidamente acontecimentos com o mesmo ID
df = df.drop_duplicates(subset=["id"])

df["ano"] = df["data"].dt.year
df["mes"] = df["data"].dt.month

areas = sorted(df["area"].unique().tolist())

# Cobertura provisória entre o primeiro e o último e-mail
datas_email = pd.to_datetime(
    df["email_data"],
    errors="coerce",
    dayfirst=True
).dropna()

if datas_email.empty:
    st.error("Não foi possível identificar o período de coleta.")
    st.stop()

dias = pd.date_range(
    start=datas_email.min().normalize(),
    end=datas_email.max().normalize(),
    freq="D"
)

cob_dias = pd.DataFrame({
    "ano": dias.year,
    "mes": dias.month,
    "cob": 1.0
})


painel = construir(
    df=df,
    cob_dias=cob_dias,
    areas=areas,
    normalizar=False,
    modo_gran="auto",
    modo_v0="brush"
)

st.altair_chart(painel, width="content")


# =====================================================
# NOVAS VISUALIZAÇÕES — SEGUNDA ENTREGA
# =====================================================

st.divider()

st.header("Análises complementares")

st.markdown("""
As visualizações a seguir permitem explorar a composição
dos acontecimentos por tipo e investigar mudanças nas
áreas temáticas ao longo dos anos.
""")

# Filtro compartilhado pelas novas visualizações
anos_disponiveis = sorted(
    df["ano"].dropna().astype(int).unique().tolist()
)

anos_selecionados = st.multiselect(
    "Selecione os anos para analisar:",
    options=anos_disponiveis,
    default=anos_disponiveis,
    key="filtro_novas_visualizacoes"
)

df_novas = df[
    df["ano"].isin(anos_selecionados)
].copy()

if df_novas.empty:
    st.info("Selecione pelo menos um ano.")

else:

        
    # Q4 — Coordenadas paralelas
    st.subheader(
        "Q4 — Perfil multidimensional das áreas temáticas"
    )

    st.markdown("""
    Compare as áreas temáticas considerando quantidade de
    acontecimentos, composição por tipo, meses ativos e
    concentração no segundo semestre.

    **Clique nas áreas da legenda para destacá-las.**
    """)

    anos_q4 = sorted(
        df_novas["ano"].dropna().astype(int).unique().tolist()
    )

    if anos_q4:
        ano_q4 = st.selectbox(
            "Selecione o ano para comparar os perfis:",
            options=anos_q4,
            index=anos_q4.index(2025) if 2025 in anos_q4 else len(anos_q4) - 1,
            key="ano_coordenadas"
        )

        df_q4 = df_novas[
            df_novas["ano"] == ano_q4
        ].copy()

        fig_q4 = grafico_coordenadas_paralelas(df_q4)

        st.altair_chart(
            fig_q4,
            width="stretch"
        )

        st.caption(
            "Cada indicador foi normalizado separadamente "
            "entre 0 e 1. O hover apresenta os valores reais."
        )
    else:
        st.info("Selecione pelo menos um ano.")


    # Q5 — Gráfico de áreas empilhadas
    st.subheader(
        "Q5 — Evolução da participação das áreas temáticas"
    )

    st.markdown("""
    Observe como a participação percentual de cada
    área temática mudou ao longo dos anos.
    """)

    if len(anos_selecionados) < 2:
        st.info(
            "Selecione pelo menos dois anos para comparar "
            "a evolução das áreas temáticas."
        )
    else:
        fig_q5 = grafico_evolucao(df_novas)

        st.altair_chart(
            fig_q5,
            width="stretch"
        )

    st.caption(
        "Os anos de 2021 e 2026 possuem períodos "
        "de coleta parciais."
    )
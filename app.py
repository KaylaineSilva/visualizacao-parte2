
import pandas as pd
import streamlit as st
from visualizacoes.painel_altair import construir

from visualizacoes.coodernadas_paralelas import (
    ORDEM as ORDEM_EIXOS_Q4,
    grafico_coordenadas_paralelas,
)
from visualizacoes.grafico_evolucao import grafico_evolucao
from preparo import CORES_AREAS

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
    "cob": 1.0 / dias.days_in_month
})

# Controles de Reconfiguração e Re-codificação para o painel principal
col_ord, col_enc = st.columns([1.2, 1.4])
with col_ord:
    criterio_ordem = st.selectbox(
        "Ordenação das áreas (reconfiguração):",
        options=[
            "Alfabética (A–Z)",
            "Maior volume total",
            "Menor volume total",
            "Maior % de palestras",
        ],
        key="ordem_areas_painel",
    )

with col_enc:
    metrica_painel = st.radio(
        "Codificação da métrica (re-codificação):",
        options=[
            "Contagem absoluta",
            "Média por mês coberto (normalizada)",
        ],
        horizontal=True,
        key="metrica_painel",
        help=(
            "A taxa normalizada divide a contagem pela fração de meses "
            "efetivamente cobertos na coleta, reduzindo o viés dos anos "
            "parciais (2021 e 2026)."
        ),
    )

if criterio_ordem == "Maior volume total":
    areas_ordenadas = df["area"].value_counts().index.tolist()
elif criterio_ordem == "Menor volume total":
    areas_ordenadas = df["area"].value_counts(ascending=True).index.tolist()
elif criterio_ordem == "Maior % de palestras":
    taxa_palestras = (
        df.assign(eh_palestra=df["tipo"].str.lower().eq("palestra"))
        .groupby("area")["eh_palestra"]
        .mean()
        .sort_values(ascending=False)
    )
    areas_ordenadas = taxa_palestras.index.tolist()
else:
    areas_ordenadas = areas

normalizar_painel = metrica_painel != "Contagem absoluta"

painel = construir(
    df=df,
    cob_dias=cob_dias,
    areas=areas_ordenadas,
    normalizar=normalizar_painel,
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
        col_q4_ano, col_q4_esc = st.columns([1, 1.5])
        with col_q4_ano:
            ano_q4 = st.selectbox(
                "Selecione o ano para comparar os perfis:",
                options=anos_q4,
                index=anos_q4.index(2025) if 2025 in anos_q4 else len(anos_q4) - 1,
                key="ano_coordenadas"
            )
        with col_q4_esc:
            escala_q4_label = st.radio(
                "Escala dos indicadores (re-codificação):",
                options=["Min-Max (0 a 1)", "Padronizada (Z-score)"],
                horizontal=True,
                key="escala_q4",
                help=(
                    "Min-Max projeta cada indicador entre o mínimo (0) e o "
                    "máximo (1) do ano. Z-score mostra o desvio em relação à "
                    "média do ICMC (linha tracejada em 0)."
                ),
            )

        ordem_eixos_q4 = st.multiselect(
            "Ordem dos eixos (reconfiguração — remova e readicione para reordenar):",
            options=ORDEM_EIXOS_Q4,
            default=ORDEM_EIXOS_Q4,
            key="ordem_eixos_q4",
        )

        if len(ordem_eixos_q4) < 2:
            st.warning("Selecione pelo menos dois indicadores para exibir as coordenadas paralelas.")
        else:
            df_q4 = df_novas[
                df_novas["ano"] == ano_q4
            ].copy()

            escala_q4 = "zscore" if "Z-score" in escala_q4_label else "minmax"
            fig_q4 = grafico_coordenadas_paralelas(
                df_q4,
                ordem_eixos=ordem_eixos_q4,
                escala=escala_q4,
            )

            st.altair_chart(
                fig_q4,
                width="stretch"
            )

            if escala_q4 == "zscore":
                st.caption(
                    "Cada indicador foi padronizado em desvios-padrão em relação "
                    "à média das áreas no ano (linha tracejada = 0). O hover apresenta os valores reais."
                )
            else:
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
    Observe como a participação percentual ou o volume absoluto de cada
    área temática mudou ao longo dos anos.
    """)

    if len(anos_selecionados) < 2:
        st.info(
            "Selecione pelo menos dois anos para comparar "
            "a evolução das áreas temáticas."
        )
    else:
        col_q5_met, col_q5_lay, col_q5_base = st.columns([1.2, 1.2, 1.4])
        with col_q5_met:
            metrica_q5_label = st.radio(
                "Métrica (re-codificação):",
                options=["Participação (%)", "Contagem absoluta"],
                horizontal=True,
                key="metrica_q5",
            )
        with col_q5_lay:
            layout_q5_label = st.selectbox(
                "Layout (reconfiguração):",
                options=[
                    "Empilhado (base reta)",
                    "Streamgraph (centralizado)",
                    "Múltiplos pequenos",
                ],
                key="layout_q5",
            )
        with col_q5_base:
            area_base_q5 = st.selectbox(
                "Área na base / destaque (reconfiguração):",
                options=["Ordem padrão"] + list(CORES_AREAS.keys()),
                key="area_base_q5",
                help=(
                    "No modo empilhado, coloca a área escolhida apoiada na "
                    "linha de base reta (y = 0), facilitando a leitura exata "
                    "da sua evolução."
                ),
            )

        mapa_layout = {
            "Empilhado (base reta)": "empilhado",
            "Streamgraph (centralizado)": "streamgraph",
            "Múltiplos pequenos": "pequenos_multiplos",
        }
        fig_q5 = grafico_evolucao(
            df_novas,
            metrica="quantidade" if metrica_q5_label == "Contagem absoluta" else "participacao",
            layout=mapa_layout[layout_q5_label],
            area_base=None if area_base_q5 == "Ordem padrão" else area_base_q5,
        )

        st.altair_chart(
            fig_q5,
            width="stretch"
        )

    st.caption(
        "Os anos de 2021 e 2026 possuem períodos "
        "de coleta parciais."
    )
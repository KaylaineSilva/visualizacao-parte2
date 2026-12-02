
import altair as alt
import pandas as pd

from preparo import CORES_AREAS


def construir_q5(
    dados: pd.DataFrame,
    calc_eixo: dict,
    esc_area: alt.Scale,
    anos: list[int],
    p_filt: str,
    c_x: str,
    l_filt: str,
    tempo_ativo: str,
    fora_area: str,
    clique_q5: alt.Parameter,
    hover_q5: alt.Parameter,
    largura: int = 760,
) -> alt.LayerChart:
    """Q5 — Evolução da participação das áreas temáticas com linking + brushing estilo Q2.

    - Quando há seleção temporal (V0, Q3 ou Q2), o histórico completo fica
      esmaecido ao fundo e a parcela selecionada permanece em destaque
      (usando barra empilhada quando o recorte abrange apenas 1 ano).
    - Seleções de área (Q1, Q3, Q4 ou Q5) destacam as áreas escolhidas e
      esmaecem as demais, mantendo o contexto de participação sobre 100%.
    """
    x_ano = alt.X(
        "ano:O",
        scale=alt.Scale(domain=anos),
        title="Ano",
        axis=alt.Axis(labelAngle=0),
    )
    y_part = alt.Y(
        "participacao:Q",
        stack="zero",
        title="Participação (%)",
        scale=alt.Scale(domain=[0, 1]),
        axis=alt.Axis(format=".0%"),
    )
    cor_com_leg = alt.Color(
        "area:N",
        title="Área temática",
        scale=esc_area,
        legend=alt.Legend(orient="bottom", columns=2, labelLimit=320),
    )
    cor_sem_leg = alt.Color("area:N", scale=esc_area, legend=None)

    op_fundo = alt.condition(
        f"({tempo_ativo}) && !({fora_area})",
        alt.value(0.20),
        alt.value(0.0),
    )
    op_frente = alt.condition(fora_area, alt.value(0.15), alt.value(0.95))

    tooltip_fundo = [
        alt.Tooltip("ano:O", title="Ano (período completo)"),
        alt.Tooltip("area:N", title="Área"),
        alt.Tooltip("n:Q", title="Acontecimentos"),
        alt.Tooltip("participacao:Q", title="Participação", format=".1%"),
    ]
    tooltip_frente = [
        alt.Tooltip("ano:O", title="Ano"),
        alt.Tooltip("area:N", title="Área"),
        alt.Tooltip("n:Q", title="Acontecimentos no recorte"),
        alt.Tooltip("participacao:Q", title="Participação no recorte", format=".1%"),
    ]

    q5_fundo = (
        alt.Chart(dados)
        .transform_filter("datum.k != 'grid'")
        .transform_aggregate(n="sum(n)", groupby=["ano", "area"])
        .transform_joinaggregate(total_ano="sum(n)", groupby=["ano"])
        .transform_filter("datum.total_ano > 0")
        .transform_calculate(participacao="datum.n / datum.total_ano")
        .mark_area()
        .encode(
            x=x_ano,
            y=y_part,
            color=cor_sem_leg,
            opacity=op_fundo,
            tooltip=tooltip_fundo,
        )
    )

    q5_frente_area = (
        alt.Chart()
        .mark_area()
        .encode(
            x=x_ano,
            y=y_part,
            color=cor_com_leg,
            opacity=op_frente,
            tooltip=tooltip_frente,
        )
        .add_params(clique_q5, hover_q5)
    )

    q5_frente_bar = (
        alt.Chart()
        .transform_filter("datum.n_anos == 1")
        .mark_bar(size=34)
        .encode(
            x=x_ano,
            y=y_part,
            color=cor_sem_leg,
            opacity=op_frente,
            tooltip=tooltip_frente,
        )
    )

    q5_frente = (
        alt.layer(q5_frente_area, q5_frente_bar, data=dados)
        .transform_calculate(**calc_eixo)
        .transform_filter(f"datum.k != 'grid' && {p_filt} && {c_x} && {l_filt}")
        .transform_aggregate(n="sum(n)", groupby=["ano", "area"])
        .transform_joinaggregate(total_ano="sum(n)", groupby=["ano"])
        .transform_filter("datum.total_ano > 0")
        .transform_calculate(participacao="datum.n / datum.total_ano")
        .transform_joinaggregate(n_anos="distinct(ano)")
    )

    return alt.layer(q5_fundo, q5_frente).properties(
        width=largura,
        height=320,
        title=(
            "Q5 · Evolução da participação das áreas temáticas "
            "(destaque = período selecionado · clique numa área p/ filtrar)"
        ),
    )


def grafico_evolucao(df):
    dados = df.copy()

    dados["data"] = pd.to_datetime(
        dados["data"],
        errors="coerce"
    )

    dados = dados.dropna(subset=["data", "area"])

    dados["ano"] = dados["data"].dt.year

    # Contagem por ano e área
    contagem = (
        dados.groupby(["ano", "area"])
        .size()
        .reset_index(name="quantidade")
    )

    # Incluir áreas sem acontecimentos em algum ano
    anos = sorted(contagem["ano"].unique())
    areas = list(CORES_AREAS.keys())

    indice = pd.MultiIndex.from_product(
        [anos, areas],
        names=["ano", "area"]
    )

    contagem = (
        contagem.set_index(["ano", "area"])
        .reindex(indice, fill_value=0)
        .reset_index()
    )

    # Participação da área no total daquele ano
    contagem["participacao"] = (
        contagem["quantidade"]
        / contagem.groupby("ano")["quantidade"].transform("sum")
    )

    fig = (
        alt.Chart(contagem)
        .mark_area(opacity=0.95)
        .encode(
            x=alt.X(
                "ano:O",
                title="Ano",
                axis=alt.Axis(labelAngle=0)
            ),

            y=alt.Y(
                "participacao:Q",
                stack="zero",
                title="Participação (%)",
                scale=alt.Scale(domain=[0, 1]),
                axis=alt.Axis(format=".0%")
            ),

            color=alt.Color(
                "area:N",
                title="Área temática",
                scale=alt.Scale(
                    domain=areas,
                    range=[
                        CORES_AREAS[area]
                        for area in areas
                    ]
                ),
                legend=alt.Legend(
                    orient="bottom",
                    columns=2,
                    labelLimit=320
                )
            ),

            tooltip=[
                alt.Tooltip("ano:O", title="Ano"),
                alt.Tooltip("area:N", title="Área"),
                alt.Tooltip(
                    "quantidade:Q",
                    title="Acontecimentos"
                ),
                alt.Tooltip(
                    "participacao:Q",
                    title="Participação",
                    format=".1%"
                )
            ]
        )
        .properties(
            height=480,
            title="Evolução das áreas temáticas"
        )
        .configure(
            background="#000000"
        )
        .configure_view(
            stroke=None
        )
        .configure_axis(
            labelColor="#FFFFFF",
            titleColor="#FFFFFF",
            gridColor="#303030"
        )
        .configure_legend(
            labelColor="#FFFFFF",
            titleColor="#FFFFFF"
        )
        .configure_title(
            color="#FFFFFF",
            fontSize=17
        )
    )

    return fig

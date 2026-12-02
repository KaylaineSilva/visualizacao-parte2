
import altair as alt
import pandas as pd

from preparo import CORES_AREAS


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

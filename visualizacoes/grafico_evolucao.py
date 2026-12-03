
import altair as alt
import pandas as pd

from preparo import CORES_AREAS


def grafico_evolucao(df, metrica="participacao", layout="empilhado", area_base=None):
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

    # Reconfiguração de baseline: coloca a área selecionada na base (ordem 0)
    ordem_areas = list(areas)
    if area_base in ordem_areas:
        ordem_areas.remove(area_base)
        ordem_areas.insert(0, area_base)
    mapa_ordem = {a: i for i, a in enumerate(ordem_areas)}
    contagem["ordem_empilhamento"] = contagem["area"].map(mapa_ordem)

    # Re-codificação de métrica: participação (%) vs contagem absoluta
    if metrica == "quantidade":
        campo_y = "quantidade:Q"
        titulo_y = "Acontecimentos"
        axis_y = alt.Axis(format=".0f")
        escala_y = alt.Scale(zero=True)
    else:
        campo_y = "participacao:Q"
        titulo_y = "Participação (%)"
        axis_y = alt.Axis(format=".0%")
        escala_y = (
            alt.Scale(domain=[0, 1])
            if layout == "empilhado"
            else alt.Scale(zero=True)
        )

    escala_cor = alt.Scale(
        domain=areas,
        range=[CORES_AREAS[area] for area in areas]
    )

    tooltips = [
        alt.Tooltip("ano:O", title="Ano"),
        alt.Tooltip("area:N", title="Área"),
        alt.Tooltip("quantidade:Q", title="Acontecimentos"),
        alt.Tooltip("participacao:Q", title="Participação", format=".1%")
    ]

    if layout == "pequenos_multiplos":
        base_facet = (
            alt.Chart(contagem)
            .encode(
                x=alt.X(
                    "ano:O",
                    title="Ano",
                    axis=alt.Axis(labelAngle=0)
                ),
                y=alt.Y(
                    campo_y,
                    title=titulo_y,
                    axis=axis_y,
                    scale=escala_y
                ),
                color=alt.Color(
                    "area:N",
                    scale=escala_cor,
                    legend=None
                ),
                tooltip=tooltips
            )
        )
        camada = (
            alt.layer(
                base_facet.mark_area(opacity=0.35),
                base_facet.mark_line(strokeWidth=2.5),
                base_facet.mark_circle(size=55)
            )
            .properties(width=280, height=160)
            .facet(
                facet=alt.Facet(
                    "area:N",
                    sort=ordem_areas,
                    title=None,
                    header=alt.Header(
                        labelColor="#FFFFFF",
                        labelFontSize=12,
                        labelLimit=260
                    )
                ),
                columns=3
            )
            .properties(title="Evolução das áreas temáticas (múltiplos pequenos)")
        )
        fig = camada
    else:
        stack_modo = "center" if layout == "streamgraph" else "zero"
        if layout == "streamgraph":
            axis_y = alt.Axis(labels=False, ticks=False)
            escala_y = alt.Scale()
        titulo_graf = (
            "Evolução das áreas temáticas (Streamgraph)"
            if layout == "streamgraph"
            else "Evolução das áreas temáticas"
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
                    campo_y,
                    stack=stack_modo,
                    title=titulo_y,
                    scale=escala_y,
                    axis=axis_y
                ),

                color=alt.Color(
                    "area:N",
                    title="Área temática",
                    scale=escala_cor,
                    legend=alt.Legend(
                        orient="bottom",
                        columns=2,
                        labelLimit=320
                    )
                ),

                order=alt.Order("ordem_empilhamento:Q", sort="ascending"),

                tooltip=tooltips
            )
            .properties(
                height=480,
                title=titulo_graf
            )
        )

    fig = (
        fig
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

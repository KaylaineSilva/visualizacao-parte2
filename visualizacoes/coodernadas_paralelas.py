
import altair as alt
import pandas as pd

from preparo import CORES_AREAS


INDICADORES = {
    "Total": "Total de acontecimentos",
    "% Palestras": "Percentual de palestras",
    "% Externos": "Percentual de eventos externos",
    "Meses ativos": "Quantidade de meses ativos",
    "% 2º semestre": "Percentual no segundo semestre"
}

ORDEM = list(INDICADORES.keys())


def grafico_coordenadas_paralelas(df):
    dados = df.copy()

    dados["data"] = pd.to_datetime(
        dados["data"],
        errors="coerce"
    )

    dados = dados.dropna(
        subset=["data", "area", "tipo"]
    ).copy()

    # Padronizar nomes dos tipos
    dados["tipo"] = (
        dados["tipo"]
        .astype(str)
        .str.strip()
        .str.lower()
        .replace({
            "eventos": "evento",
            "palestras": "palestra",
            "eventos externos": "evento_externo"
        })
    )

    dados["mes"] = dados["data"].dt.month
    dados["ano_mes"] = dados["data"].dt.to_period("M")

    # Calcular indicadores por área
    resumo = (
        dados.groupby("area")
        .agg(
            total=("tipo", "size"),

            palestras=(
                "tipo",
                lambda x: (x == "palestra").sum()
            ),

            externos=(
                "tipo",
                lambda x: (x == "evento_externo").sum()
            ),

            meses_ativos=("ano_mes", "nunique"),

            segundo_semestre=(
                "mes",
                lambda x: (x >= 7).sum()
            )
        )
        .reset_index()
    )

    resumo["% Palestras"] = (
        resumo["palestras"] / resumo["total"] * 100
    )

    resumo["% Externos"] = (
        resumo["externos"] / resumo["total"] * 100
    )

    resumo["% 2º semestre"] = (
        resumo["segundo_semestre"]
        / resumo["total"] * 100
    )

    resumo["Total"] = resumo["total"]
    resumo["Meses ativos"] = resumo["meses_ativos"]

    # Transformar as colunas em linhas
    longo = resumo.melt(
        id_vars="area",
        value_vars=ORDEM,
        var_name="indicador",
        value_name="valor"
    )

    # Normalização min-max, por indicador
    longo["normalizado"] = (
        longo.groupby("indicador")["valor"]
        .transform(
            lambda x: (
                (x - x.min()) / (x.max() - x.min())
                if x.max() > x.min()
                else pd.Series(
                    0.5, index=x.index
                )
            )
        )
    )

    # Valor original para o hover
    longo["valor_exibido"] = longo.apply(
        lambda linha: (
            f"{linha['valor']:.1f}%"
            if linha["indicador"].startswith("%")
            else f"{linha['valor']:.0f}"
        ),
        axis=1
    )

    # Seleção de áreas pela legenda
    selecao_area = alt.selection_point(
        fields=["area"],
        bind="legend",
        empty=True
    )

    base = alt.Chart(longo).encode(
        x=alt.X(
            "indicador:N",
            sort=ORDEM,
            title=None,
            axis=alt.Axis(
                labelAngle=0,
                labelFontSize=12,
                labelLimit=160
            )
        ),

        y=alt.Y(
            "normalizado:Q",
            title="Valor normalizado (0 a 1)",
            scale=alt.Scale(domain=[0, 1])
        ),

        color=alt.Color(
            "area:N",
            title="Área temática",
            scale=alt.Scale(
                domain=list(CORES_AREAS.keys()),
                range=list(CORES_AREAS.values())
            ),
            legend=alt.Legend(
                orient="bottom",
                columns=2,
                labelLimit=340
            )
        ),

        detail="area:N",

        opacity=alt.condition(
            selecao_area,
            alt.value(0.9),
            alt.value(0.08)
        ),

        tooltip=[
            alt.Tooltip(
                "area:N", title="Área temática"
            ),
            alt.Tooltip(
                "indicador:N", title="Indicador"
            ),
            alt.Tooltip(
                "valor_exibido:N", title="Valor real"
            ),
            alt.Tooltip(
                "normalizado:Q",
                title="Valor normalizado",
                format=".2f"
            )
        ]
    )

    linhas = base.mark_line(
        strokeWidth=2.5
    )

    pontos = base.mark_circle(
        size=110
    )

    fig = (
        alt.layer(linhas, pontos)
        .add_params(selecao_area)
        .properties(
            height=480,
            title="Perfil multidimensional das áreas temáticas"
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
            titleColor="#FFFFFF",
            titleFontSize=13
        )
        .configure_title(
            color="#FFFFFF",
            fontSize=17,
            anchor="start"
        )
    )

    return fig

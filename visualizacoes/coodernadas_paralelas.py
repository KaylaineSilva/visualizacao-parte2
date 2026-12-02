
import altair as alt
import pandas as pd

from preparo import CORES_AREAS, TIPOS


INDICADORES = {
    "Total": "Total de acontecimentos",
    "% Palestras": "Percentual de palestras",
    "% Externos": "Percentual de eventos externos",
    "Meses ativos": "Quantidade de meses ativos",
    "% 2º semestre": "Percentual no segundo semestre"
}

ORDEM = list(INDICADORES.keys())


def construir_q4(
    dados: pd.DataFrame,
    calc_eixo: dict,
    esc_area: alt.Scale,
    p_ev: str,
    c_x: str,
    l_filt: str,
    tempo_ativo: str,
    fora_area: str,
    clique_q4: alt.Parameter,
    hover_q4: alt.Parameter,
    largura: int = 760,
) -> alt.LayerChart:
    """Q4 — Coordenadas paralelas coordenadas com linking + brushing estilo Q2.

    - Quando há seleção temporal (V0, Q3 ou Q2), o perfil do período completo
      fica esmaecido ao fundo e os indicadores são recalculados em destaque
      para o recorte temporal selecionado.
    - Seleções de área (Q1, Q3, Q4 ou Q5) destacam as áreas escolhidas e
      esmaecem as demais, preservando a escala min-max entre todas as áreas.
    """
    tipo_palestra = TIPOS["palestra"]
    tipo_externo = TIPOS["evento_externo"]

    def _aplicar_pipeline(chart: alt.LayerChart, filtro: str) -> alt.LayerChart:
        return (
            chart.transform_calculate(**calc_eixo)
            .transform_filter(filtro)
            .transform_calculate(
                eh_palestra=f"datum.tipo == '{tipo_palestra}' ? 1 : 0",
                eh_externo=f"datum.tipo == '{tipo_externo}' ? 1 : 0",
                eh_sem2="datum.mes >= 7 ? 1 : 0",
            )
            .transform_aggregate(
                total="count()",
                palestras="sum(eh_palestra)",
                externos="sum(eh_externo)",
                meses_ativos="distinct(ym_str)",
                sem2="sum(eh_sem2)",
                groupby=["area"],
            )
            .transform_calculate(
                **{
                    "Total": "datum.total",
                    "% Palestras": (
                        "datum.total > 0 ? datum.palestras / datum.total * 100 : 0"
                    ),
                    "% Externos": (
                        "datum.total > 0 ? datum.externos / datum.total * 100 : 0"
                    ),
                    "Meses ativos": "datum.meses_ativos",
                    "% 2º semestre": (
                        "datum.total > 0 ? datum.sem2 / datum.total * 100 : 0"
                    ),
                }
            )
            .transform_fold(ORDEM, as_=["indicador", "valor"])
            .transform_joinaggregate(
                vmin="min(valor)",
                vmax="max(valor)",
                groupby=["indicador"],
            )
            .transform_calculate(
                normalizado=(
                    "datum.vmax > datum.vmin ? "
                    "(datum.valor - datum.vmin) / (datum.vmax - datum.vmin) : 0.5"
                ),
                valor_exibido=(
                    "substring(datum.indicador, 0, 1) == '%' ? "
                    "format(datum.valor, '.1f') + '%' : format(datum.valor, '.0f')"
                ),
            )
        )

    x_ind = alt.X(
        "indicador:N",
        sort=ORDEM,
        title=None,
        axis=alt.Axis(labelAngle=0, labelFontSize=12, labelLimit=160),
    )
    y_norm = alt.Y(
        "normalizado:Q",
        title="Valor normalizado (0 a 1)",
        scale=alt.Scale(domain=[0, 1]),
    )
    op_fundo_lin = alt.condition(
        f"({tempo_ativo}) && !({fora_area})",
        alt.value(0.18),
        alt.value(0.0),
    )
    op_fundo_pts = alt.condition(
        f"({tempo_ativo}) && !({fora_area})",
        alt.value(0.15),
        alt.value(0.0),
    )
    op_frente = alt.condition(fora_area, alt.value(0.10), alt.value(0.95))

    q4_fundo_linhas = alt.Chart().mark_line(strokeWidth=1.8).encode(
        x=x_ind,
        y=y_norm,
        color=alt.Color("area:N", scale=esc_area, legend=None),
        detail="area:N",
        opacity=op_fundo_lin,
    )
    q4_fundo_pts = alt.Chart().mark_circle(size=45).encode(
        x=x_ind,
        y=y_norm,
        color=alt.Color("area:N", scale=esc_area, legend=None),
        opacity=op_fundo_pts,
        tooltip=[
            alt.Tooltip("area:N", title="Área temática (período completo)"),
            alt.Tooltip("indicador:N", title="Indicador"),
            alt.Tooltip("valor_exibido:N", title="Valor real"),
            alt.Tooltip("normalizado:Q", title="Valor normalizado", format=".2f"),
        ],
    )
    q4_fundo = _aplicar_pipeline(
        alt.layer(q4_fundo_linhas, q4_fundo_pts, data=dados),
        "datum.k == 'ev'",
    )

    q4_frente_linhas = alt.Chart().mark_line(strokeWidth=2.6).encode(
        x=x_ind,
        y=y_norm,
        color=alt.Color(
            "area:N",
            title="Área temática",
            scale=esc_area,
            legend=alt.Legend(orient="bottom", columns=2, labelLimit=320),
        ),
        detail="area:N",
        opacity=op_frente,
    )
    q4_frente_pts = alt.Chart().mark_circle().encode(
        x=x_ind,
        y=y_norm,
        color=alt.Color("area:N", scale=esc_area, legend=None),
        size=alt.condition(clique_q4, alt.value(150), alt.value(80), empty=False),
        opacity=op_frente,
        tooltip=[
            alt.Tooltip("area:N", title="Área temática"),
            alt.Tooltip("indicador:N", title="Indicador"),
            alt.Tooltip("valor_exibido:N", title="Valor real (recorte)"),
            alt.Tooltip("normalizado:Q", title="Valor normalizado", format=".2f"),
        ],
    ).add_params(clique_q4, hover_q4)
    q4_frente = _aplicar_pipeline(
        alt.layer(q4_frente_linhas, q4_frente_pts, data=dados),
        f"datum.k == 'ev' && {p_ev} && {c_x} && {l_filt}",
    )

    return alt.layer(q4_fundo, q4_frente).properties(
        width=largura,
        height=320,
        title=(
            "Q4 · Perfil multidimensional das áreas temáticas "
            "(destaque = período selecionado · clique num ponto p/ filtrar área)"
        ),
    )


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

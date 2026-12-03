
import json

import altair as alt
import pandas as pd

from preparo import CORES_AREAS
from visualizacoes.coodernadas_paralelas import legenda_areas_interativa


def construir_q5(
    dados: pd.DataFrame,
    areas: list[str],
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
    largura: int = 1100,
) -> list[alt.Chart]:
    """Q5 — Evolução da participação das áreas temáticas com linking + brushing estilo Q2.

    - Calcula a participação anual (`y0`/`y1`) sobre todos os acontecimentos do
      ano com ordem fixa das áreas (`area_ord`) e imputação de zeros, garantindo
      que o destaque do período selecionado (`q5_frente`) coincida pixel a pixel
      com o histórico esmaecido ao fundo (`q5_fundo`), sem deslocamento vertical
      mesmo ao selecionar um único mês/dia ou áreas com 0 eventos.
    """
    areas_js = json.dumps(areas, ensure_ascii=False)

    x_ano = alt.X(
        "ano:O",
        scale=alt.Scale(domain=anos, padding=0.04),
        title="Ano",
        axis=alt.Axis(labelAngle=0),
    )
    y_ini = alt.Y(
        "y0:Q",
        title="Participação (%)",
        scale=alt.Scale(domain=[0, 1]),
        axis=alt.Axis(format=".0%"),
    )
    cor_sem_leg = alt.Color("area:N", scale=esc_area, legend=None)

    op_fundo = alt.condition(fora_area, alt.value(0.05), alt.value(0.20))
    op_frente = alt.condition(fora_area, alt.value(0.12), alt.value(0.95))

    tooltip_fundo = [
        alt.Tooltip("ano:O", title="Ano"),
        alt.Tooltip("area:N", title="Área"),
        alt.Tooltip("n:Q", title="Acontecimentos no ano"),
        alt.Tooltip("participacao:Q", title="Participação no ano", format=".1%"),
    ]
    tooltip_frente = [
        alt.Tooltip("ano:O", title="Ano"),
        alt.Tooltip("area:N", title="Área"),
        alt.Tooltip("n:Q", title="Acontecimentos no ano"),
        alt.Tooltip("participacao:Q", title="Participação no ano", format=".1%"),
        alt.Tooltip("n_sel_exib:Q", title="Acontecimentos no recorte"),
    ]

    q5_fundo = (
        alt.Chart(dados)
        .transform_filter(f"({tempo_ativo}) && datum.k == 'ev'")
        .transform_aggregate(n="sum(n)", groupby=["ano", "area"])
        .transform_impute(
            impute="n",
            key="area",
            keyvals=areas,
            groupby=["ano"],
            value=0,
        )
        .transform_joinaggregate(total_ano="sum(n)", groupby=["ano"])
        .transform_filter("datum.total_ano > 0")
        .transform_calculate(
            participacao="datum.n / datum.total_ano",
            area_ord=f"indexof({areas_js}, datum.area)",
        )
        .transform_stack(
            stack="participacao",
            groupby=["ano"],
            sort=[alt.SortField("area_ord", order="ascending")],
            as_=["y0", "y1"],
        )
        .mark_area()
        .encode(
            x=x_ano,
            y=y_ini,
            y2="y1:Q",
            color=cor_sem_leg,
            opacity=op_fundo,
            tooltip=tooltip_fundo,
        )
    )

    # Usa mark_area apenas quando há 2+ anos contíguos; caso contrário (1 ano ou
    # anos espaçados via Shift+clique em Q3), usa mark_rule sobre a mesma escala
    # point de X e com os MESMOS y0/y1 anuais do fundo.
    eh_contiguo = (
        "datum.n_anos >= 2 && (datum.ano_max - datum.ano_min + 1) == datum.n_anos"
    )
    q5_frente_area = (
        alt.Chart()
        .transform_filter(eh_contiguo)
        .mark_area()
        .encode(
            x=x_ano,
            y=y_ini,
            y2="y1:Q",
            color=cor_sem_leg,
            opacity=op_frente,
            tooltip=tooltip_frente,
        )
    )

    q5_frente_regua = (
        alt.Chart()
        .transform_filter(f"!({eh_contiguo}) && datum.n > 0")
        .mark_rule(strokeWidth=26)
        .encode(
            x=x_ano,
            y=y_ini,
            y2="y1:Q",
            color=cor_sem_leg,
            opacity=op_frente,
            tooltip=tooltip_frente,
        )
    )

    q5_frente = (
        alt.layer(q5_frente_area, q5_frente_regua, data=dados)
        .transform_calculate(**calc_eixo)
        .transform_filter("datum.k == 'ev'")
        .transform_calculate(
            em_recorte=f"({p_filt} && {c_x} && {l_filt}) ? 1 : 0"
        )
        .transform_aggregate(
            n="sum(n)",
            n_sel="sum(em_recorte)",
            groupby=["ano", "area"],
        )
        .transform_impute(
            impute="n",
            key="area",
            keyvals=areas,
            groupby=["ano"],
            value=0,
        )
        .transform_calculate(
            n_sel_exib="isValid(datum.n_sel) ? datum.n_sel : 0"
        )
        .transform_joinaggregate(
            total_ano="sum(n)",
            total_sel_ano="sum(n_sel_exib)",
            groupby=["ano"],
        )
        .transform_filter("datum.total_ano > 0")
        .transform_calculate(
            participacao="datum.n / datum.total_ano",
            area_ord=f"indexof({areas_js}, datum.area)",
        )
        .transform_stack(
            stack="participacao",
            groupby=["ano"],
            sort=[alt.SortField("area_ord", order="ascending")],
            as_=["y0", "y1"],
        )
        .transform_filter("datum.total_sel_ano > 0")
        .transform_joinaggregate(
            n_anos="distinct(ano)",
            ano_min="min(ano)",
            ano_max="max(ano)",
        )
    )

    grafico = alt.layer(q5_fundo, q5_frente).properties(
        width=largura,
        height=400,
        title=alt.Title(
            text="Q5 — Evolução da participação das áreas temáticas",
            fontSize=22,
            fontWeight="bold",
            color="#FFFFFF",
            frame="bounds",
            subtitle=[
                "Observe como a participação percentual de cada área temática mudou ao longo dos anos.",
                "Clique nas áreas da legenda abaixo para filtrar "
                "(Shift acumula · duplo clique na legenda limpa) · destaque = período selecionado.",
            ],
            subtitleFontSize=13,
            subtitleColor="#CCCCCC",
            subtitlePadding=8,
            subtitleLineHeight=20,
            offset=12,
        ),
    )

    legenda = legenda_areas_interativa(
        areas=areas,
        esc_area=esc_area,
        fora_area=fora_area,
        clique_leg=clique_q5,
        hover_leg=hover_q5,
        nome_view="legenda_q5",
        largura=largura,
    )

    nota = (
        alt.Chart(pd.DataFrame({"_i": [0]}))
        .mark_text(
            align="left",
            fontSize=12,
            color="#999999",
            text="Os anos de 2021 e 2026 possuem períodos de coleta parciais.",
        )
        .encode(x=alt.value(0), y=alt.value(10))
        .properties(width=largura, height=22)
    )

    return [grafico, legenda, nota]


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

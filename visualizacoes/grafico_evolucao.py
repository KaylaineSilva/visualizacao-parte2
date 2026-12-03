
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
    metrica: str = "participacao",
    layout: str = "empilhado",
    area_base: str | None = None,
) -> list[alt.Chart]:
    """Q5 — Evolução da participação das áreas temáticas com linking + brushing estilo Q2.

    - Suporta re-codificação de métrica (`participacao` % vs `quantidade` absoluta)
      e reconfiguração de layout (`empilhado`, `streamgraph`, `pequenos_multiplos`)
      e linha de base (`area_base`), preservando o linking + brushing com as demais visões.
    """
    ordem_areas = list(areas)
    if area_base in ordem_areas:
        ordem_areas.remove(area_base)
        ordem_areas.insert(0, area_base)
    areas_js = json.dumps(ordem_areas, ensure_ascii=False)

    # Streamgraph requer contagem absoluta para exibir a variação simétrica do volume
    metrica_efetiva = "quantidade" if layout == "streamgraph" else metrica
    campo_valor = "n" if metrica_efetiva == "quantidade" else "participacao"
    if metrica_efetiva == "quantidade":
        titulo_y = "Acontecimentos"
        axis_y = alt.Axis(format=".0f")
        escala_y = alt.Scale(zero=True)
    else:
        titulo_y = "Participação (%)"
        axis_y = alt.Axis(format=".0%")
        escala_y = (
            alt.Scale(domain=[0, 1])
            if layout == "empilhado"
            else alt.Scale(zero=True)
        )

    x_ano = alt.X(
        "ano:O",
        scale=alt.Scale(domain=anos, padding=0.04),
        title="Ano",
        axis=alt.Axis(labelAngle=0),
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

    eh_contiguo = (
        "datum.n_anos >= 2 && (datum.ano_max - datum.ano_min + 1) == datum.n_anos"
    )

    if layout == "pequenos_multiplos":
        y_pm = alt.Y(
            f"{campo_valor}:Q",
            title=titulo_y,
            scale=escala_y,
            axis=axis_y,
        )
        pm_fundo = (
            alt.Chart(name="q5_pm_fundo")
            .transform_filter(f"({tempo_ativo})")
            .mark_line(strokeWidth=2)
            .encode(
                x=x_ano,
                y=y_pm,
                color=cor_sem_leg,
                opacity=op_fundo,
                tooltip=tooltip_fundo,
            )
        )
        pm_linha = (
            alt.Chart(name="q5_pm_linha")
            .transform_filter("datum.total_sel_ano > 0")
            .mark_line(strokeWidth=2.5)
            .encode(
                x=x_ano,
                y=y_pm,
                color=cor_sem_leg,
                opacity=op_frente,
                tooltip=tooltip_frente,
            )
        )
        pm_pts = (
            alt.Chart(name="q5_pm_pts")
            .transform_filter("datum.total_sel_ano > 0")
            .mark_circle(size=55)
            .encode(
                x=x_ano,
                y=y_pm,
                color=cor_sem_leg,
                opacity=op_frente,
                tooltip=tooltip_frente,
            )
        )
        larg_facet = max(240, (largura - 90) // 3)
        grafico = (
            alt.layer(pm_fundo, pm_linha, pm_pts)
            .properties(width=larg_facet, height=160)
            .facet(
                data=dados,
                facet=alt.Facet(
                    "area:N",
                    sort=ordem_areas,
                    title=None,
                    header=alt.Header(
                        labelColor="#FFFFFF",
                        labelFontSize=12,
                        labelLimit=260,
                    ),
                ),
                columns=3,
            )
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
                keyvals=ordem_areas,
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
            .transform_calculate(participacao="datum.n / datum.total_ano")
            .properties(
                title=alt.Title(
                    text="Q5 — Evolução das áreas temáticas (múltiplos pequenos)",
                    fontSize=22,
                    fontWeight="bold",
                    color="#FFFFFF",
                    frame="bounds",
                    subtitle=[
                        "Observe como cada área temática evoluiu ao longo dos anos em painéis independentes.",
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
        )
    else:
        offset_stack = "center" if layout == "streamgraph" else "zero"
        interp_area = "monotone" if layout == "streamgraph" else "linear"
        if layout == "streamgraph":
            y_ini = alt.Y(
                "y0:Q",
                title="Volume (Streamgraph centralizado)",
                scale=alt.Scale(),
                axis=alt.Axis(labels=False, ticks=False),
            )
            titulo_q5 = "Q5 — Evolução do volume das áreas temáticas (Streamgraph)"
        else:
            y_ini = alt.Y(
                "y0:Q",
                title=titulo_y,
                scale=escala_y,
                axis=axis_y,
            )
            titulo_q5 = (
                "Q5 — Evolução do volume das áreas temáticas"
                if metrica_efetiva == "quantidade"
                else "Q5 — Evolução da participação das áreas temáticas"
            )

        q5_fundo = (
            alt.Chart(dados)
            .transform_filter(f"({tempo_ativo}) && datum.k == 'ev'")
            .transform_aggregate(n="sum(n)", groupby=["ano", "area"])
            .transform_impute(
                impute="n",
                key="area",
                keyvals=ordem_areas,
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
                stack=campo_valor,
                groupby=["ano"],
                offset=offset_stack,
                sort=[alt.SortField("area_ord", order="ascending")],
                as_=["y0", "y1"],
            )
            .mark_area(interpolate=interp_area)
            .encode(
                x=x_ano,
                y=y_ini,
                y2="y1:Q",
                color=cor_sem_leg,
                opacity=op_fundo,
                tooltip=tooltip_fundo,
            )
        )

        q5_frente_area = (
            alt.Chart()
            .transform_filter(eh_contiguo)
            .mark_area(interpolate=interp_area)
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
                keyvals=ordem_areas,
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
                stack=campo_valor,
                groupby=["ano"],
                offset=offset_stack,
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
                text=titulo_q5,
                fontSize=22,
                fontWeight="bold",
                color="#FFFFFF",
                frame="bounds",
                subtitle=[
                    "Observe como a participação percentual ou o volume absoluto de cada área temática mudou ao longo dos anos.",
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

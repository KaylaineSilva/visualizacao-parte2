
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


def legenda_areas_interativa(
    areas: list[str],
    esc_area: alt.Scale,
    fora_area: str,
    clique_leg: alt.Parameter,
    hover_leg: alt.Parameter,
    nome_view: str,
    largura: int = 1100,
) -> alt.LayerChart:
    """Legenda interativa de 2 colunas com clique/Shift+clique/duplo clique.

    Construída com marcas Altair em vez de `bind='legend'` para evitar
    conflitos globais de clique e duplo clique com os demais gráficos.
    """
    n_linhas = (len(areas) + 1) // 2
    altura = 26 + n_linhas * 22
    df_leg = pd.DataFrame({
        "leg_id": nome_view,
        "area": areas,
        "col": [i % 2 for i in range(len(areas))],
        "row": [i // 2 for i in range(len(areas))],
    })
    df_leg["x_dot"] = 8 + df_leg["col"] * 340
    df_leg["x_ini"] = df_leg["col"] * 340
    df_leg["x_fim"] = df_leg["col"] * 340 + 325
    df_leg["y_px"] = 28 + df_leg["row"] * 22
    df_leg["y_ini"] = df_leg["y_px"] - 10
    df_leg["y_fim"] = df_leg["y_px"] + 10

    x_scale = alt.Scale(domain=[0, largura])
    y_scale = alt.Scale(domain=[0, altura], reverse=True)
    op_item = alt.condition(fora_area, alt.value(0.25), alt.value(1.0))

    titulo_leg = (
        alt.Chart(pd.DataFrame({"_i": [0]}))
        .mark_text(
            align="left",
            baseline="middle",
            fontSize=13,
            fontWeight="bold",
            color="#FFFFFF",
            text="Área temática (clique para filtrar · Shift acumula · duplo clique limpa)",
        )
        .encode(x=alt.value(0), y=alt.value(8))
    )

    bolinhas = (
        alt.Chart()
        .mark_circle(size=90, cursor="pointer")
        .encode(
            x=alt.X("x_dot:Q", scale=x_scale, axis=None),
            y=alt.Y("y_px:Q", scale=y_scale, axis=None),
            color=alt.Color("area:N", scale=esc_area, legend=None),
            opacity=op_item,
        )
    )

    rotulos = (
        alt.Chart()
        .mark_text(
            align="left",
            baseline="middle",
            dx=10,
            fontSize=12,
            color="#FFFFFF",
            cursor="pointer",
        )
        .encode(
            x=alt.X("x_dot:Q", scale=x_scale, axis=None),
            y=alt.Y("y_px:Q", scale=y_scale, axis=None),
            text="area:N",
            opacity=op_item,
        )
    )

    hit_area = (
        alt.Chart(name=nome_view)
        .mark_rect(opacity=0.001, cursor="pointer")
        .encode(
            x=alt.X("x_ini:Q", scale=x_scale, axis=None),
            x2="x_fim:Q",
            y=alt.Y("y_ini:Q", scale=y_scale, axis=None),
            y2="y_fim:Q",
            tooltip=[
                alt.Tooltip(
                    "area:N",
                    title="Área (clique p/ filtrar · duplo clique limpa)",
                )
            ],
        )
        .add_params(clique_leg, hover_leg)
    )

    itens = alt.layer(bolinhas, rotulos, hit_area, data=df_leg)
    return alt.layer(titulo_leg, itens).properties(
        width=largura, height=altura
    )


def construir_q4(
    dados: pd.DataFrame,
    areas: list[str],
    calc_eixo: dict,
    esc_area: alt.Scale,
    p_ev: str,
    c_x: str,
    l_filt: str,
    tempo_ativo: str,
    fora_area: str,
    clique_q4: alt.Parameter,
    hover_q4: alt.Parameter,
    largura: int = 1100,
    ordem_eixos: list[str] | None = None,
    escala: str = "minmax",
) -> list[alt.Chart]:
    """Q4 — Coordenadas paralelas coordenadas com linking + brushing estilo Q2.

    - Inclui `datum.k == 'grid'` em todas as agregações para preservar as 7
      áreas mesmo quando alguma área tem 0 eventos no período selecionado.
    - Quando há seleção temporal (V0, Q3 ou Q2), o perfil do período completo
      fica esmaecido ao fundo e os indicadores são recalculados em destaque
      para o recorte temporal selecionado.
    - Seleções de área (Q1, Q3 ou legendas interativas de Q4/Q5) destacam as
      áreas escolhidas e esmaecem as demais, preservando a escala.
    - Suporta reordenação dos eixos (`ordem_eixos`) e alternância de escala
      (`minmax` [0, 1] ou `zscore` com linha de média em 0).
    """
    tipo_palestra = TIPOS["palestra"]
    tipo_externo = TIPOS["evento_externo"]

    eixos_ativos = [e for e in (ordem_eixos or ORDEM) if e in ORDEM]
    if len(eixos_ativos) < 2:
        eixos_ativos = ORDEM

    def _aplicar_pipeline(chart: alt.LayerChart, filtro: str) -> alt.LayerChart:
        pipe = (
            chart.transform_calculate(**calc_eixo)
            .transform_filter(filtro)
            .transform_calculate(
                eh_palestra=(
                    f"(datum.k == 'ev' && datum.tipo == '{tipo_palestra}') ? 1 : 0"
                ),
                eh_externo=(
                    f"(datum.k == 'ev' && datum.tipo == '{tipo_externo}') ? 1 : 0"
                ),
                eh_sem2="(datum.k == 'ev' && datum.mes >= 7) ? 1 : 0",
                ym_ev="datum.k == 'ev' ? datum.ym_str : '__grid__'",
            )
            # Estágio 1: agrega por (area, mês) para contar meses ativos reais
            # sem contar a linha sentinela 'grid' como mês ativo.
            .transform_aggregate(
                n="sum(n)",
                palestras="sum(eh_palestra)",
                externos="sum(eh_externo)",
                sem2="sum(eh_sem2)",
                groupby=["area", "ym_ev"],
            )
            .transform_calculate(mes_ativo="datum.n > 0 ? 1 : 0")
            # Estágio 2: consolida por área (todas as 7 áreas garantidas)
            .transform_aggregate(
                total="sum(n)",
                palestras="sum(palestras)",
                externos="sum(externos)",
                meses_ativos="sum(mes_ativo)",
                sem2="sum(sem2)",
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
            .transform_fold(eixos_ativos, as_=["indicador", "valor"])
        )

        if escala == "zscore":
            pipe = pipe.transform_joinaggregate(
                vmean="mean(valor)",
                vstdev="stdevp(valor)",
                groupby=["indicador"],
            ).transform_calculate(
                valor_escala=(
                    "datum.vstdev > 0 ? "
                    "(datum.valor - datum.vmean) / datum.vstdev : 0"
                ),
                valor_exibido=(
                    "substring(datum.indicador, 0, 1) == '%' ? "
                    "format(datum.valor, '.1f') + '%' : format(datum.valor, '.0f')"
                ),
            )
        else:
            pipe = pipe.transform_joinaggregate(
                vmin="min(valor)",
                vmax="max(valor)",
                groupby=["indicador"],
            ).transform_calculate(
                valor_escala=(
                    "datum.vmax > datum.vmin ? "
                    "(datum.valor - datum.vmin) / (datum.vmax - datum.vmin) : "
                    "(datum.vmax > 0 ? 0.5 : 0)"
                ),
                valor_exibido=(
                    "substring(datum.indicador, 0, 1) == '%' ? "
                    "format(datum.valor, '.1f') + '%' : format(datum.valor, '.0f')"
                ),
            )

        return pipe

    x_ind = alt.X(
        "indicador:N",
        scale=alt.Scale(domain=eixos_ativos),
        sort=eixos_ativos,
        title=None,
        axis=alt.Axis(labelAngle=0, labelFontSize=12, labelLimit=160),
    )
    if escala == "zscore":
        y_norm = alt.Y(
            "valor_escala:Q",
            title="Desvio em relação à média (z-score)",
            scale=alt.Scale(zero=True),
        )
        rotulo_escala = "Z-score"
        fmt_escala = "+.2f"
        texto_nota = (
            "Cada indicador foi padronizado em desvios-padrão em relação à "
            "média do recorte (linha tracejada = 0). O hover apresenta os valores reais."
        )
    else:
        y_norm = alt.Y(
            "valor_escala:Q",
            title="Valor normalizado (0 a 1)",
            scale=alt.Scale(domain=[0, 1]),
        )
        rotulo_escala = "Valor normalizado"
        fmt_escala = ".2f"
        texto_nota = (
            "Cada indicador foi normalizado separadamente entre 0 e 1. "
            "O hover apresenta os valores reais."
        )

    cor_sem_leg = alt.Color("area:N", scale=esc_area, legend=None)
    op_frente = alt.condition(fora_area, alt.value(0.08), alt.value(0.95))

    q4_frente_linhas = alt.Chart().mark_line(strokeWidth=2.5).encode(
        x=x_ind,
        y=y_norm,
        color=cor_sem_leg,
        detail="area:N",
        opacity=op_frente,
    )
    q4_frente_pts = alt.Chart().mark_circle(size=100).encode(
        x=x_ind,
        y=y_norm,
        color=cor_sem_leg,
        opacity=op_frente,
        tooltip=[
            alt.Tooltip("area:N", title="Área temática"),
            alt.Tooltip("indicador:N", title="Indicador"),
            alt.Tooltip("valor_exibido:N", title="Valor real (recorte)"),
            alt.Tooltip("valor_escala:Q", title=rotulo_escala, format=fmt_escala),
        ],
    )
    camadas_q4 = _aplicar_pipeline(
        alt.layer(q4_frente_linhas, q4_frente_pts, data=dados),
        f"datum.k == 'grid' || (datum.k == 'ev' && {p_ev} && {c_x} && {l_filt})",
    )
    if escala == "zscore":
        linha_media = (
            alt.Chart(pd.DataFrame({"y": [0.0]}))
            .mark_rule(color="#999999", strokeDash=[5, 4], strokeWidth=1.5)
            .encode(y=alt.Y("y:Q", title=None))
        )
        camadas_q4 = alt.layer(linha_media, camadas_q4)

    grafico = camadas_q4.properties(
        width=largura,
        height=400,
        title=alt.Title(
            text="Q4 — Perfil multidimensional das áreas temáticas",
            fontSize=22,
            fontWeight="bold",
            color="#FFFFFF",
            frame="bounds",
            subtitle=[
                "Compare as áreas temáticas considerando quantidade de acontecimentos, "
                "composição por tipo, meses ativos e concentração no segundo semestre.",
                "Clique nas áreas da legenda abaixo para destacá-las "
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
        clique_leg=clique_q4,
        hover_leg=hover_q4,
        nome_view="legenda_q4",
        largura=largura,
    )

    nota = (
        alt.Chart(pd.DataFrame({"_i": [0]}))
        .mark_text(
            align="left",
            fontSize=12,
            color="#999999",
            text=texto_nota,
        )
        .encode(x=alt.value(0), y=alt.value(10))
        .properties(width=largura, height=22)
    )

    return [grafico, legenda, nota]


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

"""
Painel interativo principal — Altair / Vega-Lite (coordenação no navegador).

Segue o mantra "Overview first, zoom and filter, then details on demand":

  - V0 (Visão geral): linha do tempo mensal contínua (2021–2026) com brush
       horizontal contínuo (arraste para selecionar; arraste o retângulo
       para panear; duplo clique limpa).
  - Q1 (Barras verticais por área): reordena dinamicamente as áreas e
       recalcula o limite superior do eixo Y conforme o período selecionado.
  - Q2 (Linhas mês × ano): cada ano é uma linha sobre Jan–Dez; áreas
       selecionadas em Q1/Q3/Q4/Q5 recalculam todas as linhas; seleções
       temporais (V0, Q3 ou Q2) destacam apenas a parcela selecionada e
       deixam o restante esmaecido (dimmed).
  - Q3 (Heatmap área × período): granularidade adaptativa
       (Ano -> Mes/AA -> DD/MM/AAAA); clique filtra área e período.
  - Q4 (Coordenadas paralelas): perfil multidimensional por área com
       linking + brushing estilo Q2 (recorte temporal em destaque sobre
       período completo esmaecido; seleção de área bidirecional).
  - Q5 (Evolução da participação das áreas): áreas empilhadas por ano com
       linking + brushing estilo Q2 (recorte temporal em destaque sobre
       histórico completo esmaecido; seleção de área bidirecional).
  - V4 (Detalhes sob demanda): lista os acontecimentos do recorte atual
       ao clicar em células de Q3.
"""

import altair as alt
import pandas as pd

from preparo import CORES_ANOS, CORES_AREAS, MESES, TIPOS
from visualizacoes.coodernadas_paralelas import construir_q4
from visualizacoes.grafico_evolucao import construir_q5

alt.data_transformers.disable_max_rows()

FUNDO = "#000000"
CINZA = "#3A3A3A"
LARG = 940
LARG_TOT = 1100

# Campo gravado pelo brush contínuo de V0 (x = ym_str:T).
BF = "ym_str"

MESES_JS = "[" + ",".join(f"'{m}'" for m in MESES) + "]"


def _em(param: str, campo: str, valor: str = None) -> str:
    valor = valor or f"datum.{campo}"
    return f"(!isValid({param}.{campo}) || indexof({param}.{campo}, {valor}) >= 0)"


def _ativo(param: str, campo: str) -> str:
    return f"isValid({param}.{campo})"


def _ms(serie: pd.Series) -> pd.Series:
    """Converte timestamps pandas para inteiros em milissegundos UTC."""
    return serie.astype("datetime64[ms]").astype("int64")


# ----------------------------------------------------------------------
# Dados (chaves primitivas pré-computadas; zero timeUnit / joinaggregate)
# ----------------------------------------------------------------------
def montar_dados(df: pd.DataFrame, cob_dias: pd.DataFrame,
                 areas: list) -> pd.DataFrame:
    d = df["data"]
    ym_ini = d.dt.to_period("M").dt.start_time
    ym_fim = (d.dt.to_period("M") + 1).dt.start_time

    ev = pd.DataFrame({
        "k": "ev",
        "idx": range(1, len(df) + 1),
        "ts": _ms(d),
        "ym_ini": _ms(ym_ini),
        "ym_fim": _ms(ym_fim),
        "ym_str": ym_ini.dt.strftime("%Y-%m-%d"),
        "ano": df["ano"].astype("int64"),
        "mes": df["mes"].astype("int64"),
        "area": df["area"],
        "tipo": df["tipo"].map(TIPOS).fillna(df["tipo"]),
        "titulo": df["titulo"],
        "n": 1,
        "cob": 0.0,
        "cob_ref": 0.0,
    })

    cob_ym = cob_dias.groupby(["ano", "mes"])["cob"].sum().reset_index()
    cob_ini = pd.to_datetime(
        cob_ym["ano"].astype(str) + "-" + cob_ym["mes"].astype(str) + "-01"
    )
    cob_fim = (cob_ini.dt.to_period("M") + 1).dt.start_time
    cob_ym["ym_ini"] = _ms(cob_ini)
    cob_ym["ym_fim"] = _ms(cob_fim)
    cob_ym["ym_str"] = cob_ini.dt.strftime("%Y-%m-%d")
    cob_ym["ts"] = cob_ym["ym_ini"]

    cob_rows = []
    for i, area in enumerate(areas):
        c = cob_ym.copy()
        c["area"] = area
        c["cob_ref"] = c["cob"] if i == 0 else 0.0
        cob_rows.append(c)
    cob = pd.concat(cob_rows, ignore_index=True).assign(
        k="cob", idx=None, tipo=None, titulo=None, n=0,
    )

    grid = pd.DataFrame({"area": areas}).assign(
        k="grid", idx=None, ts=None, ym_ini=None, ym_fim=None,
        ym_str=None, ano=None, mes=None, tipo=None, titulo=None,
        n=0, cob=0.0, cob_ref=0.0,
    )
    return pd.concat([ev, cob, grid], ignore_index=True)


# ----------------------------------------------------------------------
# Auxiliares visuais
# ----------------------------------------------------------------------
def _escala_areas(areas):
    return alt.Scale(domain=areas,
                     range=[CORES_AREAS.get(a, "#999") for a in areas])


def _eixo_meses():
    return alt.Axis(labelExpr=f"{MESES_JS}[datum.value - 1]", labelAngle=0,
                    title=None, labelColor="#DDD")


def _eixo_tempo_v0():
    """Rótulos mensais em português (ex.: Abr/21, Out/21) no eixo X de V0."""
    return alt.Axis(
        title="Período (mês/ano)",
        labelColor="#DDD",
        labelAngle=-25,
        labelOverlap="greedy",
        tickCount=14,
        labelExpr=(
            f"{MESES_JS}[utcmonth(datum.value)] + '/' + "
            "substring('' + utcyear(datum.value), 2)"
        ),
    )


def construir(
    df: pd.DataFrame,
    cob_dias: pd.DataFrame,
    areas: list,
    normalizar: bool,
    modo_gran: str = "auto",
    ordem_q1_dinamica: bool = True,
    ordem_eixos_q4: list[str] | None = None,
    escala_q4: str = "minmax",
    metrica_q5: str = "participacao",
    layout_q5: str = "empilhado",
    area_base_q5: str | None = None,
) -> alt.TopLevelMixin:
    dados = montar_dados(df, cob_dias, areas)

    # Parâmetros (seleções) compartilhados entre todas as visões
    brush = alt.selection_interval(name="brush", encodings=["x"])
    clique_area = alt.selection_point(name="clique_area", fields=["area"])
    clique_cel = alt.selection_point(name="clique_cel",
                                     fields=["area", "x_lbl"])
    clique_linha = alt.selection_point(name="clique_linha",
                                       fields=["ym_str"])
    clique_q4 = alt.selection_point(name="clique_q4", fields=["area"])
    clique_q5 = alt.selection_point(name="clique_q5", fields=["area"])

    hover_cel = alt.selection_point(name="hover_cel", fields=["area", "x_lbl"],
                                    on="pointerover", clear="pointerout")
    hover_area = alt.selection_point(name="hover_area", fields=["area"],
                                     on="pointerover", clear="pointerout")
    hover_q2 = alt.selection_point(name="hover_q2", fields=["mes"],
                                   on="pointerover", clear="pointerout")
    hover_q4 = alt.selection_point(name="hover_q4", fields=["area"],
                                   on="pointerover", clear="pointerout")
    hover_q5 = alt.selection_point(name="hover_q5", fields=["area"],
                                   on="pointerover", clear="pointerout")

    # Filtro temporal do brush contínuo de V0
    P_EV = (f"(!isValid(brush.{BF}) || "
            f"(datum.ts >= time(brush.{BF}[0]) && "
            f"datum.ts <= time(brush.{BF}[1])))")
    P_COB = (f"(!isValid(brush.{BF}) || "
             f"(datum.ym_fim > time(brush.{BF}[0]) && "
             f"datum.ym_ini < time(brush.{BF}[1])))")
    P = f"(datum.k == 'cob' ? {P_COB} : {P_EV})"
    SPAN_BRUSH = (f"(isValid(brush.{BF}) ? "
                  f"(time(brush.{BF}[1]) - time(brush.{BF}[0])) / 864e5 : 2015)")
    SPAN_Q2 = (
        "(isValid(clique_linha.ym_str) ? "
        "(length(clique_linha.ym_str) <= 1 ? 30 : "
        "length(clique_linha.ym_str) * 35) : 2015)"
    )
    SPAN = f"min({SPAN_BRUSH}, {SPAN_Q2})"

    # Granularidade adaptativa (Q3): responde ao brush de V0 e aos pontos de Q2
    # (1 mês em Q2 -> dia; 2 a 20 meses -> mês/ano; >20 meses -> ano)
    if modo_gran in ("ano", "mes", "dia"):
        gran = f"'{modo_gran}'"
    else:
        gran = f"({SPAN} > 730 ? 'ano' : ({SPAN} > 65 ? 'mes' : 'dia'))"

    A = _em("clique_area", "area")
    C_AREA = _em("clique_cel", "area")
    C_X = _em("clique_cel", "x_lbl")
    C = f"({C_AREA} && {C_X})"
    L = _em("clique_linha", "ym_str")
    Q4_AREA = _em("clique_q4", "area")
    Q5_AREA = _em("clique_q5", "area")

    FILT_AREA = f"({A} && {C_AREA} && {Q4_AREA} && {Q5_AREA})"
    AREA_ATIVA = (
        f"({_ativo('clique_area', 'area')} || "
        f"{_ativo('clique_cel', 'area')} || "
        f"{_ativo('clique_q4', 'area')} || "
        f"{_ativo('clique_q5', 'area')})"
    )
    FORA_AREA = f"({AREA_ATIVA} && !{FILT_AREA})"

    # Rótulos temporais com ano nas granularidades menores (Jun/25, 14/05/2021)
    MES_ANO = f"({MESES_JS}[datum.mes - 1] + '/' + substring('' + datum.ano, 2))"
    DIA_ANO = "utcFormat(toDate(datum.ts), '%d/%m/%Y')"
    calc_eixo = dict(
        x_lbl=(f"({gran} == 'ano' ? '' + datum.ano : "
               f"({gran} == 'mes' ? {MES_ANO} : {DIA_ANO}))"),
        x_ord=(f"({gran} == 'ano' ? datum.ano : "
               f"({gran} == 'mes' ? datum.ym_ini : datum.ts))"),
    )

    base = alt.Chart(dados).transform_calculate(**calc_eixo)
    eventos = base.transform_filter("datum.k == 'ev'")

    esc_area = _escala_areas(areas)
    anos = sorted(int(a) for a in df["ano"].unique())
    esc_ano = alt.Scale(domain=anos,
                        range=[CORES_ANOS.get(a, "#AAA") for a in anos])
    unidade = "média/mês coberto" if normalizar else "acontecimentos"
    fmt_val = ".1f" if normalizar else ".0f"

    if normalizar:
        expr_val_q3 = (
            f"({gran} == 'dia' ? datum.n : "
            "(datum.cob > 0 ? datum.n / datum.cob : 0))"
        )
        expr_val_q2 = "datum.cob > 0 ? datum.n / datum.cob : null"
    else:
        expr_val_q3 = "datum.n"
        expr_val_q2 = "datum.cob > 0 ? datum.n : null"

    # ==================================================================
    # V0 — Visão geral temporal (brush contínuo sobre eixo fixo)
    # ==================================================================
    d_min = (df["data"].min().to_period("M").start_time
             - pd.Timedelta(days=15)).strftime("%Y-%m-%d")
    d_max = ((df["data"].max().to_period("M") + 1).start_time
             + pd.Timedelta(days=15)).strftime("%Y-%m-%d")
    x_v0 = alt.X("ym_str:T", scale=alt.Scale(domain=[d_min, d_max]),
                 axis=_eixo_tempo_v0())

    v0_fundo = alt.Chart(dados).transform_filter(
        "datum.k == 'ev'"
    ).transform_aggregate(
        n="count()", groupby=["ym_str"]
    ).mark_bar(color=CINZA, size=11, clip=True).encode(
        x=x_v0,
        y=alt.Y("n:Q", title="Acontec./mês"),
        tooltip=[alt.Tooltip("ym_str:T", title="Mês", format="%b/%y"),
                 alt.Tooltip("n:Q", title="Total no mês")],
    ).add_params(brush)

    v0_frente = eventos.transform_filter(
        f"{FILT_AREA} && {C_X} && {L}"
    ).transform_aggregate(
        n="count()", groupby=["ym_str", "area"]
    ).mark_bar(size=11, clip=True).encode(
        x=x_v0,
        y=alt.Y("n:Q", stack="zero"),
        color=alt.Color("area:N", scale=esc_area, legend=None),
        tooltip=[alt.Tooltip("ym_str:T", title="Mês", format="%b/%y"),
                 alt.Tooltip("area:N", title="Área"),
                 alt.Tooltip("n:Q", title="Selecionados")],
    )

    overview = alt.layer(v0_fundo, v0_frente).properties(
        width=LARG_TOT, height=130,
        title=alt.Title(
            text="V0 — Visão geral temporal",
            fontSize=22,
            fontWeight="bold",
            color="#FFFFFF",
            frame="bounds",
            subtitle="Arraste para selecionar um período contínuo (arraste a "
                     "seleção para panear · duplo clique limpa)",
            subtitleFontSize=13,
            subtitleColor="#CCCCCC",
            subtitlePadding=6,
            offset=10,
        ))

    # ==================================================================
    # Q1 — Barras verticais de acontecimentos por área (reordena + reescala)
    # ==================================================================
    bar_realce = (
        "(isValid(hover_cel.area) && datum.area == hover_cel.area[0]) || "
        "(isValid(hover_q4.area) && datum.area == hover_q4.area[0]) || "
        "(isValid(hover_q5.area) && datum.area == hover_q5.area[0])"
    )
    x_q1 = alt.X(
        "area:N",
        sort=(
            alt.EncodingSortField(field="n", op="max", order="descending")
            if ordem_q1_dinamica
            else areas
        ),
        title="Área temática",
        axis=alt.Axis(labelAngle=-25, labelLimit=180),
    )

    q1_barras = alt.Chart(name="q1_barras").mark_bar(
        width=56, cornerRadiusTopLeft=3, cornerRadiusTopRight=3,
        cursor="pointer",
    ).encode(
        x=x_q1,
        y=alt.Y("n:Q", title="Acontecimentos"),
        color=alt.Color("area:N", scale=esc_area, legend=None),
        opacity=alt.condition(FORA_AREA, alt.value(0.25), alt.value(1)),
        stroke=alt.condition(bar_realce, alt.value("#FFFFFF"),
                             alt.value(None)),
        strokeWidth=alt.condition(bar_realce, alt.value(2.5), alt.value(0)),
        tooltip=[alt.Tooltip("area:N", title="Área"),
                 alt.Tooltip("n:Q", title="Acontecimentos no período")],
    ).add_params(clique_area, hover_area)

    q1_rotulos = alt.Chart().mark_text(
        align="center", dy=-6, baseline="bottom", color="#FFF", fontSize=11
    ).encode(x=x_q1, y="n:Q", text=alt.Text("n:Q", format=".0f"))

    q1 = alt.layer(q1_barras, q1_rotulos, data=dados).transform_calculate(
        **calc_eixo
    ).transform_filter(
        f"datum.k == 'grid' || (datum.k == 'ev' && {P_EV} && {C_X} && {L})"
    ).transform_aggregate(
        n="sum(n)", groupby=["area"]
    ).properties(
        width=LARG_TOT, height=260,
        title=alt.Title(
            text="Q1 — Acontecimentos por área",
            fontSize=22,
            fontWeight="bold",
            color="#FFFFFF",
            frame="bounds",
            subtitle=(
                "Clique numa barra para filtrar · reordena e reescala "
                "conforme o período selecionado"
                if ordem_q1_dinamica
                else "Clique numa barra para filtrar · ordem definida na barra "
                     "lateral · reescala conforme o período selecionado"
            ),
            subtitleFontSize=13,
            subtitleColor="#CCCCCC",
            subtitlePadding=6,
            offset=10,
        ))

    # ==================================================================
    # Q2 — Linhas de acontecimentos por mês (cada ano = 1 linha) + brushing
    # ==================================================================
    # - Todas as linhas são recalculadas considerando apenas as áreas
    #   selecionadas em Q1, Q3, Q4 e Q5.
    # - Quando há seleção temporal (V0, Q3 ou Q2), o trecho fora do recorte
    #   fica esmaecido (dimmed) e apenas a parcela selecionada permanece em
    #   destaque com marcadores.
    TEMPO_ATIVO = (f"(isValid(brush.{BF}) || {_ativo('clique_cel', 'x_lbl')} "
                   f"|| {_ativo('clique_linha', 'ym_str')})")
    x_mes = alt.X("mes:O", scale=alt.Scale(domain=list(range(1, 13))),
                  axis=_eixo_meses())

    q2_fundo_linhas = alt.Chart().mark_line(strokeWidth=1.8).encode(
        x=x_mes, y=alt.Y("valor:Q", title=unidade),
        color=alt.Color("ano:N", scale=esc_ano, title="Ano",
                        legend=alt.Legend(orient="top", direction="horizontal")),
        opacity=alt.condition(TEMPO_ATIVO, alt.value(0.18), alt.value(0.95)),
    )
    q2_fundo_pts = alt.Chart().mark_circle(size=35).encode(
        x=x_mes, y="valor:Q",
        color=alt.Color("ano:N", scale=esc_ano, legend=None),
        opacity=alt.condition(TEMPO_ATIVO, alt.value(0.15), alt.value(0.85)),
    )
    q2_fundo = alt.layer(
        q2_fundo_linhas, q2_fundo_pts, data=dados
    ).transform_filter(
        f"datum.k != 'grid' && (datum.k == 'cob' || {FILT_AREA})"
    ).transform_aggregate(
        n="sum(n)", cob="sum(cob_ref)", groupby=["ano", "mes", "ym_str"]
    ).transform_calculate(valor=expr_val_q2)

    q2_frente_linhas = alt.Chart().mark_line(strokeWidth=2.8).encode(
        x=x_mes, y=alt.Y("valor:Q", title=unidade),
        color=alt.Color("ano:N", scale=esc_ano, legend=None),
        opacity=alt.value(1),
    )
    q2_frente_pts = alt.Chart().mark_circle().encode(
        x=x_mes, y="valor:Q",
        color=alt.Color("ano:N", scale=esc_ano, legend=None),
        size=alt.condition(clique_linha, alt.value(150), alt.value(55),
                           empty=False),
        opacity=alt.value(1),
    )
    q2_frente = alt.layer(
        q2_frente_linhas, q2_frente_pts, data=dados
    ).transform_calculate(**calc_eixo).transform_filter(
        f"datum.k != 'grid' && {P} && {C_X} && {L} && "
        f"(datum.k == 'cob' || {FILT_AREA})"
    ).transform_aggregate(
        n="sum(n)", cob="sum(cob_ref)", groupby=["ano", "mes", "ym_str"]
    ).transform_calculate(valor=expr_val_q2)

    # Camada interativa sobre todos os pontos de Q2 para permitir clique e
    # Shift+clique em múltiplos meses mesmo com pontos esmaecidos ao fundo.
    q2_hit_pts = alt.Chart(dados).transform_filter(
        f"datum.k != 'grid' && (datum.k == 'cob' || {FILT_AREA})"
    ).transform_aggregate(
        n="sum(n)", cob="sum(cob_ref)", groupby=["ano", "mes", "ym_str"]
    ).transform_calculate(valor=expr_val_q2).mark_circle(
        size=180, opacity=0.001, cursor="pointer"
    ).encode(
        x=x_mes, y="valor:Q",
        tooltip=[alt.Tooltip("ano:N", title="Ano"),
                 alt.Tooltip("mes:O", title="Mês"),
                 alt.Tooltip("valor:Q", title=unidade, format=fmt_val),
                 alt.Tooltip("n:Q", title="Acontecimentos (áreas selecionadas)")],
    ).add_params(clique_linha, hover_q2)

    q2 = alt.layer(q2_fundo, q2_frente, q2_hit_pts).properties(
        width=LARG_TOT, height=230,
        title=alt.Title(
            text="Q2 — Acontecimentos por mês e ano",
            fontSize=22,
            fontWeight="bold",
            color="#FFFFFF",
            frame="bounds",
            subtitle="Clique num ponto para filtrar mês (Shift acumula) · "
                     "destaque = período selecionado · áreas de Q1/Q3/Q4/Q5 "
                     "recalculam todas as linhas",
            subtitleFontSize=13,
            subtitleColor="#CCCCCC",
            subtitlePadding=6,
            offset=10,
        ))

    # ==================================================================
    # Q3 — Heatmap Área × Período (granularidade adaptativa)
    # ==================================================================
    x_ord_sort = alt.EncodingSortField(field="x_ord", op="min",
                                       order="ascending")
    x_adapt = alt.X("x_lbl:O", sort=x_ord_sort, title=None,
                    axis=alt.Axis(labelAngle=0, labelOverlap="greedy",
                                  labelColor="#DDD"))
    fora_q3 = (f"{FORA_AREA} || "
               f"({_ativo('clique_cel', 'area')} && !{C})")
    realce_q3 = (
        "(isValid(hover_area.area) && datum.area == hover_area.area[0]) || "
        "(isValid(hover_q4.area) && datum.area == hover_q4.area[0]) || "
        "(isValid(hover_q5.area) && datum.area == hover_q5.area[0]) || "
        f"({gran} == 'mes' && isValid(hover_q2.mes) && "
        "datum.mes_min == hover_q2.mes[0])"
    )
    y_q3 = alt.Y("area:N", sort=areas, title=None,
                 scale=alt.Scale(domain=areas),
                 axis=alt.Axis(labelLimit=260))

    celulas = alt.Chart().mark_rect(cornerRadius=3, height=33).encode(
        x=x_adapt, y=y_q3,
        color=alt.Color("valor:Q", title=unidade, legend=None,
                        scale=alt.Scale(range=["#1A1426", "#35274D",
                                               "#533B78", "#7252A3",
                                               "#916EC7"])),
        opacity=alt.condition(fora_q3, alt.value(0.2), alt.value(1)),
        stroke=alt.condition(realce_q3, alt.value("#FFFFFF"),
                             alt.value(None)),
        strokeWidth=alt.condition(realce_q3, alt.value(2.5), alt.value(0)),
        tooltip=[alt.Tooltip("area:N", title="Área"),
                 alt.Tooltip("x_lbl:O", title="Período"),
                 alt.Tooltip("valor:Q", title=unidade, format=fmt_val),
                 alt.Tooltip("n:Q", title="Acontecimentos")],
    ).add_params(clique_cel, hover_cel)
    texto_cel = alt.Chart().mark_text(
        fontSize=11, fontWeight="bold", baseline="middle"
    ).encode(
        x=x_adapt, y=y_q3,
        text=alt.Text("rotulo_val:N"),
        color=alt.condition(fora_q3, alt.value("#666666"),
                            alt.value("#FFFFFF")))

    q3 = alt.layer(celulas, texto_cel, data=dados).transform_calculate(
        **calc_eixo
    ).transform_filter(
        f"datum.k != 'grid' && {P} && {L} && "
        f"(datum.k == 'ev' || {gran} != 'dia')"
    ).transform_aggregate(
        n="sum(n)", cob="sum(cob)", x_ord="min(x_ord)", mes_min="min(mes)",
        groupby=["area", "x_lbl"]
    ).transform_calculate(
        valor=expr_val_q3,
        rotulo_val=(
            f"({gran} == 'dia' || {'false' if normalizar else 'true'} ? "
            "format(datum.valor, '.0f') : format(datum.valor, '.1f'))"
        ),
    ).properties(
        width=LARG, height=260,
        title=alt.Title(
            text="Q3 — Área × período",
            fontSize=22,
            fontWeight="bold",
            color="#FFFFFF",
            frame="bounds",
            subtitle="Clique numa célula para filtrar área e período · "
                     "Shift acumula",
            subtitleFontSize=13,
            subtitleColor="#CCCCCC",
            subtitlePadding=6,
            offset=10,
        ))

    # ==================================================================
    # Q4 — Perfil multidimensional das áreas (coordenadas paralelas)
    # ==================================================================
    q4 = construir_q4(
        dados=dados,
        areas=areas,
        calc_eixo=calc_eixo,
        esc_area=esc_area,
        p_ev=P_EV,
        c_x=C_X,
        l_filt=L,
        tempo_ativo=TEMPO_ATIVO,
        fora_area=FORA_AREA,
        clique_q4=clique_q4,
        hover_q4=hover_q4,
        largura=LARG_TOT,
        ordem_eixos=ordem_eixos_q4,
        escala=escala_q4,
    )

    # ==================================================================
    # Q5 — Evolução da participação das áreas temáticas
    # ==================================================================
    q5 = construir_q5(
        dados=dados,
        areas=areas,
        calc_eixo=calc_eixo,
        esc_area=esc_area,
        anos=anos,
        p_filt=P,
        c_x=C_X,
        l_filt=L,
        tempo_ativo=TEMPO_ATIVO,
        fora_area=FORA_AREA,
        clique_q5=clique_q5,
        hover_q5=hover_q5,
        largura=LARG_TOT,
        metrica=metrica_q5,
        layout=layout_q5,
        area_base=area_base_q5,
    )

    # ==================================================================
    # V4 — Detalhes sob demanda (totalmente oculto até clicar em Q3)
    # ==================================================================
    N_LINHAS = 20
    CEL_ATIVO = f"({_ativo('clique_cel', 'area')} && {_ativo('clique_cel', 'x_lbl')})"
    det_filt = f"{CEL_ATIVO} && datum.k == 'ev' && {P_EV} && {FILT_AREA} && {C_X} && {L}"

    titulo_v4 = alt.Chart(pd.DataFrame({"_i": [0]})).transform_filter(
        CEL_ATIVO
    ).mark_text(
        align="left", fontSize=14, fontWeight="bold", color="#FFFFFF",
        text="Q3' · Detalhes sob demanda",
    ).encode(x=alt.value(0), y=alt.value(8))

    contagem_v4 = base.transform_filter(det_filt).transform_aggregate(
        total="count()"
    ).transform_calculate(
        txt=f"datum.total + ' acontecimentos nas células selecionadas' + "
            f"(datum.total > {N_LINHAS} ? ' (mostrando os {N_LINHAS} "
            f"primeiros)' : '')"
    ).mark_text(align="left", fontSize=13, fontWeight="bold",
                color="#CDB4DB").encode(
        x=alt.value(0), y=alt.value(28), text="txt:N")

    cabecalho_v4 = alt.layer(titulo_v4, contagem_v4).properties(
        width=LARG_TOT, height=38)

    y_rn = alt.Y("rn:O", axis=None)
    col = dict(align="left", fontSize=11, baseline="middle")
    c_data = alt.Chart().mark_text(color="#FFF", **col).encode(
        x=alt.value(0), y=y_rn, text="data_br:N")
    c_tipo = alt.Chart().mark_text(color="#AAA", **col).encode(
        x=alt.value(80), y=y_rn, text="tipo:N")
    c_area = alt.Chart().mark_text(**col).encode(
        x=alt.value(180), y=y_rn, text="area:N",
        color=alt.Color("area:N", scale=esc_area, legend=None))
    c_tit = alt.Chart().mark_text(color="#FFF", **col).encode(
        x=alt.value(450), y=y_rn, text="rotulo:N")
    tabela = alt.layer(
        c_data, c_tipo, c_area, c_tit, data=dados
    ).transform_calculate(
        **calc_eixo
    ).transform_filter(det_filt).transform_window(
        rn="row_number()", sort=[alt.SortField("idx")]
    ).transform_filter(f"datum.rn <= {N_LINHAS}").transform_aggregate(
        ts="min(ts)", tipo="min(tipo)", area="min(area)", titulo="min(titulo)",
        groupby=["rn"]
    ).transform_calculate(
        rotulo="length(datum.titulo) > 95 ? substring(datum.titulo, 0, 95)"
               " + '…' : datum.titulo",
        data_br="utcFormat(toDate(datum.ts), '%d/%m/%Y')"
    ).properties(width=LARG_TOT, height=alt.Step(20))
    v4 = alt.vconcat(cabecalho_v4, tabela, spacing=4)

    painel = alt.concat(
        overview,
        q1,
        q2,
        q3,
        v4,
        *q4,
        *q5,
        columns=1,
        spacing=18,
        align="none",
    ).resolve_scale(
        color="independent", opacity="independent", shape="independent"
    ).resolve_legend(color="independent")

    return painel.configure(background=FUNDO).configure_view(
        stroke=None).configure_axis(
        labelColor="#DDD", titleColor="#DDD", gridColor="#222",
        domainColor="#555", tickColor="#555").configure_title(
        color="#FFF", fontSize=22, anchor="start", frame="bounds").configure_legend(
        labelColor="#DDD", titleColor="#DDD")

"""
Painel interativo principal — Altair / Vega-Lite (coordenação no navegador).

Segue o mantra "Overview first, zoom and filter, then details on demand":

  - V0 (Visão geral): linha do tempo mensal contínua (2021–2026), suportando:
      * modo_v0="brush"  : seleção de intervalo contínuo por arraste (usado na
                           Opção A com pílulas de anos e no modo arrastar da Opção B);
      * modo_v0="clique" : seleção espaçada de meses quaisquer por clique /
                           Shift + clique (usado no modo clicar da Opção B).
  - Granularidade adaptativa (Ano -> Mês -> Dia) nas visões linkadas:
      * > 2 anos       -> Ano
      * 2 meses–2 anos -> Mês
      * ≤ 2 meses      -> Dia (marcadores individuais sem label em V0′)
  - Drill-down cíclico V3 -> V2: ao clicar células em V3 (inclusive em
    períodos não sequenciais, como 2021 e 2023), V3 mantém o contexto e V2
    desce um nível de granularidade sobrepondo os períodos selecionados:
      * V3 em Ano -> V2 em Mês (Jan–Dez), uma curva colorida por ano selecionado;
      * V3 em Mês -> V2 em Dia do mês (1–31), uma curva por mês selecionado;
      * V3 em Dia -> V2 filtra apenas os dias selecionados.
"""

import altair as alt
import pandas as pd

from preparo import CORES_AREAS, MESES, TIPOS

alt.data_transformers.disable_max_rows()

FUNDO = "#000000"
CINZA = "#3A3A3A"
LARG = 850      # largura das visões principais (px)
LARG_BAR = 260  # largura das barras laterais
LARG_TOT = LARG + LARG_BAR + 40

# Paleta pastel para séries sobrepostas em V2 (anos ou meses)
PALETA_SERIES = [
    "#CDB4DB", "#4BD2D4", "#FFCAD4", "#E9C46A", "#7F9CF5", "#B9DDAA",
    "#FF9E80", "#B388FF", "#80CBC4", "#FFE5B4", "#F48FB1", "#A9C5F5",
]

# Campo gravado pelo brush/clique de V0 (x = ym_ini:T).
BF = "ym_ini"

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
    ym_bar_fim = ym_fim - pd.Timedelta(days=2)
    yw_ini = d - pd.to_timedelta(d.dt.weekday, unit="D")
    yw_fim = yw_ini + pd.Timedelta(days=7)

    ev = pd.DataFrame({
        "k": "ev",
        "idx": range(1, len(df) + 1),
        "ts": _ms(d),
        "ym_ini": _ms(ym_ini),
        "ym_fim": _ms(ym_fim),
        "ym_bar_fim": _ms(ym_bar_fim),
        "yw_ini": _ms(yw_ini),
        "yw_fim": _ms(yw_fim),
        "ano": df["ano"].astype("int64"),
        "mes": df["mes"].astype("int64"),
        "dia": d.dt.day.astype("int64"),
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
    cob_ym["ym_bar_fim"] = _ms(cob_fim - pd.Timedelta(days=2))
    cob_ym["ts"] = cob_ym["ym_ini"]

    cob_rows = []
    for i, area in enumerate(areas):
        c = cob_ym.copy()
        c["area"] = area
        c["cob_ref"] = c["cob"] if i == 0 else 0.0
        cob_rows.append(c)
    cob = pd.concat(cob_rows, ignore_index=True).assign(
        k="cob", idx=None, yw_ini=None, yw_fim=None, dia=None,
        tipo=None, titulo=None, n=0,
    )

    grid = pd.DataFrame({"area": areas}).assign(
        k="grid", idx=None, ts=None, ym_ini=None, ym_fim=None,
        ym_bar_fim=None, yw_ini=None, yw_fim=None, ano=None, mes=None,
        dia=None, tipo=None, titulo=None, n=0, cob=0.0, cob_ref=0.0,
    )
    return pd.concat([ev, cob, grid], ignore_index=True)


# ----------------------------------------------------------------------
# Auxiliares visuais
# ----------------------------------------------------------------------
def _escala_areas(areas):
    return alt.Scale(domain=areas,
                     range=[CORES_AREAS.get(a, "#999") for a in areas])


def _eixo_tempo_adaptativo():
    """Formatação multi-escala UTC sem repetição:
    - Jan 1         -> ano ('2024')
    - Dia 1 do mês  -> mês/ano ('Apr 2024')
    - Outros dias   -> dia/mês ('26/04')
    - Sub-dia (≠0h) -> oculto ('') para nunca repetir dias no eixo
    """
    return alt.Axis(
        title=None,
        labelColor="#CCC",
        labelExpr=(
            "utchours(datum.value) != 0 ? '' : "
            "(utcdate(datum.value) != 1 ? utcFormat(datum.value, '%d/%m') : "
            "(utcmonth(datum.value) != 0 ? utcFormat(datum.value, '%b %Y') : "
            "utcFormat(datum.value, '%Y')))"
        ),
    )


def construir(df: pd.DataFrame, cob_dias: pd.DataFrame, areas: list,
              normalizar: bool, modo_gran: str = "auto",
              modo_v0: str = "brush",
              anos_ativos: list[int] | None = None) -> alt.TopLevelMixin:
    dados = montar_dados(df, cob_dias, areas)

    # Parâmetros (seleções) criados por chamada para evitar colisão entre modos
    brush = alt.selection_interval(name="brush", encodings=["x"])
    clique_v0 = alt.selection_point(name="clique_v0", fields=[BF])
    clique_area = alt.selection_point(name="clique_area", fields=["area"])
    clique_cel = alt.selection_point(name="clique_cel",
                                     fields=["area", "x_lbl"])
    clique_linha = alt.selection_point(name="clique_linha",
                                       fields=["serie", "x_v2"])

    hover_cel = alt.selection_point(name="hover_cel", fields=["area", "x_lbl"],
                                    on="pointerover", clear="pointerout")
    hover_area = alt.selection_point(name="hover_area", fields=["area"],
                                     on="pointerover", clear="pointerout")
    hover_x = alt.selection_point(name="hover_x", fields=["x_v2"],
                                  on="pointerover", clear="pointerout")

    # Filtro opcional de anos vindos das pílulas (Opção A)
    todos_anos = sorted(int(a) for a in df["ano"].unique())
    if anos_ativos is not None and set(anos_ativos) != set(todos_anos):
        anos_js = "[" + ",".join(str(int(a)) for a in anos_ativos) + "]"
        FILT_ANOS_PIL = f"(indexof({anos_js}, datum.ano) >= 0)"
        span_base = max(len(anos_ativos) * 365, 365)
    else:
        FILT_ANOS_PIL = "true"
        span_base = 2015

    # Filtro temporal de V0 (brush contínuo OU clique espaçado em meses)
    if modo_v0 == "clique":
        P_V0_EV = _em("clique_v0", BF)
        P_V0_COB = _em("clique_v0", BF)
        SPAN = (f"(isValid(clique_v0.{BF}) ? "
                f"length(clique_v0.{BF}) * 30 : {span_base})")
    else:
        P_V0_EV = (f"(!isValid(brush.{BF}) || "
                   f"(datum.ts >= time(brush.{BF}[0]) && "
                   f"datum.ts <= time(brush.{BF}[1])))")
        P_V0_COB = (f"(!isValid(brush.{BF}) || "
                    f"(datum.ym_fim > time(brush.{BF}[0]) && "
                    f"datum.ym_ini < time(brush.{BF}[1])))")
        SPAN = (f"(isValid(brush.{BF}) ? "
                f"(time(brush.{BF}[1]) - time(brush.{BF}[0])) / 864e5 "
                f": {span_base})")

    P_EV = f"({FILT_ANOS_PIL} && {P_V0_EV})"
    P_COB = f"({FILT_ANOS_PIL} && {P_V0_COB})"
    P = f"(datum.k == 'cob' ? {P_COB} : {P_EV})"

    # Granularidade base (V0′ e V3)
    if modo_gran in ("ano", "mes", "dia"):
        gran_v3 = f"'{modo_gran}'"
    else:
        gran_v3 = f"({SPAN} > 730 ? 'ano' : ({SPAN} > 65 ? 'mes' : 'dia'))"

    # Drill-down cíclico V3 -> V2:
    # Quando há células clicadas em V3, V2 desce um nível de granularidade:
    #   V3 em 'ano' -> V2 em 'mes' (Jan..Dez, 1 linha por ano selecionado)
    #   V3 em 'mes' -> V2 em 'dia_mes' (1..31, 1 linha por mês selecionado)
    #   V3 em 'dia' -> V2 em 'dia' (dd/mm, filtra apenas os dias clicados)
    CEL_ATIVO = _ativo("clique_cel", "x_lbl")
    gran_v2 = (f"(!{CEL_ATIVO} ? {gran_v3} : "
               f"({gran_v3} == 'ano' ? 'mes' : "
               f"({gran_v3} == 'mes' ? 'dia_mes' : 'dia')))")

    A = _em("clique_area", "area")
    C_AREA = _em("clique_cel", "area")
    C_X = _em("clique_cel", "x_lbl")
    C = f"({C_AREA} && {C_X})"
    L_SERIE = _em("clique_linha", "serie")
    L_X = _em("clique_linha", "x_v2")
    L = f"({L_SERIE} && {L_X})"

    FILT_AREA = f"({A} && {C_AREA})"
    # Quando V3 acionou drill-down em V2, V3 não se filtra por clique_linha
    # para não criar conflito entre eixos de granularidades diferentes.
    FILT_L_EM_V3 = f"({CEL_ATIVO} || {L_X})"

    # Expressões derivadas (V3 usa x_lbl/x_ord; V2 usa x_v2/x_ord_v2/serie)
    calc_eixo = dict(
        x_lbl=(f"({gran_v3} == 'ano' ? '' + datum.ano : "
               f"({gran_v3} == 'mes' ? {MESES_JS}[datum.mes - 1] : "
               "utcFormat(toDate(datum.ts), '%d/%m')))"),
        x_ord=(f"({gran_v3} == 'ano' ? datum.ano : "
               f"({gran_v3} == 'mes' ? datum.mes : datum.ts))"),
        x_v2=(f"({gran_v2} == 'ano' ? '' + datum.ano : "
              f"({gran_v2} == 'mes' ? {MESES_JS}[datum.mes - 1] : "
              f"({gran_v2} == 'dia_mes' ? '' + datum.dia : "
              "utcFormat(toDate(datum.ts), '%d/%m'))))"),
        x_ord_v2=(f"({gran_v2} == 'ano' ? datum.ano : "
                  f"({gran_v2} == 'mes' ? datum.mes : "
                  f"({gran_v2} == 'dia_mes' ? datum.dia : datum.ts)))"),
        serie=(f"({gran_v2} == 'mes' ? '' + datum.ano : "
               f"({gran_v2} == 'dia_mes' ? {MESES_JS}[datum.mes - 1] : "
               "'Total'))"),
    )

    base = alt.Chart(dados).transform_calculate(**calc_eixo)
    eventos = base.transform_filter("datum.k == 'ev'")

    esc_area = _escala_areas(areas)
    esc_serie = alt.Scale(range=PALETA_SERIES)
    unidade = "média/mês coberto" if normalizar else "acontecimentos"
    fmt = ".1f" if normalizar else ".0f"

    if normalizar:
        expr_val_v3 = (
            f"({gran_v3} == 'dia' ? datum.n : "
            "(datum.cob > 0 ? datum.n / datum.cob : 0))"
        )
        expr_val_v2 = (
            f"(({gran_v2} == 'dia' || {gran_v2} == 'dia_mes') ? datum.n : "
            "(datum.cob > 0 ? datum.n / datum.cob : null))"
        )
        expr_val_area = "datum.cob > 0 ? datum.n / datum.cob : 0"
    else:
        expr_val_v3 = "datum.n"
        expr_val_v2 = (
            f"(({gran_v2} == 'dia' || {gran_v2} == 'dia_mes' || "
            "datum.cob > 0) ? datum.n : null)"
        )
        expr_val_area = "datum.n"

    # ==================================================================
    # V0 — Visão geral temporal (eixo fixo; modo brush ou clique espaçado)
    # ==================================================================
    t_min = int(dados.loc[dados["k"] == "ev", "ym_ini"].min())
    t_max = int(dados.loc[dados["k"] == "ev", "ym_fim"].max())
    x_v0 = alt.X("ym_ini:T", scale=alt.Scale(domain=[t_min, t_max]),
                 axis=_eixo_tempo_adaptativo())

    v0_fundo_base = alt.Chart(dados).transform_filter(
        "datum.k == 'ev'"
    ).transform_aggregate(
        n="count()", groupby=["ym_ini", "ym_bar_fim"]
    ).mark_bar(color=CINZA, clip=True).encode(
        x=x_v0, x2="ym_bar_fim:T",
        y=alt.Y("n:Q", title="Acontec./mês"),
        tooltip=[alt.Tooltip("ym_ini:T", title="Mês", format="%b %Y"),
                 alt.Tooltip("n:Q", title="Total no mês")],
    )

    v0_frente_base = eventos.transform_filter(
        f"{FILT_ANOS_PIL} && {FILT_AREA} && {C_X} && {L}"
    ).transform_aggregate(
        n="count()", groupby=["ym_ini", "ym_bar_fim", "area"]
    ).mark_bar(clip=True).encode(
        x=x_v0, x2="ym_bar_fim:T", y="n:Q",
        color=alt.Color("area:N", scale=esc_area, legend=None),
        tooltip=[alt.Tooltip("ym_ini:T", title="Mês", format="%b %Y"),
                 alt.Tooltip("area:N", title="Área"),
                 alt.Tooltip("n:Q", title="Selecionados")],
    )

    if modo_v0 == "clique":
        v0_fora = f"{_ativo('clique_v0', BF)} && !{P_V0_EV}"
        v0_fundo = v0_fundo_base.encode(
            opacity=alt.condition(v0_fora, alt.value(0.25), alt.value(1))
        )
        v0_frente = v0_frente_base.encode(
            opacity=alt.condition(v0_fora, alt.value(0.18), alt.value(1))
        ).add_params(clique_v0)
        sub_v0 = ("Modo clique espaçado: clique em qualquer mês (Shift + "
                  "clique acumula meses não sequenciais · duplo clique limpa)")
    else:
        v0_fundo = v0_fundo_base.add_params(brush)
        v0_frente = v0_frente_base
        sub_v0 = ("Arraste para selecionar um período contínuo (arraste a "
                  "seleção para panear · duplo clique limpa)")

    overview = alt.layer(v0_fundo, v0_frente).properties(
        width=LARG_TOT, height=190,
        title=alt.Title("V0 · Visão geral temporal", subtitle=sub_v0,
                        subtitleColor="#AAA"))

    # ==================================================================
    # V0′ — Foco por área (zoom semântico SEM labels sobrepostos)
    # ==================================================================
    foco_base = eventos.transform_filter(
        f"{P_EV} && {FILT_AREA} && {C_X} && {L}"
    )
    x_foco_scale = (alt.Scale(domain={"param": "brush", "encoding": "x"})
                    if modo_v0 == "brush" else alt.Scale())
    x_foco_eixo = _eixo_tempo_adaptativo()
    y_area = alt.Y("area:N", sort=areas, title=None,
                   scale=alt.Scale(domain=areas),
                   axis=alt.Axis(labelLimit=260))

    f_mensal = foco_base.transform_filter(
        f"{gran_v3} == 'ano'"
    ).transform_aggregate(
        n="count()", groupby=["area", "ym_ini", "ym_fim"]
    ).mark_rect(clip=True, cornerRadius=2, height=24).encode(
        x=alt.X("ym_ini:T", scale=x_foco_scale, axis=x_foco_eixo),
        x2="ym_fim:T", y=y_area,
        color=alt.Color("area:N", scale=esc_area, legend=None),
        opacity=alt.Opacity("n:Q", legend=None,
                            scale=alt.Scale(range=[0.2, 1])),
        tooltip=[alt.Tooltip("area:N", title="Área"),
                 alt.Tooltip("ym_ini:T", title="Mês", format="%b %Y"),
                 alt.Tooltip("n:Q", title="Acontecimentos")])

    f_semanal = foco_base.transform_filter(
        f"{gran_v3} == 'mes'"
    ).transform_aggregate(
        n="count()", groupby=["area", "yw_ini", "yw_fim"]
    ).mark_rect(clip=True, cornerRadius=2, height=24).encode(
        x=alt.X("yw_ini:T", scale=x_foco_scale, axis=x_foco_eixo),
        x2="yw_fim:T", y=y_area,
        color=alt.Color("area:N", scale=esc_area, legend=None),
        opacity=alt.Opacity("n:Q", legend=None,
                            scale=alt.Scale(range=[0.2, 1])),
        tooltip=[alt.Tooltip("area:N", title="Área"),
                 alt.Tooltip("yw_ini:T", title="Semana de",
                             format="%d/%m/%Y"),
                 alt.Tooltip("n:Q", title="Acontecimentos")])

    f_glifos = foco_base.transform_filter(
        f"{gran_v3} == 'dia'"
    ).mark_point(
        filled=True, size=95, clip=True, stroke="#000", strokeWidth=0.6
    ).encode(
        x=alt.X("ts:T", scale=x_foco_scale, axis=x_foco_eixo),
        y=y_area,
        yOffset=alt.YOffset("tipo:N", scale=alt.Scale(
            domain=list(TIPOS.values()))),
        shape=alt.Shape("tipo:N", title="Tipo", scale=alt.Scale(
            domain=list(TIPOS.values()),
            range=["circle", "square", "diamond"])),
        color=alt.Color("area:N", scale=esc_area, legend=None),
        opacity=alt.value(1),
        tooltip=[alt.Tooltip("titulo:N", title="Título"),
                 alt.Tooltip("ts:T", title="Data", format="%d/%m/%Y"),
                 alt.Tooltip("tipo:N", title="Tipo"),
                 alt.Tooltip("area:N", title="Área")])

    foco = alt.layer(f_mensal, f_semanal, f_glifos).resolve_scale(
        opacity="independent"
    ).properties(
        width=LARG_TOT - 270, height=300,
        title=alt.Title(
            "V0′ · Foco por área (zoom semântico)",
            subtitle="> 2 anos: blocos mensais · 2 meses–2 anos: blocos "
                     "semanais · ≤ 2 meses: marcadores por evento (título no hover)",
            subtitleColor="#AAA"))

    # Faixa indicadora dinâmica (mostra granularidade e drill-down V3 -> V2)
    indicador = alt.Chart(pd.DataFrame({"_i": [0]})).transform_calculate(
        msg=(
            f"({CEL_ATIVO} && {gran_v3} == 'ano' ? "
            "'Drill-down cíclico (V3 → V2): comparando os anos selecionados "
            "mês a mês (Jan–Dez) · duplo clique em V3 limpa' : "
            f"({CEL_ATIVO} && {gran_v3} == 'mes' ? "
            "'Drill-down cíclico (V3 → V2): comparando os meses selecionados "
            "dia a dia (1–31) · duplo clique em V3 limpa' : "
            f"({gran_v3} == 'ano' ? 'Granularidade ativa: ANO — selecione um "
            "período menor em V0 ou clique células em V3 para detalhar por MÊS' : "
            f"({gran_v3} == 'mes' ? 'Granularidade ativa: MÊS — reduza o "
            "período em V0 ou clique meses em V3 para detalhar por DIA' : "
            "'Granularidade ativa: DIA — exibindo eventos dia a dia no "
            "período selecionado'))))"
        )
    ).mark_text(align="left", fontSize=12, fontWeight="bold",
                color="#CDB4DB").encode(
        x=alt.value(0), y=alt.value(8), text="msg:N"
    ).properties(width=LARG_TOT, height=18)

    # ==================================================================
    # V2 — Evolução temporal com drill-down cíclico a partir de V3
    # ==================================================================
    x_ord_v2_sort = alt.EncodingSortField(field="x_ord_v2", op="min",
                                          order="ascending")
    x_v2 = alt.X("x_v2:O", sort=x_ord_v2_sort, title=None,
                 axis=alt.Axis(labelAngle=0, labelOverlap="greedy",
                               labelColor="#DDD"))
    serie_apagada = f"{_ativo('clique_linha', 'serie')} && !{L_SERIE}"

    linhas = alt.Chart().mark_line(strokeWidth=2).encode(
        x=x_v2, y=alt.Y("valor:Q", title=unidade),
        color=alt.Color("serie:N", scale=esc_serie, title="Série",
                        legend=alt.Legend(orient="top", direction="horizontal")),
        opacity=alt.condition(serie_apagada, alt.value(0.2), alt.value(1)))
    pontos = alt.Chart().mark_circle().encode(
        x=x_v2, y="valor:Q",
        color=alt.Color("serie:N", scale=esc_serie, legend=None),
        size=alt.condition(clique_linha, alt.value(160), alt.value(45),
                           empty=False),
        opacity=alt.condition(serie_apagada, alt.value(0.2), alt.value(1)),
        tooltip=[alt.Tooltip("serie:N", title="Série"),
                 alt.Tooltip("x_v2:O", title="Período"),
                 alt.Tooltip("valor:Q", title="Valor", format=".1f"),
                 alt.Tooltip("n:Q", title="Acontecimentos")],
    ).add_params(clique_linha, hover_x)
    regua = alt.Chart().transform_filter(
        f"!{CEL_ATIVO} && isValid(hover_cel.x_lbl) && "
        "datum.x_v2 == hover_cel.x_lbl[0]"
    ).mark_rule(color="#CDB4DB", strokeDash=[4, 3], strokeWidth=2).encode(
        x=x_v2)

    v2 = alt.layer(linhas, regua, pontos, data=dados).transform_calculate(
        **calc_eixo
    ).transform_filter(
        f"datum.k != 'grid' && {P} && {C_X} && "
        f"(datum.k == 'ev' ? {FILT_AREA} : "
        f"({gran_v2} == 'ano' || {gran_v2} == 'mes'))"
    ).transform_aggregate(
        n="sum(n)", cob="sum(cob_ref)", x_ord_v2="min(x_ord_v2)",
        groupby=["serie", "x_v2"]
    ).transform_calculate(valor=expr_val_v2).properties(
        width=LARG, height=320,
        title="V2 · Evolução temporal (acompanha V0 e aprofunda ao clicar em V3)")

    # ==================================================================
    # V3 — Heatmap Área × Tempo (mantém contexto durante drill-down em V2)
    # ==================================================================
    x_ord_v3_sort = alt.EncodingSortField(field="x_ord", op="min",
                                          order="ascending")
    fora_v3 = (f"({_ativo('clique_area', 'area')} && !{A}) || "
               f"({_ativo('clique_cel', 'area')} && !{C}) || "
               f"(!{CEL_ATIVO} && {_ativo('clique_linha', 'x_v2')} && "
               "!(indexof(clique_linha.x_v2, datum.x_lbl) >= 0))")
    realce_v3 = (
        "(isValid(hover_area.area) && datum.area == hover_area.area[0]) || "
        f"(!{CEL_ATIVO} && isValid(hover_x.x_v2) && "
        "datum.x_lbl == hover_x.x_v2[0])"
    )
    x_v3 = alt.X("x_lbl:O", sort=x_ord_v3_sort, title=None,
                 axis=alt.Axis(labelAngle=0, labelOverlap="greedy",
                               labelColor="#DDD"))
    y_v3 = alt.Y("area:N", sort=areas, title=None,
                 scale=alt.Scale(domain=areas),
                 axis=alt.Axis(labelLimit=260))

    celulas = alt.Chart().mark_rect(cornerRadius=3, height=33).encode(
        x=x_v3, y=y_v3,
        color=alt.Color("valor:Q", title=unidade, legend=None,
                        scale=alt.Scale(range=["#1A1426", "#35274D",
                                               "#533B78", "#7252A3",
                                               "#916EC7"])),
        opacity=alt.condition(fora_v3, alt.value(0.2), alt.value(1)),
        stroke=alt.condition(realce_v3, alt.value("#FFFFFF"),
                             alt.value(None)),
        strokeWidth=alt.condition(realce_v3, alt.value(2.5), alt.value(0)),
        tooltip=[alt.Tooltip("area:N", title="Área"),
                 alt.Tooltip("x_lbl:O", title="Período"),
                 alt.Tooltip("valor:Q", title="Valor", format=".1f"),
                 alt.Tooltip("n:Q", title="Acontecimentos")],
    ).add_params(clique_cel, hover_cel)
    texto_cel = alt.Chart().mark_text(
        fontSize=11, fontWeight="bold", baseline="middle"
    ).encode(
        x=x_v3, y=y_v3,
        text=alt.Text("rotulo_val:N"),
        color=alt.condition(fora_v3, alt.value("#666666"),
                            alt.value("#FFFFFF")))

    v3 = alt.layer(celulas, texto_cel, data=dados).transform_calculate(
        **calc_eixo
    ).transform_filter(
        f"datum.k != 'grid' && {P} && ({CEL_ATIVO} || {L_SERIE}) && "
        f"(datum.k == 'ev' || {gran_v3} != 'dia')"
    ).transform_aggregate(
        n="sum(n)", cob="sum(cob)", x_ord="min(x_ord)",
        groupby=["area", "x_lbl"]
    ).transform_calculate(
        valor=expr_val_v3,
        rotulo_val=(
            f"({gran_v3} == 'dia' || {'false' if normalizar else 'true'} ? "
            "format(datum.valor, '.0f') : format(datum.valor, '.1f'))"
        ),
    ).properties(
        width=LARG, height=330,
        title="V3 · Área × período (clique numa célula p/ detalhar em V2 · "
              "Shift acumula)")

    # ==================================================================
    # V1 — Barras por área (alinhada pixel a pixel com V3)
    # ==================================================================
    bar_fora = (f"({_ativo('clique_area', 'area')} && !{A}) || "
                f"({_ativo('clique_cel', 'area')} && !{C_AREA})")
    bar_realce = "isValid(hover_cel.area) && datum.area == hover_cel.area[0]"
    y_bar = alt.Y("area:N", sort=areas, title=None, axis=None,
                  scale=alt.Scale(domain=areas))

    barras = alt.Chart().mark_bar(cornerRadiusEnd=3, height=24).encode(
        x=alt.X("valor:Q", title=unidade),
        y=y_bar,
        color=alt.Color("area:N", scale=esc_area, legend=None),
        opacity=alt.condition(bar_fora, alt.value(0.25), alt.value(1)),
        stroke=alt.condition(bar_realce, alt.value("#FFFFFF"),
                             alt.value(None)),
        strokeWidth=alt.condition(bar_realce, alt.value(2.5), alt.value(0)),
        tooltip=[alt.Tooltip("area:N", title="Área"),
                 alt.Tooltip("valor:Q", title=unidade, format=".1f"),
                 alt.Tooltip("n:Q", title="Acontecimentos")],
    ).add_params(clique_area, hover_area)
    rotulos = alt.Chart().mark_text(
        align="left", dx=5, baseline="middle", color="#FFF"
    ).encode(x="valor:Q", y=y_bar, text=alt.Text("valor:Q", format=fmt))

    v1 = alt.layer(barras, rotulos, data=dados).transform_calculate(
        **calc_eixo
    ).transform_filter(
        f"datum.k == 'grid' || ({P} && {C_X} && {FILT_L_EM_V3} && "
        f"({CEL_ATIVO} || {L_SERIE}))"
    ).transform_aggregate(
        n="sum(n)", cob="sum(cob)", groupby=["area"]
    ).transform_calculate(valor=expr_val_area).properties(
        width=LARG_BAR, height=330, title="V1 · Por área (clique)")

    # ==================================================================
    # V4 — Detalhes sob demanda (sem sobreposição de linhas)
    # ==================================================================
    N_LINHAS = 10
    det_filt = f"datum.k == 'ev' && {P_EV} && {FILT_AREA} && {C_X} && {L}"
    contagem = base.transform_filter(det_filt).transform_aggregate(
        total="count()"
    ).transform_calculate(
        txt=f"datum.total + ' acontecimentos no recorte' + "
            f"(datum.total > {N_LINHAS} ? ' (mostrando os {N_LINHAS} "
            f"primeiros)' : '')"
    ).mark_text(align="left", fontSize=13, fontWeight="bold",
                color="#CDB4DB").encode(
        x=alt.value(0), y=alt.value(10), text="txt:N"
    ).properties(
        width=LARG_TOT, height=22,
        title="V4 · Detalhes sob demanda (acontecimentos do recorte atual)")

    y_rn = alt.Y("rn:O", scale=alt.Scale(domain=list(range(1, N_LINHAS + 1))),
                 axis=None)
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
    ).properties(width=LARG_TOT, height=20 * N_LINHAS)
    v4 = alt.vconcat(contagem, tabela, spacing=4)

    painel = alt.concat(
        overview,
        foco,
        indicador,
        v2,
        alt.hconcat(v3, v1, spacing=10).resolve_scale(color="independent"),
        v4,
        spacing=18,
        align="none"
    ).resolve_scale(color="independent", opacity="independent",
                    shape="independent")

    return painel.configure(background=FUNDO).configure_view(
        stroke=None).configure_axis(
        labelColor="#DDD", titleColor="#DDD", gridColor="#222",
        domainColor="#555", tickColor="#555").configure_title(
        color="#FFF", fontSize=14, anchor="start").configure_legend(
        labelColor="#DDD", titleColor="#DDD")

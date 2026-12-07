"""
Preparação de dados compartilhada pelo painel interativo.

- Carrega e padroniza os acontecimentos.
- Calcula a COBERTURA da coleta: a coleta de e-mails não cobre anos
  inteiros (começa em abr/2021 e termina em out/2026). Para comparar
  períodos de tamanhos diferentes, as visões podem mostrar a
  "média por mês coberto" em vez da contagem absoluta.
"""

import pandas as pd

CAMINHO_DADOS = "dados/reais/eventos.csv"

MESES = [
    "Jan", "Fev", "Mar", "Abr", "Mai", "Jun",
    "Jul", "Ago", "Set", "Out", "Nov", "Dez",
]

TIPOS = {
    "palestra": "Palestra",
    "evento": "Evento",
    "evento_externo": "Evento externo",
}

# Paleta Okabe-Ito (acessível para daltonismo)
CORES_AREAS = {
    "Matemática e Estatística": "#CC79A7",                   # Reddish Purple
    "Geral / Outros": "#999999",                             # Gray
    "Inteligência Artificial e Ciência de Dados": "#56B4E9", # Sky Blue
    "Computação e Tecnologia": "#0072B2",                    # Blue
    "Educação e Licenciatura": "#009E73",                    # Bluish Green
    "Institucional, Cultura e Sociedade": "#D55E00",         # Vermilion
    "Inovação, Negócios e Carreira": "#E69F00",              # Orange
}

CORES_ANOS = {
    2021: "#E69F00",  # Orange
    2022: "#56B4E9",  # Sky Blue
    2023: "#009E73",  # Bluish Green
    2024: "#F0E442",  # Yellow
    2025: "#0072B2",  # Blue
    2026: "#CC79A7",  # Reddish Purple
}


def carregar_eventos(caminho: str = CAMINHO_DADOS) -> pd.DataFrame:
    df = pd.read_csv(caminho)
    df = df.drop_duplicates(subset=["id"]).copy()
    df["tipo"] = df["tipo"].str.strip().str.lower()
    df["area"] = df["area"].str.strip()
    df["titulo"] = df["titulo"].str.strip()
    df["data"] = pd.to_datetime(df["data"])
    df["data_fim"] = pd.to_datetime(df["data_fim"])
    df["email_data"] = pd.to_datetime(df["email_data"])
    df["ano"] = df["data"].dt.year
    df["mes"] = df["data"].dt.month
    df["tipo_nome"] = df["tipo"].map(TIPOS).fillna(df["tipo"])
    return df.sort_values("data").reset_index(drop=True)


def periodo_coleta(df: pd.DataFrame) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Janela coberta pelos e-mails de divulgação."""
    return df["email_data"].min().normalize(), df["email_data"].max().normalize()


def cobertura_diaria(df: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por dia coberto; `cob` = fração de mês que o dia representa.

    Somar `cob` sobre qualquer recorte (período, anos, meses) devolve
    quantos "meses de coleta" existem nesse recorte.
    """
    inicio, fim = periodo_coleta(df)
    dias = pd.DataFrame({"dia": pd.date_range(inicio, fim, freq="D")})
    dias["ano"] = dias["dia"].dt.year
    dias["mes"] = dias["dia"].dt.month
    dias["cob"] = 1 / dias["dia"].dt.days_in_month
    return dias


def meses_cobertos(cob_dias: pd.DataFrame, inicio=None, fim=None,
                   anos=None, meses=None, por=None):
    """Soma da cobertura (em meses) no recorte; agrupada por `por` se dado."""
    c = cob_dias
    if inicio is not None:
        c = c[(c["dia"] >= inicio) & (c["dia"] <= fim)]
    if anos:
        c = c[c["ano"].isin(anos)]
    if meses:
        c = c[c["mes"].isin(meses)]
    if por is None:
        return float(c["cob"].sum())
    return c.groupby(por)["cob"].sum()


def hex_rgba(cor: str, alpha: float) -> str:
    cor = cor.lstrip("#")
    r, g, b = (int(cor[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha:.3f})"

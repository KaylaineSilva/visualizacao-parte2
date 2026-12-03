# Acontece no ICMC: eventos e palestras

Projeto desenvolvido para a disciplina de **Visualização Computacional**, com o objetivo de explorar os acontecimentos divulgados pelo Instituto de Ciências Matemáticas e de Computação (ICMC-USP) por meio de visualizações interativas.

## Sobre o projeto

O ICMC divulga palestras, eventos e outras atividades à comunidade por e-mails periódicos. Essas mensagens são úteis para acompanhar a programação dos próximos dias, mas não facilitam a análise do que ocorreu ao longo dos anos.

Neste trabalho, organizamos os registros de divulgação em uma base estruturada e construímos um painel para investigar a distribuição dos acontecimentos por área temática, tipo e período. Na segunda etapa, ampliamos a exploração com visualizações coordenadas e análises complementares.

## Base de dados

Os registros foram extraídos de e-mails de divulgação coletados entre **26 de abril de 2021 e 26 de outubro de 2026**. A base reúne as seguintes informações:

| Campo | Descrição |
|---|---|
| `id` | Identificador do acontecimento |
| `titulo` | Título da atividade |
| `tipo` | Palestra, evento ou evento externo |
| `area` | Área temática padronizada |
| `data` | Data de início da atividade |
| `data_fim` | Data de término, quando informada |
| `email_data` | Data do e-mail de divulgação |
| `email_arquivo` | Referência ao arquivo de origem do e-mail |

Os acontecimentos estão organizados em sete áreas temáticas: Matemática e Estatística; Inteligência Artificial e Ciência de Dados; Computação e Tecnologia; Educação e Licenciatura; Institucional, Cultura e Sociedade; Inovação, Negócios e Carreira; e Geral / Outros.

Como uma mesma atividade pode aparecer em mais de um e-mail, o pré-processamento deve considerar o identificador `id` para evitar contagens duplicadas. As análises temporais usam a **data da atividade**, que pode ser diferente da data em que o e-mail foi recebido.

> **Limitação:** o período informado corresponde à coleta dos e-mails. Os anos de 2021 e 2026 têm cobertura parcial, e a base representa as atividades identificadas nas mensagens coletadas, não necessariamente toda a programação do instituto.

## Visualizações

### Painel principal — Altair

O painel reúne visualizações coordenadas, permitindo selecionar períodos e áreas e observar as mudanças nas outras visões:

- **V0 — Visão geral temporal:** apresenta a distribuição mensal dos acontecimentos e permite selecionar um intervalo de tempo por arraste.
- **V0′ — Foco por área:** detalha a ocorrência das atividades por área temática e adapta a representação conforme o intervalo selecionado.
- **Q1 — Distribuição por área:** compara a quantidade de acontecimentos entre as áreas em barras horizontais.
- **Q2 — Evolução temporal:** acompanha as mudanças ao longo do tempo e permite explorar diferentes níveis de detalhe.
- **Q3 — Área × período:** utiliza um mapa de calor para comparar áreas e períodos. A seleção de células permite aprofundar a análise temporal.
- **Q3′ — Detalhes sob demanda:** apresenta informações sobre acontecimentos que pertencem ao recorte selecionado.

O painel foi pensado para partir de uma visão geral, permitir seleção e detalhamento e, por fim, mostrar os registros correspondentes.

### Q4 — Perfil multidimensional das áreas temáticas

A visualização de **coordenadas paralelas**, desenvolvida em Altair, permite comparar os perfis das áreas temáticas em um ano selecionado. Cada linha representa uma área e passa pelos seguintes indicadores:

1. **Acontecimentos:** quantidade total de atividades da área.
2. **% Palestras:** proporção de palestras entre os acontecimentos da área.
3. **% Externos:** proporção de eventos externos.
4. **Meses ativos:** número de meses com pelo menos um acontecimento.
5. **% 2º semestre:** proporção de atividades realizadas entre julho e dezembro.

Os indicadores são normalizados **separadamente, de 0 a 1**, para permitir a comparação visual de métricas com unidades diferentes. Assim, `1` representa o maior valor observado para aquele indicador entre as áreas comparadas, e não necessariamente 100%. O valor original pode ser consultado no *hover*. É possível clicar em uma linha ou ponto para destacar uma área e dar um duplo clique para limpar a seleção. Também é possível reordenar os eixos e alternar para escala padronizada (Z-score).

### Q5 — Evolução da participação das áreas temáticas

O **gráfico de áreas empilhadas** mostra como a participação percentual de cada área temática no total anual de acontecimentos varia entre os anos. Cada cor representa uma das sete áreas e, em cada ano, a soma das participações corresponde a 100%.

Essa visualização permite investigar mudanças na composição temática da programação, complementando a comparação de quantidades absolutas. As diferenças devem ser interpretadas considerando a cobertura parcial de 2021 e 2026. A interface também permite alternar entre participação (%) e contagem absoluta, mudar o layout (empilhado, Streamgraph ou múltiplos pequenos) e escolher a área de base.

## Tecnologias utilizadas

- **Python** e **Pandas** para tratamento e agregação dos dados;
- **Altair / Vega-Lite** para os gráficos e as interações coordenadas;
- **Streamlit** para a interface web;
- **Plotly** para as visualizações desenvolvidas na etapa inicial do projeto.

## Organização do código

Os arquivos centrais da versão com Altair são:

```text
.
├── app.py                          # Interface principal em Streamlit
├── preparo.py                      # Preparação e configurações dos dados
├── dados/                           # Arquivos de dados utilizados
├── visualizacoes/
│   ├── painel_altair.py            # Visões V0–V4 e interações coordenadas
│   ├── grafico_coordenadas_paralelas.py  # Q4
│   └── grafico_evolucao.py         # Q5
├── requirements.txt                # Dependências do projeto
└── README.md
```

Outros módulos e scripts de etapas anteriores podem permanecer no repositório.

## Como executar

Com Python instalado, abra um terminal na pasta do projeto e crie um ambiente virtual:

```bash
python -m venv .venv
source .venv/bin/activate
```

No Windows, a ativação pode ser feita com `.venv\Scripts\activate`.

Instale as dependências:

```bash
pip install -r requirements.txt
```

Execute a aplicação:

```bash
streamlit run app.py
```

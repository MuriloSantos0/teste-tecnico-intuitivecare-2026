# Teste Técnico – IntuitiveCare 2026

Pipeline completo de ingestão, transformação, validação e análise de dados públicos da ANS (Agência Nacional de Saúde Suplementar), desenvolvido em Python e PostgreSQL.

O projeto cobre:

- Download automático dos dados via API pública
- Extração e normalização de arquivos contábeis
- Consolidação por trimestre
- Validação e enriquecimento cadastral
- Agregações estatísticas
- Modelagem relacional em banco
- Queries analíticas

---
```bash
## 📂 Estrutura do Projeto

.
├── data/
│ ├── extracted/ # arquivos extraídos dos ZIPs (ignorado no git)
│ ├── interim/ # dados intermediários (ignorado)
│ ├── output/ # CSVs finais (ignorado)
│ └── raw/ # arquivos brutos (ignorado)
│
├── sql/
│ ├── 01_schema.sql # DDL das tabelas
│ ├── 02_import.sql # carga e conversões
│ └── 03_queries.sql # queries analíticas
│
├── src/
│ ├── main.py
│ ├── step1_ingestao.py
│ ├── step2_agregar_eventos_sinistros.py
│ ├── step3_consolidar_csv_final.py
│ ├── step4_validar_enriquecer.py
│ ├── step5_agregar_despesas.py
│ └── utils_cadop_min.py
│
├── requirements.txt
├── .gitignore
└── README.md
```

---

## ⚙️ Tecnologias

- Python 3.11
- Pandas
- Requests
- PostgreSQL 17
- SQL ANSI
- pgAdmin

---

## Como Executar o Pipeline


```bash
1️⃣ Criar ambiente virtual

python -m venv .venv
.venv\Scripts\activate     # windows
source .venv/bin/activate  # linux/mac
pip install -r requirements.txt

2️⃣ Executar pipeline em Python

Rodar a partir da raiz:

python -m src.main

Esse comando executa:

Download dos últimos 3 trimestres

Extração dos ZIPs

Filtro de eventos/sinistros

Consolidação

Validação

Enriquecimento cadastral

Agregação estatística

Gera arquivos CSV em data/output/.

🗄️ Banco de Dados
Foi utilizado PostgreSQL com tabelas de staging para permitir:

importação segura de CSVs

conversões controladas

tratamento de inconsistências

reexecução idempotente

📌 Ordem de execução no banco
Criar banco (ex: intuitivecare_teste)

Rodar:
sql/01_schema.sql

Importar via pgAdmin:

data/output/consolidado_despesas.csv → stg_consolidado

data/output/despesas_agregadas.csv → stg_agregadas

data/output/cadop_min.csv → stg_cadop

Rodar:
sql/02_import.sql

Rodar:
sql/03_queries.sql

🧠 Decisões Técnicas e Trade-offs
🔹 Banco: PostgreSQL

Escolhido por:

suporte robusto a NUMERIC

COPY para CSVs grandes

funções analíticas

CTEs

🔹 Tipos Monetários

Foi utilizado:

NUMERIC(60,2)

Evita:

overflow

erro de precisão (FLOAT)

perdas em arredondamento

🔹 Estratégia de Normalização

tabelas normalizadas:

operadoras

despesas

agregados

Motivo:

reduz redundância

facilita análises

mantém integridade

permite reprocessamento

🔹 Tratamento de Inconsistências

Durante o pipeline foram identificados:

    Caso	                        Estratégia
CNPJ inválido	                Mantido vazio + reportado
Valor negativo	                Mantido + documentado
Razões divergentes	            Mantidas por linha
Datas inconsistentes            descartadas
Registros sem cadastro          Mantidos

🔹 Processamento

Foi adotado processamento incremental com Pandas:

leitura por arquivo

concatenação final

Justificativa:

evita estourar memória

escala melhor

reprocessável

🔹 Ordenação

Ordenação feita via ORDER BY no banco:

uso de índices

evita trazer volume grande para Python

📊 Queries Desenvolvidas
✔️ Crescimento percentual entre trimestres
Top 5 operadoras com maior crescimento.

✔️ Distribuição por UF
Total e média por estado.

✔️ Operadoras acima da média
Em pelo menos 2 de 3 trimestres.

🧪 Teste 4
A etapa de frontend (Vue.js) não foi implementada por não fazer parte da minha área principal de atuação.

Foi priorizada a entrega sólida e completa das etapas de engenharia de dados e SQL.


👤 Autor

Murilo Santo

Engenharia de Software
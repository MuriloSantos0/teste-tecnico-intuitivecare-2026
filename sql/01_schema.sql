DROP TABLE IF EXISTS stg_consolidado;
DROP TABLE IF EXISTS stg_agregadas;
DROP TABLE IF EXISTS stg_cadop;

DROP TABLE IF EXISTS despesas_consolidadas;
DROP TABLE IF EXISTS despesas_agregadas;
DROP TABLE IF EXISTS operadoras;


CREATE TABLE stg_consolidado (
  cnpj TEXT,
  razao_social TEXT,
  trimestre TEXT,
  ano TEXT,
  valor_despesas TEXT
);

CREATE TABLE stg_agregadas (
  razao_social TEXT,
  uf TEXT,
  total_despesas TEXT,
  media_por_trimestre TEXT,
  desvio_padrao TEXT
);


CREATE TABLE stg_cadop (
  registro_operadora TEXT,
  cnpj TEXT,
  razao_social TEXT,
  modalidade TEXT,
  uf TEXT
);


CREATE TABLE operadoras (
  cnpj CHAR(14) PRIMARY KEY,
  registro_ans TEXT,
  razao_social TEXT NOT NULL,
  modalidade TEXT,
  uf CHAR(2)
);

CREATE TABLE despesas_consolidadas (
  id BIGSERIAL PRIMARY KEY,
  cnpj CHAR(14),
  razao_social TEXT,
  trimestre VARCHAR(3) NOT NULL,
  ano SMALLINT NOT NULL,
  valor_despesas NUMERIC(60,2) NOT NULL
);

CREATE TABLE despesas_agregadas (
  id BIGSERIAL PRIMARY KEY,
  razao_social TEXT NOT NULL,
  uf CHAR(2),
  total_despesas NUMERIC(60,2) NOT NULL,
  media_por_trimestre NUMERIC(60,2),
  desvio_padrao NUMERIC(60,2)
);


CREATE INDEX idx_operadoras_uf ON operadoras(uf);
CREATE INDEX idx_despesas_cnpj ON despesas_consolidadas(cnpj);
CREATE INDEX idx_despesas_periodo ON despesas_consolidadas(ano, trimestre);
CREATE INDEX idx_agregadas_uf ON despesas_agregadas(uf);
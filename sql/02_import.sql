TRUNCATE TABLE despesas_consolidadas;
TRUNCATE TABLE despesas_agregadas;
TRUNCATE TABLE operadoras;


INSERT INTO operadoras (cnpj, registro_ans, razao_social, modalidade, uf)
SELECT
  regexp_replace(coalesce(cnpj,''), '\D', '', 'g')::CHAR(14) AS cnpj,
  NULLIF(TRIM(registro_operadora), '') AS registro_ans,
  NULLIF(TRIM(razao_social), '') AS razao_social,
  NULLIF(TRIM(modalidade), '') AS modalidade,
  NULLIF(UPPER(TRIM(uf)), '')::CHAR(2) AS uf
FROM stg_cadop
WHERE regexp_replace(coalesce(cnpj,''), '\D', '', 'g') ~ '^\d{14}$'
  AND NULLIF(TRIM(razao_social), '') IS NOT NULL
ON CONFLICT (cnpj) DO UPDATE SET
  registro_ans = EXCLUDED.registro_ans,
  razao_social = EXCLUDED.razao_social,
  modalidade = EXCLUDED.modalidade,
  uf = EXCLUDED.uf;


INSERT INTO despesas_consolidadas (cnpj, razao_social, trimestre, ano, valor_despesas)
SELECT
  CASE
    WHEN regexp_replace(coalesce(cnpj,''), '\D', '', 'g') ~ '^\d{14}$'
      THEN regexp_replace(coalesce(cnpj,''), '\D', '', 'g')::CHAR(14)
    ELSE NULL
  END AS cnpj,
  NULLIF(TRIM(razao_social), '') AS razao_social,
  NULLIF(TRIM(trimestre), '') AS trimestre,
  NULLIF(TRIM(ano), '')::SMALLINT AS ano,
  NULLIF(REPLACE(TRIM(valor_despesas), ',', '.'), '')::NUMERIC(60,2) AS valor_despesas
FROM stg_consolidado
WHERE NULLIF(TRIM(trimestre), '') IS NOT NULL
  AND NULLIF(TRIM(ano), '') IS NOT NULL
  AND NULLIF(REPLACE(TRIM(valor_despesas), ',', '.'), '') IS NOT NULL;


INSERT INTO despesas_agregadas (razao_social, uf, total_despesas, media_por_trimestre, desvio_padrao)
SELECT
  NULLIF(TRIM(razao_social), '') AS razao_social,
  NULLIF(UPPER(TRIM(uf)), '')::CHAR(2) AS uf,
  NULLIF(REPLACE(TRIM(total_despesas), ',', '.'), '')::NUMERIC(60,2) AS total_despesas,
  NULLIF(REPLACE(TRIM(media_por_trimestre), ',', '.'), '')::NUMERIC(60,2) AS media_por_trimestre,
  NULLIF(REPLACE(TRIM(desvio_padrao), ',', '.'), '')::NUMERIC(60,2) AS desvio_padrao
FROM stg_agregadas
WHERE NULLIF(TRIM(razao_social), '') IS NOT NULL
  AND NULLIF(REPLACE(TRIM(total_despesas), ',', '.'), '') IS NOT NULL;
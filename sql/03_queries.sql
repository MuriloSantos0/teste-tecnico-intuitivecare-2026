WITH por_trim AS (
  SELECT
    cnpj,
    trimestre,
    SUM(valor_despesas) AS total_trim
  FROM despesas_consolidadas
  WHERE cnpj IS NOT NULL
  GROUP BY cnpj, trimestre
),
pivo AS (
  SELECT
    cnpj,
    MAX(CASE WHEN trimestre = '1T' THEN total_trim END) AS t1,
    MAX(CASE WHEN trimestre = '3T' THEN total_trim END) AS t3
  FROM por_trim
  GROUP BY cnpj
)
SELECT
  p.cnpj,
  o.razao_social,
  p.t1,
  p.t3,
  ((p.t3 - p.t1) / NULLIF(p.t1, 0)) * 100 AS crescimento_pct
FROM pivo p
LEFT JOIN operadoras o ON o.cnpj = p.cnpj
WHERE p.t1 IS NOT NULL
  AND p.t3 IS NOT NULL
  AND p.t1 <> 0
ORDER BY crescimento_pct DESC
LIMIT 5;


SELECT
  uf,
  SUM(total_despesas) AS total_uf,
  AVG(total_despesas) AS media_por_operadora_uf
FROM despesas_agregadas
WHERE uf IS NOT NULL AND uf <> ''
GROUP BY uf
ORDER BY total_uf DESC
LIMIT 5;


WITH total_por_operadora_trim AS (
  SELECT
    cnpj,
    trimestre,
    SUM(valor_despesas) AS total_trim
  FROM despesas_consolidadas
  WHERE cnpj IS NOT NULL
  GROUP BY cnpj, trimestre
),
media_geral_trim AS (
  SELECT
    trimestre,
    AVG(total_trim) AS media_trim
  FROM total_por_operadora_trim
  GROUP BY trimestre
),
marcacao AS (
  SELECT
    t.cnpj,
    t.trimestre,
    CASE WHEN t.total_trim > m.media_trim THEN 1 ELSE 0 END AS acima_media
  FROM total_por_operadora_trim t
  JOIN media_geral_trim m USING (trimestre)
),
contagem AS (
  SELECT
    cnpj,
    SUM(acima_media) AS qtd_trimestres_acima
  FROM marcacao
  GROUP BY cnpj
)
SELECT
  COUNT(*) AS operadoras_acima_em_2_trimestres
FROM contagem
WHERE qtd_trimestres_acima >= 2;
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional, Tuple
from decimal import Decimal, InvalidOperation, getcontext

import pandas as pd

EXTRACTED_DIR = Path("data/extracted")
OUTPUT_DIR = Path("data/output")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUT_AGG = OUTPUT_DIR / "agg_eventos_sinistros_por_reg_ans.csv"

PATTERN = re.compile(r"(EVENTO|EVENTOS|SINISTRO|SINISTROS)", re.IGNORECASE)


def parse_period_from_path(p: Path) -> tuple[int, str]:
    m = re.search(r"([1-4])T(20\d{2})", str(p).upper())
    if not m:
        raise ValueError(f"Não consegui inferir trimestre/ano do path: {p}")
    trimestre = f"{m.group(1)}T"
    ano = int(m.group(2))
    return ano, trimestre


def to_decimal_br(value) -> Decimal:
    if value is None:
        return Decimal("0")

    s = str(value).strip()
    if s == "" or s.lower() in {"nan", "none"}:
        return Decimal("0")

    s = s.replace("\u00A0", "").replace(" ", "")

    s = s.replace(".", "").replace(",", ".")

    try:
        return Decimal(s)
    except InvalidOperation:
        return Decimal("0")



def sniff_sep_and_read_csv(path: Path, nrows: int = 5000) -> pd.DataFrame:
    for sep in (";", ",", "\t", "|"):
        try:
            df = pd.read_csv(path, sep=sep, engine="python", dtype=str, nrows=nrows, encoding="utf-8")
            if df.shape[1] >= 3:
                return pd.read_csv(path, sep=sep, engine="python", dtype=str, encoding="utf-8")
        except Exception:
            continue

    return pd.read_csv(path, engine="python", dtype=str, encoding="utf-8", sep=None)


def read_any_table(path: Path) -> pd.DataFrame:
    ext = path.suffix.lower()

    if ext in (".csv", ".txt"):
        try:
            return sniff_sep_and_read_csv(path)
        except Exception:
            return pd.read_csv(path, engine="python", dtype=str, sep=";", encoding_errors="ignore")

    if ext in (".xlsx", ".xls"):
        return pd.read_excel(path, dtype=str)

    raise ValueError(f"Extensão não suportada: {ext} ({path})")


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [str(c).strip().upper() for c in df.columns]
    return df


def filter_eventos_sinistros(df: pd.DataFrame) -> pd.DataFrame:
    if "DESCRICAO" not in df.columns:
        return df.iloc[0:0]

    mask = df["DESCRICAO"].astype(str).apply(lambda s: bool(PATTERN.search(s)))
    return df.loc[mask].copy()


def main() -> None:
    files = [p for p in EXTRACTED_DIR.rglob("*") if p.is_file() and p.suffix.lower() in (".csv", ".txt", ".xlsx", ".xls")]
    print(f"Arquivos encontrados: {len(files)}")

    rows = []

    for p in files:
        ano, tri = parse_period_from_path(p)

        df = read_any_table(p)
        df = normalize_columns(df)

        required = {"REG_ANS", "DESCRICAO", "VL_SALDO_FINAL"}
        if not required.issubset(set(df.columns)):
            continue

        df_f = filter_eventos_sinistros(df)
        print(f"{p.name}: linhas total={len(df)} | filtradas(eventos/sinistros)={len(df_f)}")

        if df_f.empty:
            continue

        df_f["ValorDespesas"] = df_f["VL_SALDO_FINAL"].apply(to_decimal_br)

        agg = (
            df_f.groupby("REG_ANS", as_index=False)["ValorDespesas"]
            .sum()
        )
        agg["Ano"] = ano
        agg["Trimestre"] = tri

        rows.append(agg)

    if not rows:
        print("Nenhum dado encontrado com o filtro atual.")
        print("Próximo passo: ajustar a regra (descrição/código contábil).")
        return

    out = pd.concat(rows, ignore_index=True)
    out = out[["REG_ANS", "Ano", "Trimestre", "ValorDespesas"]]

    out.to_csv(OUT_AGG, index=False, encoding="utf-8")
    print(f"Gerado: {OUT_AGG}")


if __name__ == "__main__":
    main()
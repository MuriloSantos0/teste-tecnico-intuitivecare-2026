from pathlib import Path
import pandas as pd

RAW = Path("data/raw/Relatorio_cadop.csv")
OUT = Path("data/output/cadop_min.csv")
OUT.parent.mkdir(parents=True, exist_ok=True)

def detect_sep(path: Path) -> str:
    # olha a primeira linha (header) e escolhe o separador mais provável
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        header = f.readline()
    # se tiver mais ';' que ',' no header, é ';'
    return ";" if header.count(";") > header.count(",") else ","

def main():
    if not RAW.exists():
        raise FileNotFoundError(f"Não achei: {RAW}")

    sep = detect_sep(RAW)
    print(f"🔎 Separador detectado: '{sep}'")

    # engine=python é mais tolerante para CSVs "sujos"
    df = pd.read_csv(
        RAW,
        sep=sep,
        dtype=str,
        encoding="utf-8",
        engine="python",
        on_bad_lines="skip"  # pula linhas quebradas (raro, mas pode existir)
    )

    needed = ["REGISTRO_OPERADORA", "CNPJ", "Razao_Social", "Modalidade", "UF"]
    missing = [c for c in needed if c not in df.columns]
    if missing:
        raise RuntimeError(
            f"Colunas não encontradas no CADOP: {missing}\n"
            f"Colunas disponíveis: {list(df.columns)}"
        )

    out = df[needed].copy()
    out = out.rename(
        columns={
            "REGISTRO_OPERADORA": "registro_operadora",
            "CNPJ": "cnpj",
            "Razao_Social": "razao_social",
            "Modalidade": "modalidade",
            "UF": "uf",
        }
    )

    out.to_csv(OUT, index=False, encoding="utf-8")
    print(f"✅ Gerado: {OUT} ({len(out)} linhas)")

if __name__ == "__main__":
    main()

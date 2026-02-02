from __future__ import annotations

import zipfile
from pathlib import Path

import pandas as pd

IN_ENRIQ = Path("data/output/consolidado_enriquecido.csv")
OUT_DIR = Path("data/output")
OUT_DIR.mkdir(parents=True, exist_ok=True)

OUT_AGG = OUT_DIR / "despesas_agregadas.csv"
OUT_ZIP = OUT_DIR / "Teste_Murilo.zip"


def main() -> None:
    if not IN_ENRIQ.exists():
        raise RuntimeError(f"Arquivo não encontrado: {IN_ENRIQ}. Rode o step4 primeiro.")

    df = pd.read_csv(IN_ENRIQ, dtype=str, encoding="utf-8")

    df["ValorDespesas"] = pd.to_numeric(df["ValorDespesas"], errors="coerce").fillna(0.0)

    df["RegistroValido"] = df.get("RegistroValido", "False").astype(str).str.lower() == "true"
    df["RazaoSocial"] = df["RazaoSocial"].fillna("").astype(str).str.strip()
    df["UF"] = df["UF"].fillna("").astype(str).str.strip()

    base = df[(df["RegistroValido"]) & (df["RazaoSocial"] != "") & (df["UF"] != "")].copy()

    g = base.groupby(["RazaoSocial", "UF"], as_index=False)["ValorDespesas"]

    out = g.agg(
        TotalDespesas="sum",
        MediaPorTrimestre="mean",
        DesvioPadrao="std",
    )

    out["DesvioPadrao"] = out["DesvioPadrao"].fillna(0.0)

    out = out.sort_values("TotalDespesas", ascending=False)

    out.to_csv(OUT_AGG, index=False, encoding="utf-8")
    print(f"Gerado: {OUT_AGG}")

    if OUT_ZIP.exists():
        OUT_ZIP.unlink()

    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.write(OUT_AGG, arcname="despesas_agregadas.csv")

    print(f"Gerado: {OUT_ZIP}")


if __name__ == "__main__":
    main()

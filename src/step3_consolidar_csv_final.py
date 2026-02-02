from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional
from decimal import Decimal, InvalidOperation, getcontext

import pandas as pd
import requests

getcontext().prec = 50

CAD_BASE = "https://dadosabertos.ans.gov.br/FTP/PDA/operadoras_de_plano_de_saude_ativas/"

AGG_PATH = Path("data/output/agg_eventos_sinistros_por_reg_ans.csv")
OUT_DIR = Path("data/output")
OUT_DIR.mkdir(parents=True, exist_ok=True)

OUT_CSV = OUT_DIR / "consolidado_despesas.csv"
OUT_ZIP = OUT_DIR / "consolidado_despesas.zip"
OUT_INCONS = OUT_DIR / "inconsistencias.csv"

RAW_DIR = Path("data/raw")
RAW_DIR.mkdir(parents=True, exist_ok=True)

SESSION = requests.Session()
SESSION.headers.update(
    {
        "User-Agent": "IntuitiveCare-Test/2026 (Murilo Santos; python-requests)",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
)


@dataclass(frozen=True)
class RemoteFile:
    name: str
    last_modified: datetime
    url: str


def normalize_digits(x) -> str:
    s = "" if pd.isna(x) else str(x)
    return re.sub(r"\D", "", s)


def to_decimal_br(value) -> Decimal:
    if value is None:
        return Decimal("0")
    s = str(value).strip()
    if s == "" or s.lower() in {"nan", "none"}:
        return Decimal("0")

    s = s.replace("\u00A0", "").replace(" ", "")

    # Se vier em notação científica (ex: 3.4e+32), Decimal entende direto
    try:
        if "e" in s.lower():
            return Decimal(s)
    except Exception:
        pass

    # Formato BR: 1.234.567,89
    s = s.replace(".", "").replace(",", ".")
    try:
        return Decimal(s)
    except InvalidOperation:
        return Decimal("0")


def fetch_html(url: str) -> str:
    r = SESSION.get(url, timeout=60)
    r.raise_for_status()
    return r.text


def parse_index_files(html: str, base_url: str, exts: tuple[str, ...]) -> list[RemoteFile]:
    files: list[RemoteFile] = []
    ext_group = "|".join([re.escape(e.lstrip(".")) for e in exts])
    pattern = re.compile(
        rf'href="(?P<name>[^"]+\.({ext_group}))".*?(?P<dt>\d{{4}}-\d{{2}}-\d{{2}}\s+\d{{2}}:\d{{2}})',
        re.IGNORECASE | re.DOTALL,
    )

    for m in pattern.finditer(html):
        name = m.group("name").strip()
        dt_str = m.group("dt").strip()
        try:
            last_modified = datetime.strptime(dt_str, "%Y-%m-%d %H:%M")
        except ValueError:
            continue

        files.append(RemoteFile(name=name, last_modified=last_modified, url=base_url + name))

    files.sort(key=lambda x: x.last_modified, reverse=True)
    return files


def download(url: str, dest: Path) -> None:
    if dest.exists():
        return
    with SESSION.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)


def try_read_csv(path: Path) -> pd.DataFrame:
    try:
        return pd.read_csv(path, sep=";", engine="python", dtype=str, encoding="utf-8")
    except Exception:
        return pd.read_csv(path, sep=",", engine="python", dtype=str, encoding="utf-8", encoding_errors="ignore")


def ensure_cadastro_csv() -> Path:
    print(f"Listando cadastro em: {CAD_BASE}")
    html = fetch_html(CAD_BASE)

    files = parse_index_files(html, CAD_BASE, exts=(".csv", ".zip"))
    if not files:
        raise RuntimeError("Não encontrei arquivos no diretório de cadastro.")

    chosen = files[0]
    print(f"Cadastro escolhido: {chosen.name} | {chosen.last_modified}")

    dest = RAW_DIR / chosen.name
    download(chosen.url, dest)

    if dest.suffix.lower() == ".csv":
        return dest

    extract_dir = RAW_DIR / dest.stem
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "r") as z:
        z.extractall(extract_dir)

    csvs = list(extract_dir.rglob("*.csv"))
    if not csvs:
        raise RuntimeError("Cadastro veio em ZIP, mas não encontrei CSV dentro.")
    return csvs[0]


def resolve_col(df: pd.DataFrame, options: list[str]) -> Optional[str]:
    cols = {str(c).strip().lower(): c for c in df.columns}
    for opt in options:
        if opt.lower() in cols:
            return cols[opt.lower()]
    return None


def main() -> None:
    if not AGG_PATH.exists():
        raise RuntimeError(f"Arquivo não encontrado: {AGG_PATH}. Rode o step2 primeiro.")

    cad_csv = ensure_cadastro_csv()
    print(f"Lendo cadastro: {cad_csv}")

    cad = try_read_csv(cad_csv)

    col_reg = resolve_col(cad, ["REGISTRO_OPERADORA", "registro_operadora", "registroans", "registro_ans", "reg_ans"])
    col_cnpj = resolve_col(cad, ["CNPJ", "cnpj", "cnpj_operadora"])
    col_razao = resolve_col(cad, ["Razao_Social", "razao_social", "razaosocial", "razão social", "razao social"])
    col_uf = resolve_col(cad, ["UF", "uf"])
    col_mod = resolve_col(cad, ["Modalidade", "modalidade"])

    if not col_reg or not col_cnpj or not col_razao:
        raise RuntimeError(
            "Não consegui identificar RegistroANS/CNPJ/RazaoSocial no cadastro. "
            f"Colunas encontradas: {list(cad.columns)}"
        )

    cad["RegistroANS"] = cad[col_reg].apply(normalize_digits)
    cad["CNPJ"] = cad[col_cnpj].apply(normalize_digits)
    cad["RazaoSocial"] = cad[col_razao].astype(str).fillna("").str.strip()
    cad["UF"] = cad[col_uf].astype(str).fillna("").str.strip() if col_uf else ""
    cad["Modalidade"] = cad[col_mod].astype(str).fillna("").str.strip() if col_mod else ""

    cad_min = cad[["RegistroANS", "CNPJ", "RazaoSocial", "UF", "Modalidade"]].drop_duplicates(subset=["RegistroANS"])

    agg = pd.read_csv(AGG_PATH, dtype=str, encoding="utf-8")
    agg["RegistroANS"] = agg["REG_ANS"].apply(normalize_digits)
    agg["ValorDespesas"] = agg["ValorDespesas"].apply(to_decimal_br)

    merged = agg.merge(cad_min, on="RegistroANS", how="left")

    incons: list[tuple[str, str, str]] = []

    merged["CNPJ"] = merged["CNPJ"].fillna("").astype(str).str.strip()
    valid_cnpj = merged["CNPJ"].str.fullmatch(r"\d{14}")
    sem_match = ~valid_cnpj

    if sem_match.any():
        incons.append(
            (
                "REGISTRO_SEM_MATCH_CADASTRO",
                f"{int(sem_match.sum())} linhas sem match (CNPJ ausente/inválido após join). Mantidas com CNPJ vazio.",
                "consolidacao",
            )
        )
        merged.loc[sem_match, "CNPJ"] = ""
        merged.loc[sem_match, "RazaoSocial"] = ""

    suspeitos = merged["ValorDespesas"] <= 0
    if suspeitos.any():
        incons.append(
            (
                "VALOR_ZERO_OU_NEGATIVO",
                f"{int(suspeitos.sum())} linhas com ValorDespesas <= 0. Mantidas e marcadas no relatório.",
                "consolidacao",
            )
        )

    tmp = merged[merged["CNPJ"].astype(str).str.len() == 14].copy()
    conflitos = tmp.groupby("CNPJ")["RazaoSocial"].nunique(dropna=True)
    qtd_conflitos = int((conflitos > 1).sum())
    if qtd_conflitos > 0:
        incons.append(
            (
                "CNPJ_COM_RAZOES_DIFERENTES",
                f"{qtd_conflitos} CNPJs com mais de uma RazaoSocial no resultado. Mantida a RazaoSocial por linha.",
                "consolidacao",
            )
        )

    final = merged[["CNPJ", "RazaoSocial", "Trimestre", "Ano", "ValorDespesas"]].copy()

    def fmt_money(x) -> str:
        if isinstance(x, Decimal):
            return f"{x:.2f}"
        try:
            return f"{Decimal(str(x)):.2f}"
        except Exception:
            return "0.00"

    final["ValorDespesas"] = final["ValorDespesas"].apply(fmt_money)
    final["Ano"] = final["Ano"].astype(str).str.strip()
    final.to_csv(OUT_CSV, index=False, encoding="utf-8")
    print(f"Gerado: {OUT_CSV}")

    pd.DataFrame(incons, columns=["Tipo", "Detalhe", "Arquivo"]).to_csv(OUT_INCONS, index=False, encoding="utf-8")
    print(f"Gerado: {OUT_INCONS}")

    if OUT_ZIP.exists():
        OUT_ZIP.unlink()
    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.write(OUT_CSV, arcname="consolidado_despesas.csv")
    print(f"Gerado: {OUT_ZIP}")


if __name__ == "__main__":
    main()
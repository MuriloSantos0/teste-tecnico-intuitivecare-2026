from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd
import requests

IN_CONSOLIDADO = Path("data/output/consolidado_despesas.csv")
OUT_DIR = Path("data/output")
OUT_DIR.mkdir(parents=True, exist_ok=True)

OUT_ENRIQ = OUT_DIR / "consolidado_enriquecido.csv"
OUT_VALIDACOES = OUT_DIR / "validacoes.csv"
OUT_INCONS = OUT_DIR / "inconsistencias_parte2.csv"

RAW_DIR = Path("data/raw")
RAW_DIR.mkdir(parents=True, exist_ok=True)

CAD_BASE = "https://dadosabertos.ans.gov.br/FTP/PDA/operadoras_de_plano_de_saude_ativas/"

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


def only_digits(x) -> str:
    s = "" if pd.isna(x) else str(x)
    return re.sub(r"\D", "", s)


def to_float_br(x) -> float:
    s = "" if pd.isna(x) else str(x).strip()
    s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except Exception:
        return 0.0


def is_cnpj_valid(cnpj: str) -> bool:
    cnpj = only_digits(cnpj)

    if len(cnpj) != 14:
        return False

    if cnpj == cnpj[0] * 14:
        return False

    def calc_dv(base: str, weights: list[int]) -> str:
        total = sum(int(d) * w for d, w in zip(base, weights))
        r = total % 11
        dv = 0 if r < 2 else 11 - r
        return str(dv)

    w1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    w2 = [6] + w1

    dv1 = calc_dv(cnpj[:12], w1)
    dv2 = calc_dv(cnpj[:12] + dv1, w2)

    return cnpj[-2:] == dv1 + dv2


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


def read_csv_robust(path: Path) -> pd.DataFrame:
    # tenta ; depois ,
    try:
        return pd.read_csv(path, sep=";", engine="python", dtype=str, encoding="utf-8")
    except Exception:
        return pd.read_csv(path, sep=",", engine="python", dtype=str, encoding="utf-8", encoding_errors="ignore")


def ensure_cadop_csv() -> Path:
    print(f"Listando CADOP em: {CAD_BASE}")
    html = fetch_html(CAD_BASE)

    files = parse_index_files(html, CAD_BASE, exts=(".csv", ".zip"))
    if not files:
        raise RuntimeError("Não encontrei arquivos no diretório do CADOP.")

    chosen = files[0]
    print(f"CADOP escolhido: {chosen.name} | {chosen.last_modified}")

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
        raise RuntimeError("CADOP veio em ZIP, mas não encontrei CSV dentro.")
    return csvs[0]


def resolve_col(df: pd.DataFrame, options: list[str]) -> Optional[str]:
    cols = {str(c).strip().lower(): c for c in df.columns}
    for opt in options:
        if opt.lower() in cols:
            return cols[opt.lower()]
    return None


def main() -> None:
    if not IN_CONSOLIDADO.exists():
        raise RuntimeError(f"Arquivo não encontrado: {IN_CONSOLIDADO}. Rode a Parte 1 antes.")

    df = pd.read_csv(IN_CONSOLIDADO, dtype=str, encoding="utf-8")
    df["CNPJ"] = df["CNPJ"].fillna("").apply(only_digits)
    df["RazaoSocial"] = df["RazaoSocial"].fillna("").astype(str).str.strip()
    df["Ano"] = df["Ano"].astype(str).str.strip()
    df["Trimestre"] = df["Trimestre"].astype(str).str.strip()

    df["ValorDespesas"] = df["ValorDespesas"].apply(to_float_br)

    df["CNPJValido"] = df["CNPJ"].apply(is_cnpj_valid)
    df["ValorPositivo"] = df["ValorDespesas"] > 0
    df["RazaoNaoVazia"] = df["RazaoSocial"].astype(str).str.len() > 0

    def motivos(row) -> str:
        m = []
        if not row["CNPJValido"]:
            m.append("CNPJ_INVALIDO")
        if not row["ValorPositivo"]:
            m.append("VALOR_NAO_POSITIVO")
        if not row["RazaoNaoVazia"]:
            m.append("RAZAO_VAZIA")
        return "|".join(m) if m else ""

    df["MotivosInvalidacao"] = df.apply(motivos, axis=1)
    df["RegistroValido"] = df["MotivosInvalidacao"] == ""

    resumo = pd.DataFrame(
        [
            ("TOTAL_LINHAS", len(df)),
            ("REGISTROS_VALIDOS", int(df["RegistroValido"].sum())),
            ("CNPJ_INVALIDO", int((~df["CNPJValido"]).sum())),
            ("VALOR_NAO_POSITIVO", int((~df["ValorPositivo"]).sum())),
            ("RAZAO_VAZIA", int((~df["RazaoNaoVazia"]).sum())),
        ],
        columns=["Metrica", "Valor"],
    )
    resumo.to_csv(OUT_VALIDACOES, index=False, encoding="utf-8")
    print(f"Gerado: {OUT_VALIDACOES}")

    cad_path = ensure_cadop_csv()
    cad = read_csv_robust(cad_path)

    col_cnpj = resolve_col(cad, ["CNPJ", "cnpj"])
    col_reg = resolve_col(cad, ["REGISTRO_OPERADORA", "registro_operadora", "registroans", "registro_ans", "reg_ans"])
    col_mod = resolve_col(cad, ["Modalidade", "modalidade"])
    col_uf = resolve_col(cad, ["UF", "uf"])

    if not col_cnpj or not col_reg or not col_mod or not col_uf:
        raise RuntimeError(f"Não consegui mapear colunas do CADOP. Colunas encontradas: {list(cad.columns)}")

    cad["CNPJ"] = cad[col_cnpj].apply(only_digits)
    cad["RegistroANS"] = cad[col_reg].apply(only_digits)
    cad["Modalidade"] = cad[col_mod].astype(str).fillna("").str.strip()
    cad["UF"] = cad[col_uf].astype(str).fillna("").str.strip()

    dup_cad = cad.groupby("CNPJ")["RegistroANS"].nunique(dropna=True)
    qtd_dup = int((dup_cad > 1).sum())

    cad_min = cad[["CNPJ", "RegistroANS", "Modalidade", "UF"]].drop_duplicates(subset=["CNPJ"])

    out = df.merge(cad_min, on="CNPJ", how="left")

    incons = []

    sem_match = out["RegistroANS"].isna() & (out["CNPJ"] != "")
    qtd_sem_match = int(sem_match.sum())
    if qtd_sem_match:
        incons.append(("SEM_MATCH_CADOP", f"{qtd_sem_match} linhas sem match no CADOP (join por CNPJ).", "enriquecimento"))

    if qtd_dup:
        incons.append(("CADOP_CNPJ_DUPLICADO", f"{qtd_dup} CNPJs aparecem com mais de um RegistroANS no CADOP.", "enriquecimento"))

    pd.DataFrame(incons, columns=["Tipo", "Detalhe", "Etapa"]).to_csv(OUT_INCONS, index=False, encoding="utf-8")
    print(f"Gerado: {OUT_INCONS}")

    out.to_csv(OUT_ENRIQ, index=False, encoding="utf-8")
    print(f"Gerado: {OUT_ENRIQ}")


if __name__ == "__main__":
    main()

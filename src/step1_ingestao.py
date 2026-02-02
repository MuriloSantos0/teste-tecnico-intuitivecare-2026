from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable, List

import requests

PDA_BASE = "https://dadosabertos.ans.gov.br/FTP/PDA/"
DATASET_FOLDER = "demonstracoes_contabeis/"

RAW_DIR = Path("data/raw")
EXTRACTED_DIR = Path("data/extracted")
RAW_DIR.mkdir(parents=True, exist_ok=True)
EXTRACTED_DIR.mkdir(parents=True, exist_ok=True)

TIMEOUT_HTML = 60
TIMEOUT_DOWNLOAD = 120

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


def fetch_html(url: str) -> str:
    print(f"Abrindo: {url}")
    r = SESSION.get(url, timeout=TIMEOUT_HTML)
    r.raise_for_status()
    return r.text


def parse_year_folders(html: str) -> List[int]:
    years = {int(m.group(1)) for m in re.finditer(r'href="(\d{4})/"', html)}
    return sorted(years)


def parse_zip_files(html: str, base_url: str) -> List[RemoteFile]:
    files: List[RemoteFile] = []

    pattern = re.compile(
        r'href="(?P<name>[^"]+\.zip)".*?(?P<dt>\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2})',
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

    dedup: dict[str, RemoteFile] = {}
    for f in files:
        if f.name not in dedup or f.last_modified > dedup[f.name].last_modified:
            dedup[f.name] = f

    out = list(dedup.values())
    out.sort(key=lambda x: x.last_modified, reverse=True)
    return out


def download_file(url: str, dest: Path) -> None:
    if dest.exists():
        print(f"Já existe: {dest.name} (pulando download)")
        return

    print(f"Baixando: {url}")
    with SESSION.get(url, stream=True, timeout=TIMEOUT_DOWNLOAD) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)


def extract_zip(zip_path: Path, target_dir: Path) -> None:
    print(f"Extraindo: {zip_path.name}")
    target_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path, "r") as z:
        z.extractall(target_dir)


def pick_last_n(files: Iterable[RemoteFile], n: int = 3) -> List[RemoteFile]:
    arr = sorted(files, key=lambda x: x.last_modified, reverse=True)
    return arr[:n]


def main() -> None:
    dataset_url = PDA_BASE + DATASET_FOLDER
    dataset_html = fetch_html(dataset_url)

    years = parse_year_folders(dataset_html)
    if not years:
        raise RuntimeError("Não encontrei pastas de ano dentro do dataset.")

    print(f"Anos encontrados: {years[0]} ... {years[-1]}")

    chosen: List[RemoteFile] = []
    for year in sorted(years, reverse=True):
        year_url = f"{dataset_url}{year}/"
        year_html = fetch_html(year_url)
        zips = parse_zip_files(year_html, year_url)

        if zips:
            print(f"ZIPs em {year}: {len(zips)} (mostrando {min(3, len(zips))} mais recentes)")
            for f in zips[:3]:
                print(f" - {f.name} | {f.last_modified}")

            chosen.extend(zips)
            chosen = pick_last_n(chosen, 3)

        if len(chosen) >= 3:
            break

    if not chosen:
        raise RuntimeError("Não encontrei ZIPs em nenhum ano.")

    print("Selecionados (3 mais recentes no total):")
    for f in chosen:
        print(f" - {f.name} | {f.last_modified}")

    print("Baixando e extraindo...")
    for rf in chosen:
        zip_path = RAW_DIR / rf.name
        download_file(rf.url, zip_path)

        extract_dir = EXTRACTED_DIR / zip_path.stem
        extract_zip(zip_path, extract_dir)

    print("Etapa 1 concluída.")


if __name__ == "__main__":
    main()
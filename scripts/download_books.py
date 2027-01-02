#!/usr/bin/env python3
"""Baixa edições em domínio público da Biblioteca Brasiliana (USP) para o acervo local."""
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode
import json
import re
import subprocess
import time
import unicodedata
import difflib
import os

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "assets" / "books"
SOURCES = {
    "machado-de-assis-historias-sem-data.pdf": "https://digital.bbm.usp.br/bitstream/bbm/4741/1/002056_COMPLETO.pdf",
    "machado-de-assis-esau-e-jaco.pdf": "https://digital.bbm.usp.br/bitstream/bbm/4763/4/45000017798_Output.o.pdf",
    "machado-de-assis-papeis-avulsos.pdf": "https://commons.wikimedia.org/wiki/Special:Redirect/file/Papeis_avulsos_1920.pdf",
    "machado-de-assis-quincas-borba.pdf": "https://commons.wikimedia.org/wiki/Special:Redirect/file/Quincas_Borba.pdf",
    "machado-de-assis-memorias-postumas.pdf": "https://digital.bbm.usp.br/bitstream/bbm/4826/1/002078_COMPLETO.pdf",
    "machado-de-assis-helena.pdf": "https://digital.bbm.usp.br/bitstream/bbm/4827/1/002049_COMPLETO.pdf",
    "machado-de-assis-iaia-garcia.pdf": "https://digital.bbm.usp.br/bitstream/bbm/4775/1/002147_COMPLETO.pdf",

}
MAX_BYTES = 40 * 1024 * 1024
MAX_TOTAL_NEW_BYTES = 250 * 1024 * 1024
COPYRIGHTED_AUTHORS = {"clarice-lispector", "jorge-luis-borges", "simone-de-beauvoir"}

def valid_pdf(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size < 1024 or path.stat().st_size > MAX_BYTES:
        return False
    with path.open("rb") as file:
        if file.read(5) != b"%PDF-":
            return False
        file.seek(max(0, path.stat().st_size - 2048))
        return b"%%EOF" in file.read()

def download(name: str, url: str) -> None:
    target = DEST / name
    if valid_pdf(target):
        print(f"PDF já verificado: {target.relative_to(ROOT)}")
        return
    request = Request(url, headers={"User-Agent": "IBGE-Aprovacao-Library/1.0 (public-domain preservation)"})
    with urlopen(request, timeout=90) as response:
        content_type = response.headers.get("Content-Type", "").lower()
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES or not data.startswith(b"%PDF-") or b"%%EOF" not in data[-2048:]:
        raise RuntimeError(f"Resposta não é um PDF íntegro para {name} (Content-Type: {content_type}; bytes: {len(data)})")
    DEST.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".part")
    temporary.write_bytes(data)
    temporary.replace(target)
    if not valid_pdf(target):
        target.unlink(missing_ok=True)
        raise RuntimeError(f"Falha na verificação final de {name}")
    print(f"PDF instalado: {target.relative_to(ROOT)} ({len(data):,} bytes)")


def catalog_data():
    js = r"""
const fs = require('node:fs');
const vm = require('node:vm');
const context = { window: {} };
vm.runInNewContext(fs.readFileSync(process.argv[1], 'utf8'), context);
process.stdout.write(JSON.stringify(context.window.IBGELibrary));
"""
    raw = subprocess.check_output(["node", "-e", js, str(ROOT / "assets" / "biblioteca.js")], text=True)
    return json.loads(raw)


def norm(value):
    value = unicodedata.normalize("NFKD", str(value or ""))
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def slug_title(value):
    value = norm(value).replace(" ", "-")
    return re.sub(r"-+", "-", value).strip("-")[:90] or "livro"


def wikisource_public_pdf(title, author):
    api = "https://pt.wikisource.org/w/api.php"
    query = '"' + title + '" "' + author + '"'
    params = urlencode({
        "action": "query", "generator": "search", "gsrsearch": query,
        "gsrnamespace": 6, "gsrlimit": 10, "prop": "imageinfo",
        "iiprop": "url|size|extmetadata", "format": "json", "formatversion": 2
    })
    request = Request(api + "?" + params, headers={
        "User-Agent": "HARPe-Library/1.0 (public-domain educational archive)",
        "Accept": "application/json"
    })
    with urlopen(request, timeout=35) as response:
        data = json.loads(response.read().decode("utf-8"))
    target_title, target_author = norm(title), norm(author)
    candidates = []
    for page in data.get("query", {}).get("pages", []):
        page_title = page.get("title", "")
        if not page_title.lower().endswith(".pdf"):
            continue
        imageinfo = (page.get("imageinfo") or [{}])[0]
        metadata = imageinfo.get("extmetadata", {})
        description = metadata.get("ImageDescription", {}).get("value", "")
        license_name = metadata.get("LicenseShortName", {}).get("value", "")
        license_url = metadata.get("LicenseUrl", {}).get("value", "")
        license_text = norm(license_name + " " + license_url)
        desc_text = norm(re.sub(r"<[^>]+>", " ", description))
        page_text = norm(page_title)
        title_match = target_title in page_text or target_title in desc_text
        author_match = target_author in desc_text or target_author in page_text
        public_domain = "public domain" in license_text or "publicdomain" in license_text
        file_url = imageinfo.get("url", "")
        size = imageinfo.get("size", 0)
        if title_match and author_match and public_domain and file_url and size and size <= MAX_BYTES:
            candidates.append((size, file_url, page_title))
    if candidates:
        candidates.sort(key=lambda item: item[0])
        return ("file", candidates[0][1], candidates[0][2])

    # Fallback: export a fully transcluded Wikisource work to PDF.
    params = urlencode({
        "action": "query", "generator": "search", "gsrsearch": title,
        "gsrnamespace": 0, "gsrlimit": 8, "prop": "extracts",
        "explaintext": 1, "exchars": 5000, "format": "json", "formatversion": 2
    })
    request = Request(api + "?" + params, headers={
        "User-Agent": "HARPe-Library/1.0 (public-domain educational archive)",
        "Accept": "application/json"
    })
    with urlopen(request, timeout=35) as response:
        data = json.loads(response.read().decode("utf-8"))
    pages = []
    for page in data.get("query", {}).get("pages", []):
        page_title = page.get("title", "")
        extract = norm(page.get("extract", ""))
        candidate_title = norm(page_title)
        score = difflib.SequenceMatcher(None, target_title, candidate_title).ratio()
        if score >= 0.88 and target_author in extract and ("dominio publico" in extract or "public domain" in extract):
            pages.append((score, page_title))
    if not pages:
        return None
    pages.sort(reverse=True)
    page_title = pages[0][1]
    export_params = urlencode({"format": "pdf", "lang": "pt", "page": page_title.replace(" ", "_")})
    return ("export", "https://ws-export.wmcloud.org/?" + export_params, page_title)


def download_public_domain_catalog():
    library = catalog_data()
    source = ROOT / "assets" / "biblioteca.js"
    js_text = source.read_text(encoding="utf-8")
    match = re.search(r"localPdfs:\s*(\{[\s\S]*?\})\s*,\s*authors:", js_text)
    if not match:
        raise RuntimeError("Não foi possível localizar o mapa localPdfs no catálogo.")
    local_pdfs = library.get("localPdfs", {})
    state_path = DEST / "search_state.json"
    try:
        search_state = json.loads(state_path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        search_state = {"checked": []}
    checked = set(search_state.get("checked", []))
    added_bytes = 0
    added_count = 0
    unavailable = []
    for author in library.get("authors", []):
        slug = author["slug"]
        if slug in COPYRIGHTED_AUTHORS:
            continue
        for title in author.get("books", []):
            key = slug + "|" + title + "|pt"
            existing = local_pdfs.get(key)
            if existing and valid_pdf(ROOT / existing):
                continue
            if key in checked:
                continue
            if added_bytes >= MAX_TOTAL_NEW_BYTES:
                print("Limite de armazenamento incremental atingido; restante ficará para outra execução.")
                break
            try:
                candidate = wikisource_public_pdf(title, author["name"])
                if not candidate:
                    unavailable.append(author["name"] + " — " + title)
                    checked.add(key)
                    time.sleep(0.5)
                    continue
                source_type, url, matched_title = candidate
                request = Request(url, headers={"User-Agent": "HARPe-Library/1.0 (public-domain educational archive)", "Accept": "application/pdf,*/*"})
                with urlopen(request, timeout=180) as response:
                    data = response.read(MAX_BYTES + 1)
                if len(data) > MAX_BYTES or len(data) < 1024 or not data.startswith(b"%PDF-") or b"%%EOF" not in data[-2048:]:
                    print("  PDF ignorado por tamanho/formato inválido:", matched_title)
                    continue
                if added_bytes + len(data) > MAX_TOTAL_NEW_BYTES:
                    print("  PDF excederia o limite incremental:", matched_title)
                    continue
                filename = slug + "-" + slug_title(title) + "-pt.pdf"
                target = DEST / filename
                DEST.mkdir(parents=True, exist_ok=True)
                temporary = target.with_suffix(".pdf.part")
                temporary.write_bytes(data)
                temporary.replace(target)
                if not valid_pdf(target):
                    target.unlink(missing_ok=True)
                    continue
                local_pdfs[key] = "assets/books/" + filename
                added_bytes += len(data)
                added_count += 1
                print(f"PDF público hospedado ({source_type}): {author['name']} — {title} ({len(data):,} bytes)")
                time.sleep(0.5)
            except Exception as exc:
                print(f"  Busca/download não concluído: {author['name']} — {title}: {exc}")
                unavailable.append(author["name"] + " — " + title)
                time.sleep(0.5)
    if added_count:
        encoded = json.dumps(local_pdfs, ensure_ascii=False, indent=2)
        updated = js_text[:match.start(1)] + encoded + js_text[match.end(1):]
        source.write_text(updated, encoding="utf-8")
    state_path.write_text(json.dumps({"checked": sorted(checked)}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Catálogo PDF: {len(local_pdfs)} arquivos mapeados; {added_count} novos PDFs ({added_bytes:,} bytes).")
    print(f"Sem PDF integral público encontrado nesta execução: {len(unavailable)} títulos.")

if __name__ == "__main__":
    for filename, source in SOURCES.items():
        download(filename, source)
    if os.environ.get("HARPE_SEARCH_CATALOG_PDFS") == "1":
        download_public_domain_catalog()

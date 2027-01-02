#!/usr/bin/env python3
"""Baixa edições em domínio público da Biblioteca Brasiliana (USP) para o acervo local."""
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError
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
    "machado-de-assis-dom-casmurro.pdf": "https://commons.wikimedia.org/wiki/Special:Redirect/file/Dom_Casmurro-1899.pdf",
    "jane-austen-pride-and-prejudice-en.pdf": "https://archive.org/download/prideprejudiceno121aust/prideprejudiceno121aust.pdf",
    "jane-austen-emma-en.pdf": "https://archive.org/download/ost-english-158-pdf/158-pdf.pdf",
    "jane-austen-sense-and-sensibility-en.pdf": "https://archive.org/download/sensesensibility131aust/sensesensibility131aust.pdf",
    "jane-austen-mansfield-park-en.pdf": "https://commons.wikimedia.org/wiki/Special:Redirect/file/Mansfield_Park_%28Chapman_%26_Hall%2C_1872%29.pdf",
    "nietzsche-assim-falou-zaratustra-en.pdf": "https://commons.wikimedia.org/wiki/Special:Redirect/file/Thus_spake_Zarathustra_-_a_book_for_all_and_none_%28IA_thusspakezara00nietiala%29.pdf",
    "platao-republica-en.pdf": "https://commons.wikimedia.org/wiki/Special:Redirect/file/The_republic_of_Plato_%28IA_therepublicofpla00plat%29.pdf",
    "maquiavel-principe-en.pdf": "https://upload.wikimedia.org/wikipedia/commons/e/ed/The_Prince_%281810%2C_Byerley%29.pdf",
    "cervantes-dom-quixote-pt.pdf": "https://upload.wikimedia.org/wikipedia/commons/b/ba/O_engenhoso_fidalgo_dom_Quixote_de_la_Mancha.pdf",
    "shakespeare-hamlet-pt.pdf": "https://upload.wikimedia.org/wikipedia/commons/f/f5/William_Shakespeare_-_Hamlet_%28trad._Bulh%C3%A3o_Pato%2C_1879%29.pdf",
    "dostoevsky-crime-and-punishment-en.pdf": "https://upload.wikimedia.org/wikipedia/commons/0/00/Crime_and_punishment._Fyodor_Dostoyevsky._1917_%28IA_crimepunishment1917dost%29.pdf",
    "kant-critique-of-pure-reason-en.pdf": "https://upload.wikimedia.org/wikipedia/commons/5/53/Critique_of_pure_reason_%28IA_critiqueofpurere00kan%29.pdf",
    "tolstoy-war-and-peace-en.pdf": "https://upload.wikimedia.org/wikipedia/commons/e/eb/War_and_Peace_%28IA_ost-english-war-and-peace-by-leo-tolstoy%29.pdf",
    "tolstoy-anna-karenina-en.pdf": "https://archive.org/download/anna-karenina-tolstoy-leo-graf-1828-1910/Anna%20Karenina%20-%20Tolstoy%2C%20Leo%2C%20graf%2C%201828-1910.pdf",
    "augustine-confessions-en.pdf": "https://archive.org/download/cu31924029217309/cu31924029217309.pdf",
    "camilo-amor-de-perdicao-pt.pdf": "https://upload.wikimedia.org/wikipedia/commons/d/dc/Amor_de_Perdi%C3%A7%C3%A3o_%281862%29.pdf",
    "virginia-woolf-mrs-dalloway-en.pdf": "https://upload.wikimedia.org/wikipedia/commons/4/4d/Mrs._Dalloway_-_Virginia_Woolf.pdf",
    "jane-austen-northanger-abbey-en.pdf": "https://upload.wikimedia.org/wikipedia/commons/7/75/Northanger_Abbey_%28IA_bub_gb_IBYCAAAAYAAJ%29.pdf",
    "dante-divine-comedy-en.pdf": "https://upload.wikimedia.org/wikipedia/commons/a/ac/Dante%27s_Divine_comedy_%28IA_dantesdivinecom00caylgoog%29.pdf",
    "jane-austen-persuasion-en.pdf": "https://upload.wikimedia.org/wikipedia/commons/7/77/Persuasion%281818%29_%28IA_in.ernet.dli.2015.526874%29.pdf",
    "virginia-woolf-to-the-lighthouse-en.pdf": "https://upload.wikimedia.org/wikipedia/commons/5/59/To_The_Lighthouse.pdf",
    "virginia-woolf-a-room-of-ones-own-en.pdf": "https://upload.wikimedia.org/wikipedia/commons/f/f0/A_Room_Of_One%27s_Own.pdf",
    "john-locke-two-treatises-en.pdf": "https://upload.wikimedia.org/wikipedia/commons/4/4f/Two_treatises_of_government_by_Iohn_Locke_%28IA_twotreatisesofgo00lock_0%29.pdf",
    "john-locke-essay-human-understanding-en.pdf": "https://upload.wikimedia.org/wikipedia/commons/c/ca/An_essay_concerning_human_understanding_%28IA_essayconcerning00lock%29.pdf",
    "hegel-philosophy-history-en.pdf": "https://upload.wikimedia.org/wikipedia/commons/8/89/The_philosophy_of_history_%28IA_philosophyofhist00hege%29.pdf",
    "dostoevsky-the-idiot-en.pdf": "https://upload.wikimedia.org/wikipedia/commons/c/c0/Dostoevsky_-_The_Idiot%2C_Collected_Edition%2C_1916.pdf",

    "jose-de-alencar-iracema-pt.pdf": "https://digital.bbm.usp.br/bitstream/bbm/4660/1/001783_COMPLETO.pdf",
    "jose-de-alencar-o-guarani-pt.pdf": "https://digital.bbm.usp.br/bitstream/bbm/4655/1/001775_COMPLETO.pdf",
    "lima-barreto-triste-fim-policarpo-pt.pdf": "https://digital.bbm.usp.br/bitstream/bbm/4361/1/001181_COMPLETO.pdf",
    "aluisio-azevedo-o-cortico-pt.pdf": "https://digital.bbm.usp.br/bitstream/bbm/4817/1/002279_COMPLETO.pdf",
    "aluisio-azevedo-o-mulato-pt.pdf": "https://digital.bbm.usp.br/bitstream/bbm/4812/1/002298_COMPLETO.pdf",
    "castro-alves-espumas-flutuantes-pt.pdf": "https://digital.bbm.usp.br/bitstream/bbm/4996/1/000438-1_COMPLETO.pdf",
    "castro-alves-os-escravos-pt.pdf": "https://digital.bbm.usp.br/bitstream/bbm/4952/1/000428_COMPLETO.pdf",
    "alvares-de-azevedo-noite-na-taverna-pt.pdf": "https://digital.bbm.usp.br/bitstream/bbm/5107/1/002303_COMPLETO.pdf",
    "monteiro-lobato-urupes-pt.pdf": "https://digital.bbm.usp.br/bitstream/bbm/8849/1/45000046307_Output.o.pdf",
    "raul-pompeia-o-ateneu-pt.pdf": "https://digital.bbm.usp.br/bitstream/bbm/5000/1/015056_COMPLETO.pdf",
    "mary-shelley-frankenstein-en.pdf": "https://archive.org/download/Frankenstein1818Edition/frank-a5.pdf",
    "lewis-carroll-alices-adventures-in-wonderland-en.pdf": "https://archive.org/download/AlicesAdventuresInWonderland/alice-in-wonderland.pdf",
    "arthur-conan-doyle-adventures-sherlock-holmes-en.pdf": "https://commons.wikimedia.org/wiki/Special:Redirect/file/The_Adventures_of_Sherlock_Holmes.pdf",
    "mark-twain-adventures-tom-sawyer-en.pdf": "https://archive.org/download/adventuresoftoms00twaiiala/adventuresoftoms00twaiiala.pdf",
    "aluisio-azevedo-casa-de-pensao-pt.pdf": "https://digital.bbm.usp.br/bitstream/bbm/4813/1/002286_COMPLETO.pdf",
    "aluisio-azevedo-o-coruja-pt.pdf": "https://digital.bbm.usp.br/bitstream/bbm/4814/1/002289_COMPLETO.pdf",
    "aluisio-azevedo-o-homem-pt.pdf": "https://digital.bbm.usp.br/bitstream/bbm/4893/1/002293_COMPLETO.pdf",
    "euclides-da-cunha-os-sertoes-pt.pdf": "https://digital.bbm.usp.br/bitstream/bbm/5351/1/004518_COMPLETO.pdf",
    "jose-de-alencar-luciola-pt.pdf": "https://digital.bbm.usp.br/bitstream/bbm/4664/1/001797_COMPLETO.pdf",
    "alvares-de-azevedo-lira-dos-vinte-anos-pt.pdf": "https://objdigital.bn.br/objdigital2/Acervo_Digital/Livros_eletronicos/Lira%20dos%20Vinte%20Anos.pdf",
    "jose-de-alencar-ubirajara-pt.pdf": "https://digital.bbm.usp.br/bitstream/bbm/4669/1/000160_COMPLETO.pdf",
    "victor-hugo-os-trabalhadores-do-mar-pt.pdf": "https://digital.bbm.usp.br/bitstream/bbm/4257/1/008071_COMPLETO.pdf",
    "castro-alves-a-cachoeira-de-paulo-afonso-pt.pdf": "https://digital.bbm.usp.br/bitstream/bbm/4546/1/024595_COMPLETO.pdf",
    "castro-alves-gonzaga-revolucao-de-minas-pt.pdf": "https://digital.bbm.usp.br/bitstream/bbm/4918/1/000435_COMPLETO.pdf",
}
MAX_BYTES = 75 * 1024 * 1024
MAX_TOTAL_NEW_BYTES = 250 * 1024 * 1024
MAX_PDF_LINK_SEARCHES_PER_RUN = 80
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
    request = Request(url, headers={
        "User-Agent": "HARPe public-domain library bot/1.0 (+https://github.com/VertyMS/IBGE)",
        "Accept": "application/pdf,application/octet-stream;q=0.9,*/*;q=0.5"
    })
    data = None
    content_type = ""
    for attempt in range(2):
        try:
            with urlopen(request, timeout=25) as response:
                content_type = response.headers.get("Content-Type", "").lower()
                data = response.read(MAX_BYTES + 1)
            break
        except HTTPError as exc:
            retryable = exc.code == 429 or 500 <= exc.code <= 599
            if retryable and attempt < 1:
                delay = 3 * (attempt + 1)
                print(f"Limite/instabilidade da fonte para {name}; nova tentativa em {delay}s.")
                time.sleep(delay)
                continue
            print(f"PDF indisponível nesta fonte; seguindo para os demais: {name}: {exc}")
            return False
        except Exception as exc:
            if attempt < 1:
                delay = 3 * (attempt + 1)
                print(f"Falha temporária em {name}; nova tentativa em {delay}s: {exc}")
                time.sleep(delay)
                continue
            print(f"PDF indisponível nesta fonte; seguindo para os demais: {name}: {exc}")
            return False
    if len(data) > MAX_BYTES or len(data) < 1024 or not data.startswith(b"%PDF-") or b"%%EOF" not in data[-2048:]:
        print(f"Resposta inválida; PDF ignorado e demais fontes serão processadas: {name} (Content-Type: {content_type}; bytes: {len(data)})")
        return False
    DEST.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".part")
    temporary.write_bytes(data)
    temporary.replace(target)
    if not valid_pdf(target):
        target.unlink(missing_ok=True)
        print(f"Falha na verificação final; arquivo descartado: {name}")
        return False
    print(f"PDF instalado: {target.relative_to(ROOT)} ({len(data):,} bytes)")
    return True


def sync_local_pdf_map():
    source = ROOT / "assets" / "biblioteca.js"
    js_text = source.read_text(encoding="utf-8")
    match = re.search(r"localPdfs:\s*(\{[\s\S]*?\})\s*,\s*authors:", js_text)
    if not match:
        raise RuntimeError("Não foi possível localizar o mapa localPdfs no catálogo.")
    local_pdfs = catalog_data().get("localPdfs", {})
    verified = {}
    removed = []
    for key, relative_path in local_pdfs.items():
        path = ROOT / relative_path
        if valid_pdf(path):
            verified[key] = relative_path
        else:
            removed.append(key)
    if removed:
        encoded = json.dumps(verified, ensure_ascii=False, indent=2)
        source.write_text(js_text[:match.start(1)] + encoded + js_text[match.end(1):], encoding="utf-8")
        print(f"Links de PDFs sem arquivo íntegro removidos do catálogo: {len(removed)}")
    print(f"Links locais verificados: {len(verified)}")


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
        description = str(metadata.get("ImageDescription", {}).get("value", "") or "")
        license_name = str(metadata.get("LicenseShortName", {}).get("value", "") or "")
        license_url = str(metadata.get("LicenseUrl", {}).get("value", "") or "")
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

    return None

def download_public_domain_catalog():
    """Discover additional public-domain PDF files and link to their original hosts.

    PDFs are not copied into the Git repository: the repository is already large.
    Only Wikisource files explicitly marked as public domain are added as direct links.
    """
    library = catalog_data()
    source = ROOT / "assets" / "biblioteca.js"
    js_text = source.read_text(encoding="utf-8")
    match = re.search(r"pdfs:\s*(\{[\s\S]*?\})\s*,\s*pdfParts:", js_text)
    if not match:
        raise RuntimeError("Não foi possível localizar o mapa de PDFs externos no catálogo.")
    pdf_links = library.get("pdfs", {})
    local_pdfs = library.get("localPdfs", {})
    state_path = DEST / "search_state.json"
    try:
        search_state = json.loads(state_path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        search_state = {"checked": []}
    checked = set(search_state.get("checked", []))
    added_count = 0
    searches = 0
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
            if key in pdf_links or key in checked:
                continue
            try:
                candidate = wikisource_public_pdf(title, author["name"])
                if candidate:
                    source_type, url, matched_title = candidate
                    pdf_links[key] = url
                    added_count += 1
                    print(f"PDF público encontrado e vinculado (sem cópia no repositório): {author['name']} — {title}: {matched_title}")
                else:
                    unavailable.append(author["name"] + " — " + title)
                checked.add(key)
                searches += 1
                time.sleep(0.5)
                if searches >= MAX_PDF_LINK_SEARCHES_PER_RUN:
                    print("Limite de buscas desta execução atingido; a próxima publicação continuará do ponto salvo.")
                    break
            except Exception as exc:
                print(f"  Busca não concluída; será tentada novamente: {author['name']} — {title}: {exc}")
                time.sleep(1)
        if searches >= MAX_PDF_LINK_SEARCHES_PER_RUN:
            break
    if added_count:
        encoded = json.dumps(pdf_links, ensure_ascii=False, indent=2)
        updated = js_text[:match.start(1)] + encoded + js_text[match.end(1):]
        source.write_text(updated, encoding="utf-8")
    state_path.write_text(json.dumps({"checked": sorted(checked)}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Catálogo PDF: {len(pdf_links)} links externos; {added_count} novos links públicos.")
    print(f"Sem PDF público correspondente no Wikisource nesta execução: {len(unavailable)} títulos.")

if __name__ == "__main__":
    DEST.mkdir(parents=True, exist_ok=True)
    for filename, source in SOURCES.items():
        download(filename, source)
        time.sleep(2)
    if os.environ.get("HARPE_SEARCH_CATALOG_PDFS") == "1":
        download_public_domain_catalog()
    sync_local_pdf_map()

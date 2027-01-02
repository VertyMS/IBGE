#!/usr/bin/env python3
"""Baixa edições em domínio público da Biblioteca Brasiliana (USP) para o acervo local."""
from pathlib import Path
from urllib.request import Request, urlopen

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
MAX_BYTES = 30 * 1024 * 1024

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

if __name__ == "__main__":
    for filename, source in SOURCES.items():
        download(filename, source)

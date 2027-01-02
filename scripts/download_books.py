#!/usr/bin/env python3
"""Baixa edições em domínio público da Biblioteca Brasiliana (USP) para o acervo local."""
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "assets" / "books"
SOURCES = {
    "machado-de-assis-historias-sem-data.pdf": "https://digital.bbm.usp.br/bitstream/bbm/4741/1/002056_COMPLETO.pdf",
    "machado-de-assis-esau-e-jaco.pdf": "https://digital.bbm.usp.br/bitstream/bbm/4763/4/45000017798_Output.o.pdf",
    "machado-de-assis-papeis-avulsos.pdf": "https://machado.mec.gov.br/obra-completa-lista/item/download/29_008edfdf58623bb13d27157722a7281e",
    "machado-de-assis-varias-historias.pdf": "https://machado.mec.gov.br/obra-completa-lista/item/download/26_29eaa69154e158508ef8374fcb50937a",
    "machado-de-assis-quincas-borba.pdf": "https://machado.mec.gov.br/obra-completa-lista/item/download/14_7bbc6c42393beeac1fd963c16d935f40",
    "machado-de-assis-iaia-garcia.pdf": "https://machado.mec.gov.br/obra-completa-lista/item/download/17_bff5cb6c81c213a22c492d69505ac411",
    "machado-de-assis-helena.pdf": "https://machado.mec.gov.br/obra-completa-lista/item/download/18_6eeff49614c4b3fcfa0adbd92c8cdb28",
    "machado-de-assis-memorias-postumas.pdf": "https://machado.mec.gov.br/obra-completa-lista/item/download/16_ff646a924421ea897f27cf6d21e6bb23",
    "machado-de-assis-ressurreicao.pdf": "https://machado.mec.gov.br/obra-completa-lista/item/download/20_f90feea4579f3d4964f49e34dc473155",
}
MAX_BYTES = 30 * 1024 * 1024

def valid_pdf(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size < 1024 or path.stat().st_size > MAX_BYTES:
        return False
    with path.open("rb") as file:
        return file.read(5) == b"%PDF-"

def download(name: str, url: str) -> None:
    target = DEST / name
    if valid_pdf(target):
        print(f"PDF já verificado: {target.relative_to(ROOT)}")
        return
    request = Request(url, headers={"User-Agent": "IBGE-Aprovacao-Library/1.0 (public-domain preservation)"})
    with urlopen(request, timeout=90) as response:
        content_type = response.headers.get("Content-Type", "").lower()
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES or not data.startswith(b"%PDF-"):
        raise RuntimeError(f"Resposta não é um PDF válido para {name} (Content-Type: {content_type}; bytes: {len(data)})")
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

#!/usr/bin/env python3
"""Download verified book-cover thumbnails for the IBGE study library.

Google Books is tried first; Open Library is a fallback. Each downloaded
thumbnail is stored locally under assets/covers and indexed in manifest.json.
"""
from __future__ import annotations

import difflib
import copy
import hashlib
import json
import mimetypes
import re
import subprocess
import time
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "assets" / "biblioteca.js"
COVER_DIR = ROOT / "assets" / "covers"
MANIFEST = COVER_DIR / "manifest.json"
UA = "IBGE-Aprovacao-Library-CoverBot/1.0 (educational catalog)"
MAX_BYTES = 3_000_000
RETRY_GENERATED = '--retry-generated' in sys.argv
FAST_MODE = '--fast' in sys.argv


def catalog_data():
    js = r"""
const fs = require('node:fs');
const vm = require('node:vm');
const context = { window: {} };
vm.runInNewContext(fs.readFileSync(process.argv[1], 'utf8'), context);
process.stdout.write(JSON.stringify(context.window.IBGELibrary));
"""
    raw = subprocess.check_output(["node", "-e", js, str(CATALOG)], text=True)
    return json.loads(raw)


def norm(value):
    value = unicodedata.normalize("NFKD", str(value or ""))
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def title_score(expected, candidate):
    a, b = norm(expected), norm(candidate)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if a in b or b in a:
        return 0.92
    return difflib.SequenceMatcher(None, a, b).ratio()


def author_score(expected, candidates):
    target = norm(expected)
    values = [norm(x) for x in (candidates or [])]
    if not target or not values:
        return 0.0
    return max(1.0 if target == value else difflib.SequenceMatcher(None, target, value).ratio()
               for value in values)


def request_bytes(url, accept="*/*", timeout=5):
    req = Request(url, headers={"User-Agent": UA, "Accept": accept})
    with urlopen(req, timeout=timeout) as response:
        content_type = response.headers.get_content_type()
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("image exceeds size limit")
    if content_type not in ("image/jpeg", "image/png", "image/webp", "image/gif"):
        raise ValueError("unexpected image content type: " + content_type)
    if not (data.startswith(b"\xff\xd8\xff") or data.startswith(b"\x89PNG\r\n\x1a\n")
            or data.startswith(b"RIFF") and data[8:12] == b"WEBP"
            or data.startswith((b"GIF87a", b"GIF89a"))):
        raise ValueError("download is not a recognized image")
    return data, content_type


def get_json(url, timeout=5):
    req = Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def google_candidates(title, author):
    query = 'intitle:"' + title + '" inauthor:"' + author + '"'
    url = "https://www.googleapis.com/books/v1/volumes?" + urlencode(
        {"q": query, "maxResults": 10, "printType": "books", "projection": "lite"}
    )
    try:
        data = get_json(url)
    except Exception as exc:
        print("  Google Books search failed:", exc)
        return []
    ranked = []
    for item in data.get("items", []):
        info = item.get("volumeInfo", {})
        authors = info.get("authors", [])
        ts, aus = title_score(title, info.get("title")), author_score(author, authors)
        links = info.get("imageLinks", {})
        image = links.get("thumbnail") or links.get("smallThumbnail")
        if image and ts == 1.0 and aus >= 0.80:
            ranked.append((ts * 0.65 + aus * 0.35, image.replace("http://", "https://"),
                           info.get("title", ""), authors, "Google Books"))
    return sorted(ranked, reverse=True)


def openlibrary_candidates(title, author):
    url = "https://openlibrary.org/search.json?" + urlencode(
        {"title": title, "author": author, "limit": 12, "fields": "title,author_name,cover_i"}
    )
    try:
        data = get_json(url)
    except Exception as exc:
        print("  Open Library search failed:", exc)
        return []
    ranked = []
    for item in data.get("docs", []):
        authors = item.get("author_name", [])
        ts, aus = title_score(title, item.get("title")), author_score(author, authors)
        cover_id = item.get("cover_i")
        if cover_id and ts == 1.0 and aus >= 0.80:
            image = "https://covers.openlibrary.org/b/id/" + str(cover_id) + "-M.jpg?default=false"
            ranked.append((ts * 0.65 + aus * 0.35, image, item.get("title", ""), authors, "Open Library"))
    return sorted(ranked, reverse=True)


def filename_for(slug, title, extension):
    digest = hashlib.sha1((slug + "|" + title).encode("utf-8")).hexdigest()[:12]
    return slug + "-" + digest + extension


def download_author_portrait(author):
    lang = author.get("wiki_lang", "en")
    url = f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/" + quote(author["wiki"], safe="")
    data = get_json(url, timeout=15)
    thumbnail = data.get("thumbnail") or data.get("originalimage") or {}
    image_url = thumbnail.get("source")
    if not image_url:
        raise ValueError("Wikipedia returned no portrait thumbnail")
    image, content_type = request_bytes(image_url, "image/avif,image/webp,image/apng,image/*,*/*;q=0.8", timeout=10)
    ext = mimetypes.guess_extension(content_type) or ".jpg"
    if ext == ".jpe":
        ext = ".jpg"
    name = filename_for(author["slug"], "portrait", ext)
    (COVER_DIR / name).write_bytes(image)
    return {"path": "assets/covers/" + name, "provider": "Wikipedia", "source_url": image_url, "page": author["wiki"]}

def svg_text(value):
    return str(value).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace(chr(34), '&quot;').replace(chr(39), '&apos;')

def make_cover_placeholder(author, title):
    name = filename_for(author['slug'], title, '.svg')
    words, lines, line = title.split(), [], ''
    for word in words:
        candidate = (line + ' ' + word).strip()
        if len(candidate) > 17 and line:
            lines.append(line); line = word
        else: line = candidate
    if line: lines.append(line)
    text_lines = ''.join('<text x="150" y="' + str(125+i*25) + '" text-anchor="middle" fill="#f4f0e5" font-family="Georgia" font-size="17">' + svg_text(part) + '</text>' for i,part in enumerate(lines[:7]))
    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="300" height="450" viewBox="0 0 300 450"><defs><linearGradient id="g" x2="1" y2="1"><stop stop-color="#344640"/><stop offset="1" stop-color="#788b7d"/></linearGradient></defs><rect width="300" height="450" fill="url(#g)"/><rect x="17" y="17" width="266" height="416" rx="5" fill="none" stroke="#e9e5d8"/><text x="150" y="75" text-anchor="middle" fill="#d9e0d5" font-family="Georgia" font-size="13">BIBLIOTECA</text>' + text_lines + '<text x="150" y="380" text-anchor="middle" fill="#f4f0e5" font-family="Georgia" font-size="13">' + svg_text(author['name']) + '</text><text x="150" y="410" text-anchor="middle" fill="#d9e0d5" font-family="Arial" font-size="9">MINIATURA EDITORIAL</text></svg>'
    (COVER_DIR / name).write_text(svg, encoding='utf-8')
    return {'path': 'assets/covers/' + name, 'provider': 'IBGE Aprovação — miniatura tipográfica', 'generated': True}

def make_portrait_placeholder(author):
    name = filename_for(author['slug'], 'portrait-placeholder', '.svg')
    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="300" height="360" viewBox="0 0 300 360"><rect width="300" height="360" fill="#e4e9df"/><circle cx="150" cy="115" r="58" fill="#9aa99b"/><path d="M42 330c8-91 47-139 108-139s100 48 108 139" fill="#9aa99b"/><text x="150" y="348" text-anchor="middle" font-family="Georgia" font-size="12" fill="#344640">' + svg_text(author['name']) + '</text></svg>'
    (COVER_DIR / name).write_text(svg, encoding='utf-8')
    return {'path': 'assets/covers/' + name, 'provider': 'IBGE Aprovação — retrato ilustrativo', 'generated': True}

def main():
    COVER_DIR.mkdir(parents=True, exist_ok=True)
    library = catalog_data()
    if MANIFEST.exists():
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    else:
        manifest = {"version": 2, "generated_at": None, "covers": {}, "portraits": {}, "missing": [], "missing_portraits": []}
    original_manifest = copy.deepcopy(manifest)
    covers = manifest.setdefault("covers", {})
    portraits = manifest.setdefault("portraits", {})
    missing_portraits = []
    for author in library["authors"]:
        slug = author["slug"]
        current = portraits.get(slug)
        if current and (ROOT / current.get("path", "")).is_file() and not current.get("generated"):
            continue
        if current and current.get("generated"):
            try:
                (ROOT / current["path"]).unlink()
            except OSError:
                pass
            portraits.pop(slug, None)
        try:
            portraits[slug] = download_author_portrait(author)
            print("Portrait saved:", author["name"])
        except Exception as exc:
            portraits[slug] = make_portrait_placeholder(author)
            missing_portraits.append({"author": author["name"], "slug": slug, "error": str(exc), "fallback": "generated illustration"})
            print("Portrait placeholder created:", author["name"], exc)
        time.sleep(0.15)
    missing = []
    downloaded = skipped = 0
    total = sum(len(author.get("books", [])) for author in library["authors"])
    print(f"Preparing local covers for {len(library['authors'])} authors and {total} books.")

    for author in library["authors"]:
        slug, author_name = author["slug"], author["name"]
        author_covers = covers.setdefault(slug, {})
        for index, title in enumerate(author.get("books", []), 1):
            existing = author_covers.get(title)
            if existing and (ROOT / existing.get("path", "")).is_file():
                # Preserve a real catalog cover, but never treat a generated
                # title placeholder as a successful match. Retry those on each
                # run so newly available Google Books/Open Library records can
                # replace them with an actual edition cover.
                if not existing.get("generated") or not RETRY_GENERATED:
                    skipped += 1
                    continue
                try:
                    (ROOT / existing["path"]).unlink()
                except OSError:
                    pass
                author_covers.pop(title, None)
            print(f"[{downloaded + skipped + len(missing) + 1}/{total}] {author_name} — {title}")
            success = False
            for provider_search in ((google_candidates,) if FAST_MODE else (google_candidates, openlibrary_candidates)):
                candidates = provider_search(title, author_name)
                for score, image_url, found_title, found_authors, provider in candidates:
                    try:
                        data, content_type = request_bytes(image_url, "image/avif,image/webp,image/apng,image/*,*/*;q=0.8")
                        ext = mimetypes.guess_extension(content_type) or ".jpg"
                        if ext == ".jpe":
                            ext = ".jpg"
                        name = filename_for(slug, title, ext)
                        path = COVER_DIR / name
                        path.write_bytes(data)
                        author_covers[title] = {
                            "path": "assets/covers/" + name,
                            "provider": provider,
                            "source_url": image_url,
                            "matched_title": found_title,
                            "matched_authors": found_authors,
                            "match_score": round(score, 3),
                        }
                        downloaded += 1
                        success = True
                        print(f"  saved {name} ({provider}, match {score:.2f})")
                        break
                    except Exception as exc:
                        print("  candidate image failed:", exc)
                if success:
                    break
                time.sleep(0.2)
            if not success:
                author_covers[title] = make_cover_placeholder(author, title)
                missing.append({"author": author_name, "slug": slug, "title": title, "fallback": "generated typographic thumbnail"})
                print("  generated title-specific placeholder")
            # Be polite to public catalog APIs.
            time.sleep(0.15)

    manifest["version"] = 2
    manifest["missing"] = missing
    manifest["missing_portraits"] = missing_portraits
    old_compare = copy.deepcopy(original_manifest)
    new_compare = copy.deepcopy(manifest)
    old_compare.pop("generated_at", None)
    new_compare.pop("generated_at", None)
    if new_compare != old_compare:
        manifest["generated_at"] = datetime.now(timezone.utc).isoformat()
        MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("Cover manifest updated.")
    else:
        print("Cover manifest unchanged; no commit needed.")
    found = sum(len(items) for items in covers.values())
    print(f"Cover manifest complete: {found}/{total} local covers; {downloaded} downloaded, {skipped} reused, {len(missing)} missing.")
    expected = sum(len(author.get("books", [])) for author in library["authors"])
    if found != expected:
        raise SystemExit(f"Incomplete cover set: {found}/{expected}.")
    if len(portraits) != len(library["authors"]):
        raise SystemExit(f"Incomplete portrait set: {len(portraits)}/{len(library['authors'])}.")


if __name__ == "__main__":
    main()

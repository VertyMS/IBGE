#!/usr/bin/env python3
"""Download verified book-cover thumbnails for the IBGE study library.

Google Books is tried first; Open Library is a fallback. Each downloaded
thumbnail is stored locally under assets/covers and indexed in manifest.json.
"""
from __future__ import annotations

import difflib
import hashlib
import json
import mimetypes
import re
import subprocess
import time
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


def request_bytes(url, accept="*/*"):
    req = Request(url, headers={"User-Agent": UA, "Accept": accept})
    with urlopen(req, timeout=25) as response:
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


def get_json(url):
    req = Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urlopen(req, timeout=25) as response:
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
        if image and ts >= 0.72 and aus >= 0.58:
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
        if cover_id and ts >= 0.72 and aus >= 0.58:
            image = "https://covers.openlibrary.org/b/id/" + str(cover_id) + "-M.jpg?default=false"
            ranked.append((ts * 0.65 + aus * 0.35, image, item.get("title", ""), authors, "Open Library"))
    return sorted(ranked, reverse=True)


def filename_for(slug, title, extension):
    digest = hashlib.sha1((slug + "|" + title).encode("utf-8")).hexdigest()[:12]
    return slug + "-" + digest + extension


def download_author_portrait(author):
    url = "https://en.wikipedia.org/api/rest_v1/page/summary/" + quote(author["wiki"], safe="")
    data = get_json(url)
    thumbnail = data.get("thumbnail") or data.get("originalimage") or {}
    image_url = thumbnail.get("source")
    if not image_url:
        raise ValueError("Wikipedia returned no portrait thumbnail")
    image, content_type = request_bytes(image_url, "image/avif,image/webp,image/apng,image/*,*/*;q=0.8")
    ext = mimetypes.guess_extension(content_type) or ".jpg"
    if ext == ".jpe":
        ext = ".jpg"
    name = filename_for(author["slug"], "portrait", ext)
    (COVER_DIR / name).write_bytes(image)
    return {"path": "assets/covers/" + name, "provider": "Wikipedia", "source_url": image_url, "page": author["wiki"]}

def main():
    COVER_DIR.mkdir(parents=True, exist_ok=True)
    library = catalog_data()
    if MANIFEST.exists():
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    else:
        manifest = {"version": 2, "generated_at": None, "covers": {}, "portraits": {}, "missing": [], "missing_portraits": []}
    covers = manifest.setdefault("covers", {})
    portraits = manifest.setdefault("portraits", {})
    missing_portraits = []
    for author in library["authors"]:
        slug = author["slug"]
        current = portraits.get(slug)
        if current and (ROOT / current.get("path", "")).is_file():
            continue
        try:
            portraits[slug] = download_author_portrait(author)
            print("Portrait saved:", author["name"])
        except Exception as exc:
            missing_portraits.append({"author": author["name"], "slug": slug, "error": str(exc)})
            print("Portrait unavailable:", author["name"], exc)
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
                skipped += 1
                continue
            print(f"[{downloaded + skipped + len(missing) + 1}/{total}] {author_name} — {title}")
            success = False
            for provider_search in (google_candidates, openlibrary_candidates):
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
                missing.append({"author": author_name, "slug": slug, "title": title})
                print("  no verified cover found")
            # Be polite to public catalog APIs.
            time.sleep(0.15)

    manifest["generated_at"] = datetime.now(timezone.utc).isoformat()
    manifest["version"] = 2
    manifest["missing"] = missing
    manifest["missing_portraits"] = missing_portraits
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    found = sum(len(items) for items in covers.values())
    print(f"Cover manifest complete: {found}/{total} local covers; {downloaded} downloaded, {skipped} reused, {len(missing)} missing.")
    if not found:
        raise SystemExit("No covers were downloaded; refusing to publish an empty cover set.")


if __name__ == "__main__":
    main()

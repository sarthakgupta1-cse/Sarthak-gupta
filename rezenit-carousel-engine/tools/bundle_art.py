"""Bundle the backgrounds listed in config/story.yaml (art: paintings, photos: gym photos).

* Paintings: The Metropolitan Museum of Art's Open Access collection (CC0), ids "met:<objectID>" -> design/art/.
  Check by eye: no nudity, no religious scene, no violence, not a sketch/portrait/object.
* Photos: Wikimedia Commons, ids "commons:<file name>" -> design/photos/. Only public domain, CC0 or CC BY (the
  licence is re-checked here; share-alike, NC and ND are refused). Check by eye: no recognisable faces, no big
  logos. Put the licence and the author in the entry ("license", "credit"); CC BY authors are credited in captions.

Each image is centre-cropped to 4:5 and saved at 1080x1350 as <sha1(id)[:12]>.jpg, so rendering never needs the
network. Every run re-checks all photo licences against Commons, bundled or not. Add the entry with its moods to
config/story.yaml, then run:
    python tools/bundle_art.py
"""
from __future__ import annotations

import io
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rezenit.rendering.story import art_file  # noqa: E402

UA = {"User-Agent": "rezenit-carousel/1.0 (bundling public-domain paintings)"}


def get(url: str, tries: int = 4) -> bytes:
    for k in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90).read()
        except Exception as exc:  # noqa: BLE001
            print(f"   retry {k + 1}: {exc}")
            time.sleep(5 * (k + 1))
    raise RuntimeError(f"download failed: {url}")


ALLOWED = ("CC0", "Public domain", "CC BY 2.0", "CC BY 2.5", "CC BY 3.0", "CC BY 4.0")


def commons_url(name: str, declared: str = "") -> str:
    q = urllib.parse.urlencode({"action": "query", "format": "json", "titles": "File:" + name, "prop": "imageinfo",
                                "iiprop": "url|size|extmetadata", "iiurlwidth": 1920})
    page = next(iter(json.loads(get("https://commons.wikimedia.org/w/api.php?" + q))["query"]["pages"].values()))
    ii = page["imageinfo"][0]
    lic = ii.get("extmetadata", {}).get("LicenseShortName", {}).get("value", "")
    if lic not in ALLOWED:
        raise ValueError(f"commons:{name} has licence {lic!r}; only {ALLOWED} are allowed")
    if lic != declared:     # captions credit photos from the YAML licence, so it must match Commons exactly
        raise ValueError(f"commons:{name}: config/story.yaml says license {declared!r} but Commons says {lic!r}")
    return ii["thumburl"] if ii["width"] > 1920 else ii["url"]


def verify_licences(photos: list[dict]) -> None:
    """Compare every photo's declared licence with Commons (50 files per request, so no rate limiting)."""
    bad = []
    for i in range(0, len(photos), 50):
        chunk = {"File:" + p["file"].partition(":")[2]: p for p in photos[i:i + 50]}
        q = urllib.parse.urlencode({"action": "query", "format": "json", "titles": "|".join(chunk),
                                    "prop": "imageinfo", "iiprop": "extmetadata"})
        data = json.loads(get("https://commons.wikimedia.org/w/api.php?" + q))["query"]
        names = {n["to"]: n["from"] for n in data.get("normalized", [])}
        for page in data["pages"].values():
            p = chunk[names.get(page["title"], page["title"])]
            lic = ((page.get("imageinfo") or [{}])[0].get("extmetadata", {}).get("LicenseShortName", {})
                   .get("value", "missing"))
            if lic not in ALLOWED or lic != p.get("license"):
                bad.append(f"{p['file']}: config/story.yaml says {p.get('license')!r}, Commons says {lic!r}")
    if bad:
        raise SystemExit("licence check failed:\n  " + "\n  ".join(bad))
    print(f"licences ok: {len(photos)} photos match Wikimedia Commons")


def source_url(art_id: str, declared_license: str = "") -> str:
    kind, _, ref = art_id.partition(":")
    if kind == "commons":
        return commons_url(ref, declared_license)
    if kind != "met":
        raise ValueError(f"unsupported art id {art_id!r}")
    obj = json.loads(get(f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{ref}"))
    if not obj.get("isPublicDomain") or not obj.get("primaryImage"):
        raise ValueError(f"{art_id} is not an open-access image")
    return obj["primaryImage"]


def main() -> None:
    cfg = yaml.safe_load(open(ROOT / "config" / "story.yaml", encoding="utf-8"))
    verify_licences(cfg.get("photos", []))   # every photo, bundled or not: captions credit from the YAML licence
    for a in cfg.get("art", []) + cfg.get("photos", []):
        out = art_file(a["file"])
        out.parent.mkdir(parents=True, exist_ok=True)
        if out.exists():
            continue
        im = Image.open(io.BytesIO(get(source_url(a["file"], a.get("license", ""))))).convert("RGB")
        w, h = im.size
        r = 1080 / 1350
        if w / h > r:
            nw = int(h * r)
            im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
        else:
            nh = int(w / r)
            im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
        note = " (upscaled)" if im.size[0] < 1080 else ""
        im.resize((1080, 1350), Image.LANCZOS).save(out, quality=80, optimize=True, progressive=True)
        print(f"ok  {a['file']}  {a.get('name', '')}{note}")
        time.sleep(0.5)


if __name__ == "__main__":
    main()

"""Bundle the paintings listed in config/story.yaml into design/art/.

Paintings come from The Metropolitan Museum of Art's Open Access collection (CC0, public domain), ids "met:<objectID>".
Each image is centre-cropped to 4:5 and saved at 1080x1350 as design/art/<sha1(id)[:12]>.jpg, so rendering never
needs the network. To add paintings: find the object on metmuseum.org (filter: Open Access), check it by eye (no
nudity, no religious scene, no violence, not a sketch/portrait/object), add it to config/story.yaml with its moods,
then run:
    python tools/bundle_art.py
"""
from __future__ import annotations

import io
import json
import sys
import time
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


def source_url(art_id: str) -> str:
    kind, _, ref = art_id.partition(":")
    if kind != "met":
        raise ValueError(f"unsupported art id {art_id!r}")
    obj = json.loads(get(f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{ref}"))
    if not obj.get("isPublicDomain") or not obj.get("primaryImage"):
        raise ValueError(f"{art_id} is not an open-access image")
    return obj["primaryImage"]


def main() -> None:
    cfg = yaml.safe_load(open(ROOT / "config" / "story.yaml", encoding="utf-8"))
    art_file(cfg["art"][0]["file"]).parent.mkdir(parents=True, exist_ok=True)
    for a in cfg["art"]:
        out = art_file(a["file"])
        if out.exists():
            continue
        im = Image.open(io.BytesIO(get(source_url(a["file"])))).convert("RGB")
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
        print(f"ok  {a['file']}  {a['name']}{note}")
        time.sleep(0.5)


if __name__ == "__main__":
    main()

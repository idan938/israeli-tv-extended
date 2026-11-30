#!/usr/bin/env python3
"""Build the static Stremio/Nuvio addon "ערוצים מעודכנים עידן".

Reads data/israeltvplus.m3u - the IsraelTV+ playlist after filtering out
paid-platform (FreeTV) and unauthorized-restream sources - and writes a
one-catalog live-TV addon under <out>. Additive only; nothing is removed
from other addons. Streams are public HLS links; nothing is re-hosted.
"""
import argparse
import collections
import json
import re
from pathlib import Path

ROOT = Path(__file__).parent
ID_PREFIX = "upd_"
CATALOG_ID = "updated_il"
ADDON_NAME = "ערוצים מעודכנים עידן"

MANIFEST = {
    "id": "community.idan.updated.channels",
    "version": "1.1.0",
    "name": ADDON_NAME,
    "description": "רשימת הערוצים המעודכנת של עידן, ממקור IsraelTV+ (ערוצים חינמיים ממקורות פתוחים בלבד). חלק מהערוצים מוגבלים לישראל.",
    "resources": ["catalog", "meta", "stream"],
    "types": ["tv"],
    "idPrefixes": [ID_PREFIX],
    "behaviorHints": {"configurable": False},
}

ATTR_RE = re.compile(r'([\w-]+)="([^"]*)"')
QUALITY_RE = re.compile(r"\s*\((\d+p)\)")
VARIANT_RE = re.compile(r"_(hevc|subs|src\d+)$")
VARIANT_LABELS = {"hevc": "HEVC", "subs": "כתוביות"}


def parse_m3u(text):
    entry = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#EXTINF"):
            attrs = dict(ATTR_RE.findall(line))
            rest = ATTR_RE.sub("", line)
            title = rest.split(",", 1)[1].strip() if "," in rest else attrs.get("tvg-name", "")
            entry = {"attrs": attrs, "title": title, "headers": {}}
        elif line.startswith("#EXTVLCOPT:") and entry is not None:
            key, _, value = line[len("#EXTVLCOPT:"):].partition("=")
            if key == "http-user-agent":
                entry["headers"]["User-Agent"] = value
            elif key == "http-referrer":
                entry["headers"]["Referer"] = value
        elif not line.startswith("#") and entry is not None:
            entry["url"] = line
            yield entry
            entry = None


ISRAELI_GROUPS = {"ערוצי ישראל", "סדרות לצפייה ישירה", "מסורת וקהילה", "ילדים ונוער (בעברית)"}
ISRAELI_TITLES = {"ערוץ הריאליטי הישראלי HD", "ערוץ ספורט 5 4K UHD", "ספורט 5 – שידור חי", "רדיוס 100FM – אולפן וידאו HD"}


def entry_section(e):
    """0 = Israeli TV, 1 = radio, 2 = world (user-requested catalog order)."""
    g = e["attrs"].get("group-title", "")
    u = e["url"]
    if ("רדיו" in g) or ("radios-audio" in u) or ("cast.breslevforyou.co.il" in u) or re.search(r":\d+/stream$", u):
        return 1
    if g in ISRAELI_GROUPS or e["title"] in ISRAELI_TITLES:
        return 0
    return 2


def slugify(text):
    return re.sub(r"[^a-z0-9\u0590-\u05ff]+", "", text.lower()) or "channel"


def clean_name(title):
    return QUALITY_RE.sub("", title).strip()


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def build(entries):
    channels = {}
    seen_urls = set()
    for idx, e in enumerate(entries):
        e["idx"] = idx
        e["section"] = entry_section(e)
        url = e["url"]
        if url in seen_urls:
            continue
        seen_urls.add(url)
        attrs = e["attrs"]
        raw = attrs.get("tvg-id", "").split("@")[0]
        m = VARIANT_RE.search(raw)
        base, variant = (raw[:m.start()], m.group(1)) if m else (raw, None)
        canon = base or clean_name(attrs.get("tvg-name") or e["title"])
        cid = ID_PREFIX + slugify(canon)
        genres = [g.strip() for g in attrs.get("group-title", "").split(";") if g.strip()] or ["אחר"]
        ch = channels.get(cid)
        if ch is None:
            ch = channels[cid] = {
                "id": cid,
                "name": attrs.get("tvg-name") or clean_name(e["title"]),
                "logo": attrs.get("tvg-logo") or "",
                "genres": (["רדיו"] + genres) if e["section"] == 1 else genres,
                "section": e["section"],
                "order": idx,
                "streams": [],
            }
        q = QUALITY_RE.search(e["title"])
        ch["streams"].append({
            "url": url,
            "variant": variant,
            "quality": q.group(1) if q else None,
            "headers": e["headers"],
        })
    return sorted(channels.values(), key=lambda c: (c["section"], c["order"]))


def stremio_stream(s, idx):
    details = ["IsraelTV+", VARIANT_LABELS.get(s["variant"]), s["quality"]]
    stream = {"url": s["url"], "name": f"מקור {idx + 1}",
              "title": " · ".join(x for x in details if x)}
    if s["url"].startswith("http://") or s["headers"]:
        stream["behaviorHints"] = {"notWebReady": True}
        if s["headers"]:
            stream["behaviorHints"]["proxyHeaders"] = {"request": s["headers"]}
    return stream


def build_into(out):
    out = Path(out)
    text = (ROOT / "data" / "israeltvplus.m3u").read_text(encoding="utf-8")
    channels = build(parse_m3u(text))

    genres = sorted({g for ch in channels for g in ch["genres"]})
    manifest = dict(MANIFEST)
    manifest["catalogs"] = [{
        "type": "tv",
        "id": CATALOG_ID,
        "name": ADDON_NAME,
        "extra": [{"name": "genre", "options": genres, "isRequired": False}],
    }]
    write_json(out / "manifest.json", manifest)
    write_json(out / "catalog" / "tv" / f"{CATALOG_ID}.json",
               {"metas": [{"id": c["id"], "type": "tv", "name": c["name"],
                           "poster": c["logo"], "posterShape": "square",
                           "logo": c["logo"], "genres": c["genres"]} for c in channels]})
    for g in genres:
        write_json(out / "catalog" / "tv" / CATALOG_ID / f"genre={g}.json",
                   {"metas": [{"id": c["id"], "type": "tv", "name": c["name"],
                               "poster": c["logo"], "posterShape": "square",
                               "logo": c["logo"], "genres": c["genres"]}
                              for c in channels if g in c["genres"]]})
    for ch in channels:
        n = len(ch["streams"])
        meta = {"id": ch["id"], "type": "tv", "name": ch["name"],
                "poster": ch["logo"], "posterShape": "square", "logo": ch["logo"],
                "background": ch["logo"], "genres": ch["genres"],
                "description": f"{ch['name']} — שידור חי. {n} מקורות."}
        write_json(out / "meta" / "tv" / f"{ch['id']}.json", {"meta": meta})
        write_json(out / "stream" / "tv" / f"{ch['id']}.json",
                   {"streams": [stremio_stream(s, i) for i, s in enumerate(ch["streams"])]})
    print(f"Built {len(channels)} channels, {sum(len(c['streams']) for c in channels)} streams, {len(genres)} genres -> {out}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="dist/updated")
    args = ap.parse_args()
    build_into(args.out)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Build a static Stremio/Nuvio VOD addon for the public Nostalgix YouTube channel.

Reads data/nostalgix.json (series playlists -> ordered YouTube videos) and
writes manifest/catalog/meta/stream JSON files under <out>/nostalgix.
Streams reference the public YouTube videos by ytId; nothing is downloaded
or re-hosted.
"""
import argparse, json, sys
from pathlib import Path

ROOT = Path(__file__).parent
MANIFEST = {
    "id": "community.nostalgix.he",
    "version": "1.0.0",
    "name": "Nostalgix — מצוירי ילדות בעברית",
    "description": "סדרות מצוירות מתורגמות משנות ה-80 וה-90 מהערוץ הציבורי Nostalgix ביוטיוב. חינם, מתעדכן.",
    "resources": ["catalog", "meta", "stream"],
    "types": ["series"],
    "idPrefixes": ["nx_"],
    "catalogs": [{"type": "series", "id": "nostalgix", "name": "Nostalgix"}],
    "behaviorHints": {"configurable": False},
}
THUMB = "https://i.ytimg.com/vi/{}/hqdefault.jpg"


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="dist/nostalgix")
    args = ap.parse_args()
    out = Path(args.out)

    series = json.loads((ROOT / "data" / "nostalgix.json").read_text(encoding="utf-8"))
    if not series:
        raise SystemExit("no Nostalgix data; refusing to publish an empty addon")

    write_json(out / "manifest.json", MANIFEST)
    metas = []
    n_episodes = 0
    for s in series:
        sid = f"nx_{s['playlist']}"
        vids = s["videos"]
        metas.append({"id": sid, "type": "series", "name": s["title"],
                      "poster": THUMB.format(vids[0]["id"]), "posterShape": "landscape",
                      "genres": ["מצוירים", "ילדים", "נוסטלגיה"]})
        videos = []
        for i, v in enumerate(vids, 1):
            vid = f"nx_{v['id']}"
            videos.append({"id": vid, "title": v["title"] or f"פרק {i}",
                           "season": 1, "episode": i, "thumbnail": THUMB.format(v["id"])})
            n_episodes += 1
        write_json(out / "meta" / "series" / f"{sid}.json",
                   {"meta": {**metas[-1], "background": THUMB.format(vids[0]["id"]),
                             "description": f"{s['title']} — {len(vids)} פרקים, מהערוץ הציבורי Nostalgix ביוטיוב.",
                             "videos": videos}})
    write_json(out / "catalog" / "series" / "nostalgix.json", {"metas": metas})
    for yid in {v["id"] for s in series for v in s["videos"]}:
        write_json(out / "stream" / "series" / f"nx_{yid}.json",
                   {"streams": [{"ytId": yid, "name": "YouTube", "title": "Nostalgix · YouTube (חינם)"}]})
    print(f"Nostalgix addon: {len(series)} series, {n_episodes} episode entries -> {out}/")


if __name__ == "__main__":
    main()

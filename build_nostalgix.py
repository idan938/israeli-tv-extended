#!/usr/bin/env python3
"""Build a static Stremio/Nuvio VOD addon for the public Nostalgix YouTube channels.

Reads data/nostalgix.json and data/nostalgix2.json, each:
  {"uploads":  [{id,title}, ...],            # every video on the channel's Videos tab
   "playlists":[{playlist,title,videos:[{id,title}]}, ...]}
and writes manifest/catalog/meta/stream JSON under <out>.

Rules (kept on every build, including scheduled rebuilds):
- Only videos that appear in the channel's own Videos tab are published;
  unlisted, deleted/private or third-party playlist entries are dropped.
- No duplicate episodes inside one series; empty series are dropped.
- A catch-all "כל הסרטונים" series per channel always contains every upload.
- Channel 1 keeps its existing nx_ ids; channel 2 uses nx2_ ids and gets its
  own catalog row.
Streams reference the public YouTube videos by ytId; nothing is downloaded
or re-hosted.
"""
import argparse, json
from pathlib import Path

ROOT = Path(__file__).parent
MANIFEST = {
    "id": "community.nostalgix.he",
    "version": "1.2.0",
    "name": "Nostalgix — מצוירי ילדות בעברית",
    "description": "כל הסדרות והסרטונים מהערוצים הציבוריים Nostalgix ו-Nostalgix 2 ביוטיוב: מצוירים מתורגמים משנות ה-80 וה-90. חינם.",
    "resources": ["catalog", "meta", "stream"],
    "types": ["series"],
    "idPrefixes": ["nx_", "nx2_"],
    "catalogs": [
        {"type": "series", "id": "nostalgix", "name": "Nostalgix"},
        {"type": "series", "id": "nostalgix2", "name": "Nostalgix 2"},
    ],
    "behaviorHints": {"configurable": False},
}
THUMB = "https://i.ytimg.com/vi/{}/hqdefault.jpg"
BAD_TITLES = {"[private video]", "[deleted video]"}

CHANNELS = [
    {"data": "nostalgix.json", "catalog": "nostalgix", "prefix": "nx_", "desc": "Nostalgix",
     "all_id": "nx_all_uploads", "all_title": "Nostalgix — כל הסרטונים"},
    {"data": "nostalgix2.json", "catalog": "nostalgix2", "prefix": "nx2_", "desc": "Nostalgix 2",
     "all_id": "nx2_all_uploads", "all_title": "Nostalgix 2 — כל הסרטונים"},
]


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def ok_title(t):
    t = (t or "").strip()
    return t and t.lower() not in BAD_TITLES


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="dist/nostalgix")
    args = ap.parse_args()
    out = Path(args.out)

    write_json(out / "manifest.json", MANIFEST)
    summary = []
    for ch in CHANNELS:
        data = json.loads((ROOT / "data" / ch["data"]).read_text(encoding="utf-8"))
        prefix = ch["prefix"]
        uploads = [v for v in data["uploads"] if ok_title(v.get("title"))]
        upload_ids = {v["id"] for v in uploads}
        if not uploads:
            raise SystemExit(f"no channel uploads in {ch['data']}; refusing to publish")

        series_list = []
        for pl in data["playlists"]:
            seen, vids = set(), []
            for v in pl["videos"]:
                if v["id"] in seen or v["id"] not in upload_ids or not ok_title(v.get("title")):
                    continue
                seen.add(v["id"])
                vids.append(v)
            if vids:
                series_list.append((f"{prefix}{pl['playlist']}", pl["title"], vids))
        series_list.insert(0, (ch["all_id"], ch["all_title"], uploads))

        metas = []
        for sid, title, vids in series_list:
            meta = {"id": sid, "type": "series", "name": title,
                    "poster": THUMB.format(vids[0]["id"]), "posterShape": "landscape",
                    "genres": ["מצוירים", "ילדים", "נוסטלגיה"]}
            metas.append({k: meta[k] for k in ("id", "type", "name", "poster", "posterShape", "genres")})
            videos = []
            for i, v in enumerate(vids, 1):
                videos.append({"id": f"{prefix}{v['id']}", "title": v["title"], "season": 1,
                               "episode": i, "thumbnail": THUMB.format(v["id"])})
            write_json(out / "meta" / "series" / f"{sid}.json",
                       {"meta": {**meta, "background": THUMB.format(vids[0]["id"]),
                                 "description": f"{title} — {len(vids)} פרקים, מהערוץ הציבורי {ch['desc']} ביוטיוב.",
                                 "videos": videos}})
        write_json(out / "catalog" / "series" / f"{ch['catalog']}.json", {"metas": metas})
        for yid in upload_ids:
            write_json(out / "stream" / "series" / f"{prefix}{yid}.json",
                       {"streams": [{"ytId": yid, "name": "YouTube",
                                     "title": f"{ch['desc']} · YouTube (חינם)"}]})
        uncovered = upload_ids - {v["id"] for _, _, vids in series_list[1:] for v in vids}
        summary.append(f"{ch['desc']}: {len(series_list)} series (incl. all-videos), "
                       f"{sum(len(v) for _,_,v in series_list)} episode entries, {len(upload_ids)} streams. "
                       f"Playlist-covered {len(upload_ids)-len(uncovered)}, all-videos covers the rest ({len(uncovered)}).")
    print("\n".join(summary))


if __name__ == "__main__":
    main()

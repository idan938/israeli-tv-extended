#!/usr/bin/env python3
"""Build a static Stremio/Nuvio VOD addon for the public Nostalgix YouTube channel.

Reads data/nostalgix.json:
  {"uploads":  [{id,title}, ...],            # every video on the channel's Videos tab
   "playlists":[{playlist,title,videos:[{id,title}]}, ...]}
and writes manifest/catalog/meta/stream JSON under <out>.

Rules (kept on every build, including scheduled rebuilds):
- Only videos that appear in the channel's own Videos tab are published;
  unlisted, deleted/private or third-party playlist entries are dropped.
- No duplicate episodes inside one series; empty series are dropped.
- A catch-all "כל הסרטונים" series always contains every channel upload.
Streams reference the public YouTube videos by ytId; nothing is downloaded
or re-hosted.
"""
import argparse, json
from pathlib import Path

ROOT = Path(__file__).parent
MANIFEST = {
    "id": "community.nostalgix.he",
    "version": "1.1.0",
    "name": "Nostalgix — מצוירי ילדות בעברית",
    "description": "כל הסדרות והסרטונים מהערוץ הציבורי Nostalgix ביוטיוב: מצוירים מתורגמים משנות ה-80 וה-90. חינם.",
    "resources": ["catalog", "meta", "stream"],
    "types": ["series"],
    "idPrefixes": ["nx_"],
    "catalogs": [{"type": "series", "id": "nostalgix", "name": "Nostalgix"}],
    "behaviorHints": {"configurable": False},
}
THUMB = "https://i.ytimg.com/vi/{}/hqdefault.jpg"
BAD_TITLES = {"[private video]", "[deleted video]"}
ALL_ID = "nx_all_uploads"
ALL_TITLE = "Nostalgix — כל הסרטונים"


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

    data = json.loads((ROOT / "data" / "nostalgix.json").read_text(encoding="utf-8"))
    uploads = [v for v in data["uploads"] if ok_title(v.get("title"))]
    upload_ids = {v["id"] for v in uploads}
    if not uploads:
        raise SystemExit("no channel uploads in data; refusing to publish an empty addon")

    series_list = []
    for pl in data["playlists"]:
        seen, vids = set(), []
        for v in pl["videos"]:
            if v["id"] in seen or v["id"] not in upload_ids or not ok_title(v.get("title")):
                continue
            seen.add(v["id"])
            vids.append(v)
        if vids:
            series_list.append((f"nx_{pl['playlist']}", pl["title"], vids))
    series_list.insert(0, (ALL_ID, ALL_TITLE, uploads))

    write_json(out / "manifest.json", MANIFEST)
    used_ids = set()
    metas = []
    for sid, title, vids in series_list:
        meta = {"id": sid, "type": "series", "name": title,
                "poster": THUMB.format(vids[0]["id"]), "posterShape": "landscape",
                "genres": ["מצוירים", "ילדים", "נוסטלגיה"]}
        metas.append({k: meta[k] for k in ("id", "type", "name", "poster", "posterShape", "genres")})
        videos = []
        for i, v in enumerate(vids, 1):
            videos.append({"id": f"nx_{v['id']}", "title": v["title"], "season": 1,
                           "episode": i, "thumbnail": THUMB.format(v["id"])})
            used_ids.add(v["id"])
        write_json(out / "meta" / "series" / f"{sid}.json",
                   {"meta": {**meta, "background": THUMB.format(vids[0]["id"]),
                             "description": f"{title} — {len(vids)} פרקים, מהערוץ הציבורי Nostalgix ביוטיוב.",
                             "videos": videos}})
    write_json(out / "catalog" / "series" / "nostalgix.json", {"metas": metas})
    for yid in upload_ids:
        write_json(out / "stream" / "series" / f"nx_{yid}.json",
                   {"streams": [{"ytId": yid, "name": "YouTube", "title": "Nostalgix · YouTube (חינם)"}]})
    uncovered = upload_ids - {v["id"] for _, _, vids in series_list[1:] for v in vids}
    print(f"Nostalgix addon: {len(series_list)} series (incl. all-videos), "
          f"{sum(len(v) for _,_,v in series_list)} episode entries, {len(upload_ids)} streams. "
          f"Uploads covered by playlists: {len(upload_ids)-len(uncovered)}; all-videos covers the rest ({len(uncovered)}).")


if __name__ == "__main__":
    main()

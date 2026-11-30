#!/usr/bin/env python3
"""Build a static Stremio/Nuvio VOD addon ("ניסוי") for Kan's official free VOD.

Reads data/kan11.json and data/kankids.json, each {"episodes":[...]}:
  kan11:   {p:"p-12832", s:"s1", e:"1117753", title, u, poster}
  kankids: {slug, s:"s5", e:"1006436", url, title, u, poster}
and writes manifest/catalog/meta/stream JSON under <out>.

Rules (kept on every build, including scheduled rebuilds):
- Only episodes with a stream URL and a non-empty title are published.
- No duplicate episodes inside one series; series with no episodes are dropped.
- Stream URLs are normalized to the r.il.cdn-redge.media host (same path).
- Streams are public HLS links to Kan's own CDN; nothing is downloaded or
  re-hosted. Kan geo-restricts kan-11 playback to Israel.
"""
import argparse, collections, html, json, re
from pathlib import Path

ROOT = Path(__file__).parent
REDGE = "r.il.cdn-redge.media"
MANIFEST = {
    "id": "community.nisuy.kan.he",
    "version": "1.1.0",
    "name": "ניסוי",
    "description": "סדרות ותוכניות מה-VOD החינמי והרשמי של כאן (תאגיד השידור הציבורי): כאן 11 וכאן חינוכית. ניגון מוגבל לישראל.",
    "resources": ["catalog", "meta", "stream"],
    "types": ["series"],
    "idPrefixes": ["kan_", "kk_", "itp_"],
    "catalogs": [
        {"type": "series", "id": "kan11", "name": "כאן 11"},
        {"type": "series", "id": "kankids", "name": "כאן חינוכית"},
        {"type": "series", "id": "itpvod", "name": "אוסף IsraelTV+ (כאן)"},
    ],
    "behaviorHints": {"configurable": False},
}
EPNUM = re.compile(r"פרק\s+(\d+)")


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def norm_url(u):
    u = (u or "").strip()
    if not u:
        return ""
    path = u.split("://", 1)[-1]
    path = path[path.index("/"):]
    return "https://" + REDGE + path


def series_title(t):
    t = (t or "").split("|")[0].strip()
    return re.sub(r"\s*-\s*כאן 11.*$", "", t).strip()


def build_channel(out, episodes, prefix, sid_fn, catalog_id):
    series = {}
    for ep in episodes:
        title = html.unescape((ep.get("title") or "").strip())
        url = norm_url(ep.get("u"))
        if not title or not url:
            continue
        sid = sid_fn(ep)
        series.setdefault(sid, []).append({**ep, "title": title, "u": url})
    metas = []
    n_streams = 0
    for sid, eps in sorted(series.items()):
        seen = set()
        videos = []
        def key(ep):
            m = EPNUM.search(ep["title"])
            return (int(ep["s"][1:]), int(m.group(1)) if m else 9999, ep["e"])
        for i, ep in enumerate(sorted(eps, key=key), 1):
            if ep["e"] in seen:
                continue
            seen.add(ep["e"])
            season = int(ep["s"][1:])
            m = EPNUM.search(ep["title"])
            eid = f"{prefix}{ep['e']}"
            videos.append({"id": eid, "title": ep["title"], "season": season,
                           "episode": int(m.group(1)) if m else i,
                           "thumbnail": ep.get("poster") or ""})
            write_json(out / "stream" / "series" / f"{eid}.json",
                       {"streams": [{"url": ep["u"], "name": "כאן",
                                     "title": "כאן · HLS רשמי (חינם)"}]})
            n_streams += 1
        if not videos:
            continue
        prefixes = collections.Counter(series_title(e["title"]) for e in eps if series_title(e["title"]))
        stitle = prefixes.most_common(1)[0][0] if prefixes else series_title(eps[0]["title"])
        poster = next((e.get("poster") for e in eps if e.get("poster")), "")
        meta = {"id": sid, "type": "series", "name": stitle or sid,
                "poster": poster, "posterShape": "landscape",
                "genres": ["כאן"]}
        metas.append({k: meta[k] for k in ("id", "type", "name", "poster", "posterShape", "genres")})
        write_json(out / "meta" / "series" / f"{sid}.json",
                   {"meta": {**meta, "background": poster,
                             "description": f"{stitle} — {len(videos)} פרקים, מה-VOD החינמי של כאן.",
                             "videos": videos}})
    write_json(out / "catalog" / "series" / f"{catalog_id}.json", {"metas": metas})
    return metas, n_streams


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="dist/kan")
    args = ap.parse_args()
    out = Path(args.out)
    write_json(out / "manifest.json", MANIFEST)

    summary = []
    for datafile, prefix, catalog in (
            ("kan11.json", "kan_", "kan11"),
            ("kankids.json", "kk_", "kankids"),
            ("itpvod.json", "itp_", "itpvod")):
        path = ROOT / "data" / datafile
        if not path.exists():
            summary.append(f"{catalog}: data file missing, skipped")
            continue
        episodes = json.loads(path.read_text(encoding="utf-8"))["episodes"]
        sid_fn = (lambda ep, p=prefix: f"{p}{ep['p']}") if prefix in ("kan_", "itp_") else (lambda ep, p=prefix: f"{p}{ep['slug']}")
        metas, n_streams = build_channel(out, episodes, prefix, sid_fn, catalog)
        ep_count = 0
        for m in metas:
            meta = json.loads((out / "meta" / "series" / f"{m['id']}.json").read_text(encoding="utf-8"))
            ep_count += len(meta["meta"]["videos"])
        summary.append(f"{catalog}: {len(metas)} series, {ep_count} episodes, {n_streams} streams")
    print("\n".join(summary))


if __name__ == "__main__":
    main()

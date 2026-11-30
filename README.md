# Israeli TV Extended

An extended, self-updating Stremio/Nuvio addon for Israeli live TV, merged from several public playlists with multiple sources per channel.

## Install

Addon manifest:

```
https://idan938.github.io/israeli-tv-extended/manifest.json
```

Paste the URL into the addon search box in Stremio or Nuvio, or open the [install page](https://idan938.github.io/israeli-tv-extended/).

## How it works

`build.py` downloads every playlist in `sources.json`, merges entries that are the same channel (via `channels.json` aliases and the iptv-org database), probes which streams respond, and writes the whole addon as static JSON under `dist/`. A GitHub Actions workflow rebuilds and deploys it to GitHub Pages every 6 hours.

Sources: [iptv-org](https://github.com/iptv-org/iptv) (Israel + Hebrew), [il90il90/m3u-tv](https://github.com/il90il90/m3u-tv), [Free-TV](https://github.com/Free-TV/IPTV).

Notes:
- Some streams may only play from Israel or fail at times.
- Some streams need the Stremio/Nuvio app (not web players) because they use plain HTTP or custom headers.

Based on [Mudales/stremio-tv-il](https://github.com/Mudales/stremio-tv-il).

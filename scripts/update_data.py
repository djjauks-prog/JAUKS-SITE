#!/usr/bin/env python3
"""
Met à jour data.json avec les infos récupérées automatiquement :
  - sorties officielles  -> API publique Deezer (+ API Spotify si clés fournies)
  - remixes / edits       -> flux RSS public SoundCloud
  - followers             -> Deezer, SoundCloud, YouTube (+ Spotify si clés) + valeurs manuelles
  - dates à venir         -> shows.json (les dates passées disparaissent toutes seules)

Lancé automatiquement par GitHub Actions (.github/workflows/update-data.yml).
Aucune dépendance : Python 3 standard uniquement.
Variables d'environnement optionnelles : SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET, YOUTUBE_API_KEY
"""
import base64, datetime as dt, html, json, os, re, sys, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = json.load(open(os.path.join(ROOT, "scripts", "config.json"), encoding="utf-8"))
UA = "jauks.fr-updater/1.0"


def get(url, headers=None, data=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "replace")


def safe(label, fn, default):
    try:
        return fn()
    except Exception as e:  # une source en panne ne doit jamais casser le site
        print(f"[warn] {label}: {e}", file=sys.stderr)
        return default


# ---------- Sorties officielles ----------
def norm(t):
    return re.sub(r"[^a-z0-9]", "", t.lower())


def excluded(title):
    t = title.lower()
    return any(x.lower() in t for x in CONFIG["exclude_releases"])


def deezer_releases():
    d = json.loads(get(f"https://api.deezer.com/artist/{CONFIG['deezer_artist_id']}/albums?limit=100"))
    out = []
    for a in d["data"]:
        if excluded(a["title"]) or a["release_date"] < CONFIG.get("releases_since", "0000"):
            continue
        r = {
            "title": a["title"],
            "type": a["record_type"].capitalize(),  # Single / Album / Ep
            "date": a["release_date"],
            "cover": a.get("cover_xl") or a.get("cover_big"),
            "url": a["link"],
        }
        r.update(CONFIG.get("release_overrides", {}).get(a["title"], {}))  # ex. compilation -> ton titre
        out.append(r)
    return out


def spotify_token():
    cid, sec = os.environ.get("SPOTIFY_CLIENT_ID"), os.environ.get("SPOTIFY_CLIENT_SECRET")
    if not (cid and sec):
        return None
    auth = base64.b64encode(f"{cid}:{sec}".encode()).decode()
    r = json.loads(get("https://accounts.spotify.com/api/token",
                       {"Authorization": f"Basic {auth}", "Content-Type": "application/x-www-form-urlencoded"},
                       b"grant_type=client_credentials"))
    return r["access_token"]


def spotify_data(token):
    h = {"Authorization": f"Bearer {token}"}
    aid = CONFIG["spotify_artist_id"]
    artist = json.loads(get(f"https://api.spotify.com/v1/artists/{aid}", h))
    albums = json.loads(get(f"https://api.spotify.com/v1/artists/{aid}/albums?include_groups=album,single&limit=50", h))
    links = {norm(a["name"]): a["external_urls"]["spotify"] for a in albums.get("items", [])}
    followers = (artist.get("followers") or {}).get("total")
    return links, followers


# ---------- Remixes SoundCloud ----------
def soundcloud_remixes():
    xml = get(f"https://feeds.soundcloud.com/users/soundcloud:users:{CONFIG['soundcloud_user_id']}/sounds.rss")
    root = ET.fromstring(xml)
    ns = {"itunes": "http://www.itunes.com/dtds/podcast-1.0.dtd"}
    pat = re.compile(CONFIG["remix_keywords"], re.I)
    out = []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        if not title or not pat.search(title) or any(x.lower() in title.lower() for x in CONFIG.get("exclude_remixes", [])):
            continue
        img = it.find("itunes:image", ns)
        date = dt.datetime.strptime(it.findtext("pubDate"), "%a, %d %b %Y %H:%M:%S %z").date().isoformat()
        out.append({
            "title": html.unescape(title),
            "date": date,
            "cover": img.get("href").replace("t3000x3000", "t500x500") if img is not None else "",
            "url": it.findtext("link"),
            "free": bool(re.search(r"free\s*d", title, re.I)),
        })
    # remixes publiés sur d'autres comptes (ajoutés à la main dans config.json)
    known = {o["url"] for o in out}
    out += [x for x in CONFIG.get("extra_remixes", []) if x["url"] not in known]
    return sorted(out, key=lambda x: x["date"], reverse=True)


# ---------- Followers ----------
def deezer_fans():
    return json.loads(get(f"https://api.deezer.com/artist/{CONFIG['deezer_artist_id']}"))["nb_fan"]


def soundcloud_followers():
    page = get(f"https://soundcloud.com/{CONFIG['soundcloud_slug']}")
    return int(re.search(r'"followers_count":(\d+)', page).group(1))


def parse_count(s):
    s = s.replace(",", "").replace(" ", "").strip().upper()
    mult = 1000 if s.endswith("K") else 1_000_000 if s.endswith("M") else 1
    return int(float(s.rstrip("KM")) * mult)


def spotify_listeners():
    # page publique de l'artiste : "Artist · 5.5K monthly listeners." (aucune clé nécessaire)
    page = get(f"https://open.spotify.com/artist/{CONFIG['spotify_artist_id']}", {"Accept-Language": "en"})
    return parse_count(re.search(r'([\d.,]+[KM]?) monthly listeners', page).group(1))


def youtube_subs():
    key, cid = os.environ.get("YOUTUBE_API_KEY"), CONFIG["youtube_channel_id"]
    if key:
        d = json.loads(get(f"https://www.googleapis.com/youtube/v3/channels?part=statistics&id={cid}&key={key}"))
        return int(d["items"][0]["statistics"]["subscriberCount"])
    page = get(f"https://www.youtube.com/channel/{cid}", {"Accept-Language": "en"})
    return parse_count(re.search(r'"([\d.,]+[KM]?) subscribers"', page).group(1))


# ---------- Songstats (followers + streams toutes plateformes) ----------
def num(v):
    if isinstance(v, (int, float)):
        return v
    if isinstance(v, str):
        try:
            return parse_count(v)
        except ValueError:
            return None
    return None


def songstats():
    key = os.environ.get("SONGSTATS_API_KEY")
    if not key:
        return None
    q = urllib.parse.urlencode({"spotify_artist_id": CONFIG["spotify_artist_id"], "source": "all"})
    d = json.loads(get(f"https://api.songstats.com/enterprise/v1/artists/stats?{q}", {"apikey": key, "Accept-Encoding": "identity"}))
    followers = streams = 0
    per = {}

    def walk(o, src=None):
        nonlocal followers, streams
        if isinstance(o, dict):
            src = o.get("source", src)
            for k, v in o.items():
                n = num(v) if k in ("followers_total", "subscribers_total", "streams_total") else None
                if n is not None and src:
                    if k == "streams_total":
                        streams += n
                    else:
                        followers += n
                    per.setdefault(src, {})[k] = n
                else:
                    walk(v, src)
        elif isinstance(o, list):
            for x in o:
                walk(x, src)
    walk(d.get("stats", d))
    if not followers and not streams:
        raise ValueError("réponse Songstats sans followers/streams")
    return {"followers": int(followers), "streams": int(streams), "sources": per}


def compact(n):
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}".rstrip("0").rstrip(".") + "M+"
    if n >= 1000:
        return f"{n // 1000}K+"
    return f"{n}+"


# ---------- Dates ----------
def load_shows():
    shows = json.load(open(os.path.join(ROOT, "shows.json"), encoding="utf-8"))
    past = json.load(open(os.path.join(ROOT, "past_shows.json"), encoding="utf-8"))
    today = dt.date.today().isoformat()
    upcoming = sorted([s for s in shows if s["date"] >= today], key=lambda s: s["date"])
    # une date passée bascule automatiquement dans les shows passés (avec son flyer)
    known = {p["url"] for p in past}
    past += [{"date": s["date"], "name": s["name"], "venue": s.get("city", ""), "flyer": s.get("flyer", ""), "url": s["url"]}
             for s in shows if s["date"] < today and s["url"] not in known]
    return upcoming, sorted(past, key=lambda s: s["date"], reverse=True)


def main():
    old = safe("old data", lambda: json.load(open(os.path.join(ROOT, "data.json"), encoding="utf-8")), {})

    releases = safe("deezer releases", deezer_releases, None)
    token = safe("spotify token", spotify_token, None)
    sp_links, sp_followers = safe("spotify", lambda: spotify_data(token), ({}, None)) if token else ({}, None)
    if releases is not None:
        manual = {norm(k): v for k, v in CONFIG.get("spotify_links", {}).items()}
        for r in releases:
            key = norm(r["title"])
            r["spotify"] = r.get("spotify") or sp_links.get(key) or manual.get(key)
        releases.sort(key=lambda r: r["date"], reverse=True)
    else:
        releases = old.get("releases", [])

    remixes = safe("soundcloud rss", soundcloud_remixes, None) or old.get("remixes", [])

    prev = (old.get("stats") or {}).get("sources", {})
    sources = {
        "soundcloud": safe("soundcloud followers", soundcloud_followers, prev.get("soundcloud")),
        "youtube": safe("youtube", youtube_subs, prev.get("youtube")),
        "deezer": safe("deezer fans", deezer_fans, prev.get("deezer")),
    }
    if sp_followers is not None:
        sources["spotify"] = sp_followers
    elif "spotify" in prev:
        sources["spotify"] = prev["spotify"]
    for k, v in CONFIG["manual_followers"].items():
        if k not in sources:
            sources[k] = v
    sources = {k: v for k, v in sources.items() if isinstance(v, int)}

    ss = safe("songstats", songstats, None)
    listeners = safe("spotify listeners", spotify_listeners, (old.get("stats") or {}).get("listeners"))
    upcoming, past = safe("shows", load_shows, ([], []))
    data = {
        "updated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "stats": {
            "followers": ss["followers"] if ss else sum(sources.values()),
            "sources": ss["sources"] if ss else sources,
            "songstats": bool(ss),
            "streams": compact(ss["streams"]) if ss and ss["streams"] else CONFIG["manual_stats"]["streams"],
            "countries": CONFIG["manual_stats"]["countries"],
            "supports": CONFIG["manual_stats"]["supports"],
            "listeners": listeners,
            "releases": len(releases),
        },
        "releases": releases,
        "remixes": remixes,
        "shows": upcoming,
        "past_shows": past,
    }

    # n'écrit le fichier que si quelque chose a changé (évite des redéploiements inutiles)
    strip = lambda d: {k: v for k, v in d.items() if k != "updated"}
    if strip(data) == strip(old):
        print("Aucun changement.")
        return
    with open(os.path.join(ROOT, "data.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"data.json mis à jour : {len(releases)} sorties, {len(remixes)} remixes, "
          f"{len(data['shows'])} dates, {data['stats']['followers']} followers {sources}")


if __name__ == "__main__":
    main()

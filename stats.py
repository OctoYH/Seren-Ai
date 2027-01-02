# Baca jumlah tayangan video sendiri supaya Perencana bisa belajar
import json, os, sys, urllib.request, urllib.parse, urllib.error

k = [os.environ.get(n, "").strip() for n in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")]
if not all(k):
    sys.exit(0)
from lapor import lapor
lapor("naskah", "analis", "membaca statistik penonton")
try:
    token = json.load(urllib.request.urlopen("https://oauth2.googleapis.com/token", urllib.parse.urlencode({
        "client_id": k[0], "client_secret": k[1], "refresh_token": k[2], "grant_type": "refresh_token"}).encode()))["access_token"]
    def ambil(jalur, **q):
        return json.load(urllib.request.urlopen(urllib.request.Request(
            f"https://www.googleapis.com/youtube/v3/{jalur}?{urllib.parse.urlencode(q)}",
            headers={"Authorization": "Bearer " + token}), timeout=60))
    daftar = ambil("channels", part="contentDetails", mine="true")["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    ids = [i["contentDetails"]["videoId"] for i in ambil("playlistItems", part="contentDetails", playlistId=daftar, maxResults=50)["items"]]
    v = ambil("videos", part="snippet,statistics", id=",".join(ids))["items"]
    urut = sorted(({"judul": x["snippet"]["title"], "tayangan": int(x["statistics"].get("viewCount", 0))} for x in v),
                  key=lambda a: -a["tayangan"])
    separuh = len(urut)//2
    json.dump({"terbaik": urut[:min(5, separuh)], "terburuk": urut[-min(5, separuh):] if separuh else []},
              open("statistik.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("Statistik tersimpan:", len(urut), "video")
except urllib.error.HTTPError as e:
    print("Statistik belum bisa dibaca:", e.code, "(token perlu izin youtube.readonly)")

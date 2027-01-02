# Unggah video_v2.mp4 ke YouTube (langsung publik)
import json, os, glob, sys, urllib.request, urllib.parse, urllib.error

kunci = [os.environ.get(k, "").strip() for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")]
if not all(kunci):
    print("Secret YouTube belum lengkap, upload dilewati.")
    sys.exit(0)

import base64, lapor as pelapor
pelapor.lapor("render", "pengunggah", "mengunggah ke YouTube", 95)

def catat(ok, pesan):      # hasil unggah disimpan terpisah supaya tetap terlihat di kantor
    if not (pelapor.REPO and pelapor.TOKEN):
        return
    try:
        try:
            sha = pelapor.api("contents/unggah.json?ref=status")["sha"]
        except urllib.error.HTTPError:
            sha = None
        isi = {"message": "hasil unggah", "branch": "status",
               "content": base64.b64encode(json.dumps({"ok": ok, "pesan": pesan}).encode()).decode()}
        if sha:
            isi["sha"] = sha
        pelapor.api("contents/unggah.json", isi, "PUT")
    except Exception as e:
        print("catat unggah gagal:", e, flush=True)

def kirim(url, data=None, headers={}, metode=None):
    try:
        return urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers, method=metode), timeout=600)
    except urllib.error.HTTPError as e:
        pesan = f"Upload gagal ({e.code}): {e.read().decode()[:500]}"
        pelapor.gagal.append(pesan[:150])
        catat(False, f"Unggah terakhir gagal (kode {e.code})")
        sys.exit(pesan)

token = json.load(kirim("https://oauth2.googleapis.com/token", urllib.parse.urlencode({
    "client_id": kunci[0], "client_secret": kunci[1], "refresh_token": kunci[2],
    "grant_type": "refresh_token"}).encode()))["access_token"]

naskah = json.load(open(sorted(glob.glob("antrian/*.json"))[-1], encoding="utf-8"))
yt = naskah.get("youtube") or {}
tag = [str(t).lstrip("#").strip() for t in yt.get("hashtag") or [] if str(t).strip("# ")]
bersih = lambda s: str(s).replace("<", "").replace(">", "")
judul = bersih(yt.get("judul") or naskah["judul"])[:100]
deskripsi = bersih(yt.get("deskripsi", "")) + "\n\n" + " ".join("#" + bersih(t) for t in tag + ["Shorts"])

# Rem pengaman: kalau Pemeriksa fakta menolak naskah, video disimpan privat
layak = (naskah.get("pemeriksa_naskah") or {}).get("layak", True)
status = os.environ.get("YT_PRIVASI", "public") if layak else "private"

meta = {"snippet": {"title": judul, "description": deskripsi[:4900], "tags": tag[:15],
                    "categoryId": "27", "defaultLanguage": "id", "defaultAudioLanguage": "id"},
        "status": {"privacyStatus": status, "selfDeclaredMadeForKids": False}}
video = open("video_v2.mp4", "rb").read()
awal = kirim("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
    json.dumps(meta).encode(), {"Authorization": "Bearer " + token,
    "Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Type": "video/mp4",
    "X-Upload-Content-Length": str(len(video))})
hasil = json.load(kirim(awal.headers["Location"], video, {"Content-Type": "video/mp4"}, "PUT"))

nyata = hasil.get("status", {}).get("privacyStatus", status)
pesan = f"Terunggah ({nyata}): https://youtu.be/{hasil['id']}"
if not layak:
    pesan += " | PRIVAT karena pemeriksa fakta menolak, cek dulu."
print(pesan)
catat(True, pesan)
if os.environ.get("GITHUB_STEP_SUMMARY"):
    open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8").write(pesan + "\n")

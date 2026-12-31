# Agent Kritikus: menonton video jadi, menyimpan pelajaran, render ulang adegan bermasalah, melaporkan bug
import os, sys, json, glob, time, shutil, subprocess, urllib.request
from google import genai
from lapor import lapor

SAH = {"latar": "sinar kamar sekolah kantor kamar_mandi halaman otak_besar taman dapur kafe perpustakaan ruang_tamu kota bintang pohon_apel".split(),
       "pose": "diam tunjuk senang pikir lemas duduk jalan baca belajar minum".split(),
       "benda": "kosong gelas botol kue laptop hp buku jam air otak lampu kopi headphone catatan target".split()}

berkas = sorted(glob.glob("antrian/*.json"))[-1]
naskah = json.load(open(berkas, encoding="utf-8"))
lapor("render", "studio", "Kritikus menonton video", 92)
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
video = client.files.upload(file="video_v2.mp4")
for _ in range(60):
    if video.state.name != "PROCESSING":
        break
    time.sleep(5)
    video = client.files.get(name=video.name)

tugas = ("Kamu kritikus video pendek edukasi. Tonton dan dengarkan video ini. Bandingkan gambar tiap kalimat dengan isinya.\n"
    "Kalimat bernomor:\n" + "\n".join(f"{i}. {k}" for i, k in enumerate(naskah["kalimat"])) +
    "\nBalas JSON {\"adegan\":[{\"n\":0,\"masalah\":\"...\",\"latar\":\"...\",\"pose\":\"...\",\"benda\":\"...\"}],"
    "\"pelajaran\":[\"...\"],\"bug\":[\"...\"]}.\n"
    "adegan: maksimal 6, hanya yang jelas salah dan bisa diperbaiki dengan pilihan ini: " + json.dumps(SAH) +
    "\npelajaran: maksimal 4, saran singkat untuk penulisan naskah dan visual berikutnya.\n"
    "bug: hanya cacat gambar atau suara yang tidak bisa diperbaiki dengan pilihan di atas (teks terpotong, objek tertimpa, "
    "suara tidak sinkron). Sebut detiknya. Jangan mengarang; kosongkan jika tidak ada.")
for model in ("gemini-3.8-flash", "gemini-3.5-flash-lite"):
    try:
        hasil = json.loads(client.models.generate_content(model=model, contents=[video, tugas],
            config={"response_mime_type": "application/json"}).text)
        break
    except Exception as e:
        print(model, "gagal:", str(e)[:200]); time.sleep(30)
else:
    raise SystemExit("Kritikus tidak bisa menilai, video dipakai apa adanya")

# 1) simpan pelajaran
f = "catatan_kritikus.json"
lama = json.load(open(f, encoding="utf-8"))["pelajaran"] if os.path.exists(f) else []
baru = [str(x)[:160] for x in hasil.get("pelajaran", [])][:4]
json.dump({"pelajaran": list(dict.fromkeys(baru + lama))[:8]}, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

# 2) render ulang adegan bermasalah (sekali saja)
diperbaiki = []
for a in hasil.get("adegan", [])[:6]:
    n = a.get("n")
    kunci = {k: a[k] for k in SAH if a.get(k) in SAH[k]}
    if isinstance(n, int) and 0 <= n < len(naskah["visual"]) and kunci:
        naskah["visual"][n]["kunci"] = kunci
        diperbaiki.append(f"adegan {n}: {a.get('masalah', '')} -> {kunci}")
if diperbaiki:
    print(*diperbaiki, sep="\n")
    json.dump(naskah, open(berkas, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    shutil.copy("video_v2.mp4", "video_asli.mp4")
    if subprocess.run([sys.executable, "-u", "render.py"], env={**os.environ, "FILE_NASKAH": berkas}).returncode:
        shutil.copy("video_asli.mp4", "video_v2.mp4")
        print("Render ulang gagal, memakai video asli")
print("Kritikus: adegan diperbaiki =", len(diperbaiki))

# 3) bug dilaporkan sebagai Issue untuk disetujui
bug = [str(x)[:300] for x in hasil.get("bug", [])][:5]
repo, token = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
if bug and repo and token:
    def api(path, isi=None):
        r = urllib.request.Request(f"https://api.github.com/repos/{repo}/{path}", data=json.dumps(isi).encode() if isi else None,
            headers={"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json"})
        return json.load(urllib.request.urlopen(r, timeout=20))
    teks = f"Video {os.path.basename(berkas)[:-5]}\n" + "\n".join("- " + b for b in bug)
    try:
        ada = [i for i in api("issues?state=open&per_page=50") if i["title"] == "Laporan Kritikus"]
        if ada:
            api(f"issues/{ada[0]['number']}/comments", {"body": teks})
        else:
            api("issues", {"title": "Laporan Kritikus", "body": teks})
    except Exception as e:
        print("Laporan bug gagal dikirim:", e)

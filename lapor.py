# Kirim status agent ke branch "status" supaya bisa dipantau di kantor (index.html)
import os, json, time, base64, atexit, sys, urllib.request, urllib.error
REPO, TOKEN = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
data = {"kerja": "", "aktif": "", "pesan": "", "selesai": [], "log": [], "progres": 0, "keadaan": "jalan", "waktu": 0}
gagal = []

def api(path, isi=None, metode=None):
    r = urllib.request.Request(f"https://api.github.com/repos/{REPO}/{path}", method=metode,
        data=json.dumps(isi).encode() if isi else None,
        headers={"Authorization": "Bearer " + TOKEN, "Accept": "application/vnd.github+json"})
    return json.load(urllib.request.urlopen(r, timeout=15))

def kirim():
    if not (REPO and TOKEN):
        return
    try:
        try:
            sha = api("contents/status.json?ref=status")["sha"]
        except urllib.error.HTTPError:
            sha = None
            try:
                utama = api("git/ref/heads/main")["object"]["sha"]
                api("git/refs", {"ref": "refs/heads/status", "sha": utama})
            except urllib.error.HTTPError:
                pass
        isi = {"message": "status", "branch": "status",
               "content": base64.b64encode(json.dumps(data).encode()).decode()}
        if sha:
            isi["sha"] = sha
        api("contents/status.json", isi, "PUT")
    except Exception as e:      # laporan gagal tidak boleh menghentikan kerja
        print("lapor gagal:", e, flush=True)

def lapor(kerja, aktif, pesan, progres=0):
    if data["aktif"] and data["aktif"] != aktif and data["aktif"] not in data["selesai"]:
        data["selesai"].append(data["aktif"])
    data.update(kerja=kerja, aktif=aktif, pesan=pesan, progres=progres, waktu=int(time.time()))
    data["log"] = (data["log"] + [f"{time.strftime('%H:%M:%S', time.gmtime(time.time()+25200))} {aktif}: {pesan}"])[-10:]
    kirim()

lama_hook = sys.excepthook
def hook(*a):
    gagal.append(str(a[1])[:150]); lama_hook(*a)
sys.excepthook = hook

def tutup():
    if not data["kerja"]:
        return
    rusak = gagal or data.get("rusak")
    if not rusak and data["aktif"]:
        data["selesai"].append(data["aktif"])
    data.update(keadaan="gagal" if rusak else "selesai", progres=100, waktu=int(time.time()),
                pesan=gagal[0] if gagal else ("Gagal" if rusak else "Selesai"))
    kirim()
atexit.register(tutup)

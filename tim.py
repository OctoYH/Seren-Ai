# Perencana -> Penulis -> Editor -> Sutradara -> Animator -> Pemeriksa
import json, os, re, time, glob, datetime
from google import genai
from google.genai import types, errors

NICHE = "edukasi pengembangan diri dan kebiasaan sehari-hari"   # ganti sesukamu
MODELS = ["gemini-3.5-flash-lite", "gemini-3.8-flash"]
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"],
    http_options=types.HttpOptions(timeout=90_000))   # batas 90 detik

GAYA = open("SKILL.md", encoding="utf-8").read() if os.path.exists("SKILL.md") else ""

def agent(peran, tugas, sebagai_json=False):
    if any(k in peran for k in ("penulis", "sutradara", "animator")):
        peran += "\n\nIkuti panduan gaya ini:\n" + GAYA
    cfg = types.GenerateContentConfig(system_instruction=peran,
        response_mime_type="application/json" if sebagai_json else None)
    for percobaan in range(3):
        for model in MODELS:
            print("Memanggil", model, "-", peran[:30], flush=True)
            try:
                teks = client.models.generate_content(model=model, contents=tugas, config=cfg).text
                return json.loads(teks) if sebagai_json else teks
            except errors.APIError as e:
                if e.code not in (429, 500, 503, 504):
                    raise
                print(model, "gagal:", e.code, flush=True)
            except Exception as e:   # jaringan, batas waktu, balasan rusak
                print(model, "bermasalah:", type(e).__name__, str(e)[:200], flush=True)
        time.sleep(60)
    raise SystemExit("Semua model gagal. Coba lagi nanti.")

lama = [json.load(open(f, encoding="utf-8"))["judul"] for f in glob.glob("antrian/*.json")]
ide = agent("Kamu perencana YouTube Shorts. Pilih SATU ide baru yang aman dan bukan berita/politik. "
    'Hook maksimal 8 kata berupa situasi sehari-hari yang bikin penasaran. '
    'Balas JSON {"judul": "...", "kerangka": "hook, cerita contoh, masalah, penjelasan, sisi lain, 3 langkah praktis, ringkasan, ajakan"}',
    f"Bidang: {NICHE}\nJangan ulangi: {lama}", True)
draf = agent("Kamu penulis voice-over bahasa Indonesia santai, kalimat pendek, 230 sampai 260 kata (sekitar 90 detik), berupa cerita yang mengalir tanpa mengulang. "
    "Jangan mengarang fakta atau angka. Balas narasinya saja.", json.dumps(ide, ensure_ascii=False))
naskah = agent("Kamu editor. Perbaiki naskah agar jelas tanpa memendekkannya; panjang tetap 230 sampai 260 kata. Jangan menyatakan dugaan atau penyederhanaan ilmiah sebagai fakta; pakai kata sering atau bisa jadi. Hindari janji mutlak seperti pasti berhasil atau mustahil gagal, juga pada label. Balas narasi final saja, tanpa markdown.", draf)
for percobaan in range(2):   # pastikan durasinya minimal sekitar 1 menit
    if len(naskah.split()) >= 200:
        break
    naskah = agent("Kamu penulis. Panjangkan naskah menjadi 230 sampai 260 kata dengan contoh nyata, "
        "tanpa mengarang fakta. Balas narasi saja.", naskah)
print("Jumlah kata:", len(naskah.split()), flush=True)
arahan = agent("Kamu sutradara animasi 9:16. Beri arahan singkat emosi dan visual per kalimat.", naskah)

kalimat = [k.strip() for k in re.split(r"(?<=[.!?])\s+", re.sub(r"[*_#`>]", "", naskah).strip()) if k.strip()]
visual = []
for awal in range(0, len(kalimat), 6):     # per 6 kalimat supaya tidak ada yang terlewat
    potong = kalimat[awal:awal+6]
    for percobaan in range(3):
        hasil = agent("Kamu animator. Balas array JSON, jumlah dan urutan sama dengan kalimat: "
        '{"label": "maks 3 kata", "pose": "diam|angkat|lemas|tunjuk|minum|senang|pikir|main_hp", "latar": "sinar|gym|otot|kamar|sekolah|kantor|kamar_mandi|halaman|otak_besar|taman", '
        '"benda": "kosong|baterai_habis|baterai_isi|powerbank|barbel|botol|tanya|hati|hp|buku|jam|air|otak|petir|matahari", "rasa": "kosong|kaget|marah|bingung|ngantuk", "kamera": "masuk|keluar|diam", "teman": "kosong|teman|orangtua", "daftar": [maks 4 frasa pendek, kosongkan jika tidak perlu]}. '
        "Jangan ulang pose atau latar lebih dari 2 kalimat berturut-turut. "
        "Pilih latar dan benda yang benar-benar sesuai isi kalimat; sesekali pakai teman untuk adegan dialog. "
        "Pose angkat serta latar gym/otot hanya untuk topik olahraga.",
        f"Kalimat: {json.dumps(potong, ensure_ascii=False)}\nArahan sutradara:\n{arahan}", True)
        if len(hasil) == len(potong):
            break
        print("Animator kurang lengkap, ulang...", flush=True)
    visual += (list(hasil) + [{}]*len(potong))[:len(potong)]

cek = agent("Kamu pemeriksa. Cek klaim meragukan, hal berisiko, dan visual yang tidak cocok. "
    'Balas JSON {"layak": true/false, "catatan": ["..."]}',
    json.dumps({"kalimat": kalimat, "visual": visual}, ensure_ascii=False), True)

if not cek.get("layak", True):   # satu kali revisi visual
    visual = agent("Perbaiki visual sesuai catatan. Balas array JSON saja, format dan jumlah item sama.",
        json.dumps({"kalimat": kalimat, "visual": visual, "catatan": cek.get("catatan")}, ensure_ascii=False), True)

try:
    youtube = agent("Buat metadata unggahan yang jujur, tanpa clickbait berlebihan. "
        'Balas JSON {"judul": "maks 60 huruf", "deskripsi": "2 kalimat", "hashtag": ["..."]}', naskah, True)
except SystemExit:
    youtube = {}

musik = agent("Pilih suasana musik latar yang cocok. Balas satu kata saja: ceria, semangat, tenang, atau serius.",
    naskah).strip().lower().strip(".")

os.makedirs("antrian", exist_ok=True)
nama = datetime.datetime.now(datetime.timezone.utc).strftime("antrian/%Y%m%d-%H%M")
data = {"judul": ide["judul"], "kalimat": kalimat, "visual": visual, "pemeriksa": cek, "youtube": youtube, "musik": musik}
json.dump(data, open(nama + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(json.dumps(data, ensure_ascii=False, indent=2))

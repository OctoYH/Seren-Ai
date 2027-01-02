# Perencana -> Penulis -> Editor -> Sutradara -> Animator -> Pemeriksa
import json, os, re, time, glob, datetime
from google import genai
from google.genai import types, errors

NICHE = "edukasi pengembangan diri dan kebiasaan sehari-hari"   # ganti sesukamu
MODELS = ["gemini-3.5-flash-lite", "gemini-3.8-flash"]
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"],
    http_options=types.HttpOptions(timeout=90_000))   # batas 90 detik

GAYA = open("SKILL.md", encoding="utf-8").read() if os.path.exists("SKILL.md") else ""

from lapor import lapor, data as status

CATATAN = [p for f in ("catatan_rapat.json", "catatan_kritikus.json") if os.path.exists(f)
           for p in json.load(open(f, encoding="utf-8"))["pelajaran"]]

RISET = None

def agent(peran, tugas, sebagai_json=False):
    awal = peran[:60].lower()
    if any(k in awal for k in ("penulis", "editor")):
        peran += ("\nAturan isi: masalah utama harus sudah jelas dalam dua kalimat pertama. Tanpa kalimat pengisi dan tanpa mengulang gagasan. "
                  "Beri penjelasan sebab-akibat yang masuk akal secara ilmiah dan sudah umum diketahui, pakai kata bisa atau membantu, "
                  "tanpa angka dan tanpa menyajikan dugaan atau mitos sebagai fakta. Ajakan di akhir cukup satu kalimat.")
    if any(k in awal for k in ("penulis", "editor")):
        peran += ("\nNarasi hanya membahas topik. Jangan pernah menyebut video ini, durasi, panjang, atau naskah. "
                  "Jangan menyebut nama jurnal, penelitian, universitas, atau angka riset.")
        if RISET:
            peran += (f"\nPENGECUALIAN: sebut tepat satu kali, dalam satu kalimat, bahwa sebuah penelitian tahun {RISET['tahun']} "
                      f"menemukan: {RISET['temuan']} Sampaikan dengan bahasa sehari-hari tanpa istilah medis atau Inggris, tanpa menyebut nama jurnal. Jangan memakai frasa seperti berdasarkan penjelasan fisiologi. Jangan menambah klaim atau angka lain, dan jangan memperluas temuan ke bagian tubuh atau manfaat lain.")
    siapa = next((n for k, n in (("perencana", "perencana"), ("penulis", "penulis"), ("editor", "editor"),
        ("sutradara", "sutradara"), ("animator", "animator"), ("visual", "animator"), ("pemeriksa", "pemeriksa"),
        ("metadata", "editor"), ("musik", "sutradara")) if k in awal), "editor")
    lapor("naskah", siapa, "sedang bekerja")
    if CATATAN and siapa != "pemeriksa":
        peran += "\nPelajaran dari rapat evaluasi (terapkan yang relevan): " + "; ".join(CATATAN)
    if any(k in peran for k in ("penulis", "editor", "sutradara", "animator")):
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
    status["rusak"] = True
    raise SystemExit("Semua model gagal. Coba lagi nanti.")

def rata(daftar_visual):   # model kadang membungkus: {"kalimat": ..., "visual": {...}}
    hasil = []
    for x in daftar_visual:
        if isinstance(x, dict) and isinstance(x.get("visual"), dict):
            x = x["visual"]
        hasil.append(x if isinstance(x, dict) else {})
    return hasil

lama = [json.load(open(f, encoding="utf-8"))["judul"] for f in glob.glob("antrian/*.json")]
FORMAT = ["cerita pengalaman seseorang", "mitos lawan fakta", "tanya lalu jawab", "tiga kesalahan umum",
          "tantangan kecil 1 hari", "dialog dua teman"]
bentuk = FORMAT[len(lama) % len(FORMAT)]
STAT = json.load(open("statistik.json", encoding="utf-8")) if os.path.exists("statistik.json") else {}
PILAR = {"curhat": "curhat remaja: pertemanan, hubungan, kegelisahan sehari-hari. Nada suportif, tanpa diagnosis, tanpa konten seksual, ajak cerita ke orang dewasa yang dipercaya",
         "relate": "fakta yang relate dengan keseharian",
         "remaja": "fakta tentang tubuh, otak, belajar, dan kebiasaan remaja"}
pilar = list(PILAR)[len(lama) % len(PILAR)]
NICHE = PILAR[pilar] + ". Tanpa tren viral, gosip, politik, berita, atau nama orang"
ide = agent("Kamu perencana YouTube Shorts. Pilih SATU ide baru yang aman dan bukan berita/politik. "
    'Hook maksimal 8 kata berupa situasi sehari-hari yang bikin penasaran. '
    'Balas JSON {"judul": "...", "kerangka": "hook, cerita contoh, masalah, penjelasan, sisi lain, 3 langkah praktis, ringkasan, ajakan"}',
    f"Bidang: {NICHE}\nFormat video kali ini: {bentuk}. Buat hook dan alur sesuai format itu.\nPaling banyak ditonton: {STAT.get('terbaik')}\nPaling sedikit: {STAT.get('terburuk')}\nPelajari polanya, jangan menyalin judul. Jangan ulangi: {lama}", True)
import riset
ditolak = []
for coba in range(3):     # ganti topik bila tidak ada jurnal yang cocok
    try:
        lapor("naskah", "periset", "mencari sumber riset")
        RISET = riset.cari(agent, ide)
    except Exception as e:
        print("Riset gagal:", type(e).__name__, str(e)[:150], flush=True)
    if RISET or coba == 2:
        break
    ditolak.append(ide["judul"])
    ide = agent("Kamu perencana YouTube Shorts. Pilih SATU ide kesehatan atau kebiasaan yang banyak diteliti ilmiah. "
        'Balas JSON {"judul": "...", "kerangka": "..."}', f"Bidang: {NICHE}\nJangan ulangi: {lama + ditolak}", True)
if RISET:
    ide = RISET.pop("ide")
print("Sumber riset:", RISET["url"] if RISET else "tidak ada (tanpa klaim riset)", flush=True)
draf = agent("Kamu penulis voice-over bahasa Indonesia santai, kalimat pendek, 150 sampai 170 kata (sekitar 70 detik), berupa cerita yang mengalir tanpa mengulang. Kalau pembukanya bertanya kenapa sesuatu terjadi, WAJIB jawab sebab-akibatnya lengkap dalam 2 sampai 4 kalimat berurutan sebelum tips, dengan bahasa sederhana. "
    "Jangan mengarang fakta atau angka. Balas narasinya saja.", json.dumps(ide, ensure_ascii=False))
naskah = agent("Kamu editor. Perbaiki naskah agar jelas tanpa memendekkannya; pastikan pertanyaan di pembuka terjawab dengan sebab yang jelas, bukan hanya \"bisa jadi beda\"; panjang tetap 150 sampai 170 kata. Jangan menyatakan dugaan atau penyederhanaan ilmiah sebagai fakta; pakai kata sering atau bisa jadi. Hindari janji mutlak seperti pasti berhasil atau mustahil gagal, juga pada label. Balas narasi final saja, tanpa markdown.", draf)
for percobaan in range(2):   # pastikan durasinya minimal sekitar 1 menit
    if len(naskah.split()) >= 145:
        break
    naskah = agent("Kamu penulis. Panjangkan naskah menjadi 150 sampai 170 kata dengan contoh nyata, "
        "tanpa mengarang fakta. Balas narasi saja.", naskah)

def periksa_naskah(teks):
    return agent("Kamu pemeriksa fakta. Cek HANYA narasi: klaim meragukan atau terlalu mutlak, angka tanpa dasar, saran berisiko. "
        'Anggap tidak layak juga kalau pertanyaan di pembuka tidak dijawab dengan sebab yang jelas. Balas JSON {"layak": true/false, "catatan": ["..."]}' + (f" Temuan berikut sudah diverifikasi dari abstrak jurnal: {json.dumps(RISET, ensure_ascii=False)}" if RISET else ""), teks, True)

cek_naskah = periksa_naskah(naskah)
for putaran in range(2):   # naskah direvisi sesuai catatan, lalu diperiksa lagi
    if cek_naskah.get("layak", True):
        break
    naskah = agent("Kamu editor. Perbaiki HANYA bagian yang disebut di catatan (lunakkan atau hapus klaimnya). "
        "Panjang tetap 150 sampai 170 kata. Balas narasi final saja, tanpa markdown.",
        json.dumps({"naskah": naskah, "catatan": cek_naskah.get("catatan")}, ensure_ascii=False))
    cek_naskah = periksa_naskah(naskah)
if not cek_naskah.get("layak", True):
    print("PERINGATAN: naskah masih perlu dicek manual:", cek_naskah.get("catatan"), flush=True)
for ulang in range(3):   # revisi bisa memendekkan naskah
    if len(naskah.split()) >= 145:
        break
    naskah = agent("Kamu penulis. Panjangkan naskah menjadi 150 sampai 170 kata dengan contoh nyata, "
        "tanpa mengarang fakta atau klaim baru. Balas narasi saja.", naskah)
    cek_naskah = periksa_naskah(naskah)
print("Jumlah kata:", len(naskah.split()), flush=True)
arahan = agent("Kamu sutradara animasi 9:16. Beri arahan singkat emosi dan visual per kalimat.", naskah)

kalimat = [k.strip() for k in re.split(r"(?<=[.!?])\s+", re.sub(r"[*_#`>]", "", naskah).strip()) if k.strip()]
# saring kalimat yang membicarakan video itu sendiri
kalimat = [k for k in kalimat if not re.search(r"(durasi|panjang)\w*\s+video|video\s+ini\s+(sengaja|dibuat|cukup)|sengaja\s+dibuat\s+panjang", k, re.I)]
visual = []
for awal in range(0, len(kalimat), 6):     # per 6 kalimat supaya tidak ada yang terlewat
    potong = kalimat[awal:awal+6]
    for percobaan in range(3):
        hasil = agent("Kamu animator. Balas array JSON, jumlah dan urutan sama dengan kalimat: "
        '{"label": "maks 3 kata", "pose": "diam|angkat|lemas|tunjuk|minum|senang|pikir|main_hp", "latar": "sinar|gym|otot|kamar|sekolah|kantor|kamar_mandi|halaman|otak_besar|taman", '
        '"benda": "kosong|baterai_habis|baterai_isi|powerbank|barbel|botol|tanya|hati|hp|buku|jam|air|otak|petir|matahari", "rasa": "kosong|kaget|marah|bingung|ngantuk", "kamera": "masuk|keluar|diam", "teman": "kosong|teman|orangtua", "daftar": [maks 4 frasa pendek, kosongkan jika tidak perlu]}. '
        "Jangan ulang pose atau latar lebih dari 2 kalimat berturut-turut. "
        "Pilih latar dan benda yang benar-benar sesuai isi kalimat; sesekali pakai teman untuk adegan dialog. "
        "Pose angkat, benda barbel, serta latar gym/otot hanya untuk topik olahraga. "
        "Pose harus sesuai emosi: kalimat berisi masalah jangan pakai senang. Adegan malam atau tidur jangan pakai matahari atau taman. "
        "Label merangkum isi kalimat, bukan ciri fisik tokoh, dan tidak mengulang label sebelumnya. "
        "Daftar hanya untuk kalimat yang menyebut beberapa hal, bukan untuk ajakan komentar atau follow.",
        f"Kalimat: {json.dumps(potong, ensure_ascii=False)}\nArahan sutradara:\n{arahan}\nLabel sudah dipakai: {[v.get('label') for v in visual if isinstance(v, dict)]}", True)
        if len(hasil) == len(potong):
            break
        print("Animator kurang lengkap, ulang...", flush=True)
    visual += rata((list(hasil) + [{}]*len(potong))[:len(potong)])

cek = agent("Kamu pemeriksa. Cek klaim meragukan, hal berisiko, dan visual yang tidak cocok. "
    'Balas JSON {"layak": true/false, "catatan": ["..."]}',
    json.dumps({"kalimat": kalimat, "visual": visual}, ensure_ascii=False), True)

if not cek.get("layak", True):   # satu kali revisi visual
    perbaikan = agent("Perbaiki visual sesuai catatan. Balas array JSON saja, format dan jumlah item sama.",
        json.dumps({"kalimat": kalimat, "visual": visual, "catatan": cek.get("catatan")}, ensure_ascii=False), True)
    if isinstance(perbaikan, list) and len(perbaikan) == len(kalimat):
        visual = rata(perbaikan)

try:
    youtube = agent("Buat metadata unggahan yang jujur, tanpa clickbait berlebihan. "
        'Balas JSON {"judul": "maks 60 huruf", "deskripsi": "2 kalimat", "hashtag": ["..."]}', naskah, True)
except SystemExit:
    youtube = {}

musik = agent("Pilih suasana musik latar yang cocok. Balas satu kata saja: ceria, semangat, tenang, atau serius.",
    naskah).strip().lower().strip(".")

os.makedirs("antrian", exist_ok=True)
nama = datetime.datetime.now(datetime.timezone.utc).strftime("antrian/%Y%m%d-%H%M")
if RISET:      # link sumber tetap masuk walau metadata gagal dibuat
    youtube["deskripsi"] = f"{youtube.get('deskripsi', '')}\n\nSumber: {RISET['jurnal']} ({RISET['tahun']}) {RISET['url']}"
if re.search(r"bunuh diri|menyakiti diri|melukai diri|self.?harm|ingin mati|mengakhiri hidup", naskah.lower()):
    cek_naskah = {"layak": False, "catatan": ["Topik sensitif: cek manual sebelum ditayangkan."]}
data = {"pilar": pilar, "riset": RISET, "judul": ide["judul"], "kalimat": kalimat, "visual": visual, "pemeriksa": cek, "pemeriksa_naskah": cek_naskah, "youtube": youtube, "musik": musik}
json.dump(data, open(nama + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(json.dumps(data, ensure_ascii=False, indent=2))

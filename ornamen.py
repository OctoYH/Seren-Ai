# Ornamen per topik. Agent hanya menulis daftar bentuk (data), tidak pernah menulis atau menjalankan kode.
import base64, io, json, math, os, re, urllib.request
from PIL import Image, ImageDraw

G = "#1B1B2A"
BERKAS = "ornamen.json"
LATAR = {"curhat": ["kamar_senja", "kamar", "kafe"], "relate": ["ruang_tamu", "dapur", "kota"],
         "remaja": ["sekolah", "perpustakaan", "sinar"]}
TETAP = ("halaman", "otak_besar", "pohon_apel", "kamar_mandi", "taman")

def L(x, y, r, w): return {"tipe": "lingkaran", "x": x, "y": y, "r": r, "warna": w}
def K(a, b, c, d, w, r=12): return {"tipe": "kotak", "x1": a, "y1": b, "x2": c, "y2": d, "r": r, "warna": w}
def P(w, *t): return {"tipe": "poligon", "titik": [list(p) for p in t], "warna": w}
def S(w, tebal, *t): return {"tipe": "garis", "titik": [list(p) for p in t], "tebal": tebal, "warna": w}

BAWAAN = {
    "gelembung chat": [K(-85, -60, 85, 40, "#FFFFFF", 30), P("#FFFFFF", (-45, 38), (-65, 80), (-5, 38)),
                       L(-40, -10, 12, "#7B61D9"), L(0, -10, 12, "#7B61D9"), L(40, -10, 12, "#7B61D9")],
    "hati": [L(-32, -20, 40, "#FF5C7A"), L(32, -20, 40, "#FF5C7A"), P("#FF5C7A", (-70, 0), (70, 0), (0, 80))],
    "awan pikiran": [L(-40, 0, 38, "#D9D2F5"), L(0, -25, 45, "#D9D2F5"), L(42, 0, 38, "#D9D2F5"), L(0, 10, 40, "#D9D2F5"), L(-55, 65, 13, "#D9D2F5")],
    "kunci": [L(-40, 0, 38, "#FFD21F"), L(-40, 0, 14, "#7A5A10"), K(-5, -12, 85, 12, "#FFD21F", 6), K(55, 10, 72, 40, "#FFD21F", 3)],
    "kulkas": [K(-55, -90, 55, 90, "#BFE6F2", 16), S(G, 6, (-55, -20), (55, -20)), S(G, 9, (30, -65), (30, -38)), S(G, 9, (30, 0), (30, 40))],
    "buku": [P("#FFF8E7", (0, -45), (-85, -65), (-85, 45), (0, 65)), P("#FFF8E7", (0, -45), (85, -65), (85, 45), (0, 65))],
    "tas": [S(G, 12, (-30, -55), (-20, -85), (20, -85), (30, -55)), K(-65, -60, 65, 80, "#3D7BE0", 34), K(-40, 10, 40, 60, "#2F62B5", 14)],
    "kaca pembesar": [S("#8A5A3B", 24, (25, 25), (75, 75)), L(-15, -15, 55, "#9FE8FF"), L(-32, -32, 12, "#FFFFFF")],
}

BAWAAN.update({
    "gelas": [P("#BFE6F2", (-45, -65), (45, -65), (32, 70), (-32, 70)), P("#4FC3F7", (-36, -15), (36, -15), (29, 60), (-29, 60))],
    "botol": [K(-16, -90, 16, -55, "#2E3A5C", 6), K(-38, -60, 38, 80, "#FFFFFF", 22), K(-36, -5, 36, 35, "#FF6B4A", 4)],
    "kopi": [S("#FFFFFF", 16, (40, -20), (68, -8), (40, 25)), K(-50, -40, 45, 55, "#FFFFFF", 18), K(-40, -34, 35, -18, "#7A4A2A", 6)],
    "hp": [K(-42, -75, 42, 75, "#3A4058", 16), L(-18, -48, 11, "#0D0F18"), L(0, -28, 11, "#0D0F18")],
})

# benda yang wajar dipegang tangan; selain ini tetap melayang sebagai ikon
DIPEGANG = ("buku", "diary", "catatan", "hp", "ponsel", "gelas", "cangkir", "kopi", "teh", "botol", "kunci", "tas",
            "kaca pembesar", "pensil", "pulpen", "surat", "kertas", "payung", "kue", "apel", "bunga", "hadiah", "kado",
            "kamera", "remote", "sikat gigi", "handuk", "bantal", "dompet", "uang", "piring", "sendok")
SAMA = {"diary": "buku", "catatan": "buku", "buku harian": "buku", "ponsel": "hp", "cangkir": "kopi", "teh": "kopi"}

def pegang(visual):
    ada = pustaka()
    for v in visual:
        if v.get("ilustrasi") or v.get("tirai") or v.get("rebah"):
            continue
        nama = str(v.get("ornamen") or v.get("benda") or "")
        if not any(re.search(rf"\b{k}\b", nama) for k in DIPEGANG):
            continue
        nama = SAMA.get(nama, nama)
        pose = v.get("pose")
        v.update(benda="kosong", benda_2="")
        v.pop("ornamen", None)
        # tangan sudah memegang atau menulis: jangan digandakan
        if pose in ("baca", "belajar", "main_hp"):
            continue
        if nama in ada:
            v["barang"] = nama
            if pose != "duduk":
                v["pose"] = "pegang"

def angka(v, batas=100):
    return max(-batas, min(batas, float(v)))

def sah(daftar):
    """Buang apa pun yang bukan bentuk sederhana yang dikenal."""
    hasil = []
    for b in (daftar if isinstance(daftar, list) else [])[:20]:
        try:
            w = str(b["warna"])
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", w):
                continue
            t = b["tipe"]
            if t == "lingkaran":
                hasil.append(L(angka(b["x"]), angka(b["y"]), abs(angka(b["r"])), w))
            elif t == "kotak":
                x = sorted((angka(b["x1"]), angka(b["x2"]))); y = sorted((angka(b["y1"]), angka(b["y2"])))
                hasil.append(K(x[0], y[0], x[1], y[1], w, abs(angka(b.get("r", 0), 50))))
            elif t in ("poligon", "garis"):
                titik = [(angka(p[0]), angka(p[1])) for p in b["titik"][:12]]
                if len(titik) >= (3 if t == "poligon" else 2):
                    hasil.append(P(w, *titik) if t == "poligon" else S(w, max(3, abs(angka(b.get("tebal", 8), 30))), *titik))
        except (KeyError, TypeError, ValueError, IndexError):
            continue
    return hasil

def lukis(d, bentuk, x, y, s):
    p = lambda a, b: (x+a*s, y+b*s)
    for b in bentuk:
        w, t = b["warna"], b["tipe"]
        if t == "lingkaran":
            d.ellipse([*p(b["x"]-b["r"], b["y"]-b["r"]), *p(b["x"]+b["r"], b["y"]+b["r"])], w, G, 5)
        elif t == "kotak":
            kecil = min(b["x2"]-b["x1"], b["y2"]-b["y1"])/2
            d.rounded_rectangle([*p(b["x1"], b["y1"]), *p(b["x2"], b["y2"])], min(b["r"], kecil)*s, w, G, 5)
        elif t == "poligon":
            titik = [p(*q) for q in b["titik"]]
            d.polygon(titik, w)
            d.line(titik+titik[:1], fill=G, width=5, joint="curve")
        else:
            d.line([p(*q) for q in b["titik"]], fill=w, width=int(b["tebal"]*s), joint="curve")

def pustaka():
    isi = dict(BAWAAN)
    try:
        for n, b in json.load(open(BERKAS, encoding="utf-8")).items():
            if sah(b):
                isi[n] = sah(b)
    except (OSError, ValueError, AttributeError):
        pass
    return isi

def gambar(d, nama, t, x, y):
    b = pustaka().get(nama)
    if b:
        muncul = min(1.0, t*4)
        s = muncul + math.sin(muncul*math.pi)*0.2
        if s > 0.1:
            lukis(d, b, x, y+math.sin(t*3)*12, s)

def tanya(bagian):
    minta = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent",
        data=json.dumps({"contents": [{"parts": bagian}], "generationConfig": {"responseMimeType": "application/json"}}).encode(),
        headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"], "Content-Type": "application/json"})
    return json.loads(json.load(urllib.request.urlopen(minta, timeout=90))["candidates"][0]["content"]["parts"][0]["text"])

def buat(nama):
    """Agent penyusun ikon, lalu agent pemeriksa yang melihat hasil gambarnya."""
    b = sah(tanya([{"text": f'Susun ikon kartun sederhana "{nama}" di bidang x,y dari -100 sampai 100 (y ke bawah). '
        'Balas array JSON maks 12 bentuk, digambar berurutan. Jenis: {"tipe":"lingkaran","x","y","r","warna"}, '
        '{"tipe":"kotak","x1","y1","x2","y2","r","warna"}, {"tipe":"poligon","titik":[[x,y]],"warna"}, '
        '{"tipe":"garis","titik":[[x,y]],"tebal","warna"}. warna berformat #RRGGBB.'}]))
    if not b:
        return None
    im = Image.new("RGB", (300, 300), "#6C7BA8")
    lukis(ImageDraw.Draw(im), b, 150, 150, 1.3)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    nilai = tanya([{"text": f'Apakah gambar ini jelas dikenali sebagai "{nama}" dan pantas untuk remaja? Balas JSON {{"lolos": true/false}}'},
                   {"inline_data": {"mime_type": "image/png", "data": base64.b64encode(buf.getvalue()).decode()}}])
    return b if nilai.get("lolos") is True else None

def pasang(kalimat, visual, pilar):
    from lapor import lapor
    lapor("render", "desainer", "menyiapkan ornamen", 1)
    kumpulan = LATAR.get(pilar)
    bebas = [n for n, v in enumerate(visual) if not (v.get("ilustrasi") or v.get("tirai") or v.get("rebah"))]
    if kumpulan:
        for n in bebas:
            if visual[n].get("latar") not in TETAP and not visual[n].get("waktu"):
                visual[n]["latar"] = kumpulan[(n//3) % len(kumpulan)]
    if not os.environ.get("GEMINI_API_KEY"):
        return
    try:
        ada = pustaka()
        pilihan = tanya([{"text": "Untuk tiap kalimat, sebutkan SATU benda/ikon yang paling mewakili isinya (1-2 kata, bahasa Indonesia, huruf kecil), "
            f"atau string kosong. Utamakan yang sudah ada: {list(ada)}. Jangan wajah, orang, logo, atau merek. "
            "Balas array JSON string, jumlah dan urutan sama.\n" + json.dumps(kalimat, ensure_ascii=False)}])
        baru = 0
        for n in bebas:
            nama = str(pilihan[n]).strip().lower()[:30] if n < len(pilihan) else ""
            if not re.fullmatch(r"[a-z0-9 \-]{2,30}", nama):
                continue
            if nama not in ada and baru < 4:
                baru += 1
                bentuk = buat(nama)
                print("Ornamen baru:", nama, "lolos" if bentuk else "ditolak", flush=True)
                if bentuk:
                    ada[nama] = bentuk
                    json.dump({k: v for k, v in ada.items() if k not in BAWAAN},
                              open(BERKAS, "w", encoding="utf-8"), ensure_ascii=False)
            if nama in ada and not visual[n].get("daftar") and not visual[n].get("angka"):
                visual[n].update(ornamen=nama, benda="kosong", benda_2="")
    except Exception as e:
        print("Ornamen dilewati:", type(e).__name__, str(e)[:150], flush=True)

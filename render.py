# Agent Editor Video: naskah.md -> video_short.mp4 (9:16)
import subprocess, sys, re, json, math, os
from PIL import Image, ImageDraw, ImageFont, ImageChops
import random
from matplotlib import font_manager

W, H, FPS = 720, 1280, 24
SUARA = "id-ID-ArdiNeural"   # suara wanita: id-ID-GadisNeural
FONT = font_manager.findfont("DejaVu Sans:bold")
WARNA = ["#FF8A3D", "#33407A", "#6C4AB6", "#139A8B", "#D94F70", "#2B7BC4"]

import glob
pilih = os.environ.get("FILE_NASKAH") or sorted(glob.glob("antrian/*.json"))[-1]
data = json.load(open(pilih, encoding="utf-8"))
kalimat, visual = data["kalimat"], data["visual"]
visual = [x["visual"] if isinstance(x, dict) and isinstance(x.get("visual"), dict) else x for x in visual]
for x in visual:
    if isinstance(x, dict) and x.get("latar") == "otak":
        x["latar"] = "otak_besar"
print("Render:", pilih, data["judul"])

def buat_suara(teks, file):
    import time
    cadangan = "id-ID-GadisNeural"
    for ke, suara in enumerate([SUARA]*4 + [cadangan]*2):
        hasil = subprocess.run(["edge-tts", "--voice", suara, "--rate=+12%",
                                "--text", teks, "--write-media", file + ".mentah.mp3"])
        if hasil.returncode == 0:
            break
        print(f"Suara gagal (percobaan {ke+1}), coba lagi...", flush=True)
        time.sleep(5*(ke+1))
    else:
        raise SystemExit("Layanan suara sedang bermasalah. Jalankan lagi nanti.")
    # pangkas hening di awal dan akhir, sisakan jeda pendek
    potong = "silenceremove=start_periods=1:start_threshold=-40dB"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", file + ".mentah.mp3", "-af",
        f"{potong},areverse,{potong},areverse,apad=pad_dur=0.15", file], check=True)

def lama(file):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
        "format=duration", "-of", "csv=p=0", file]))

SUARA_GEMINI = "Puck"
MODEL_TTS = ["gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"]
GAYA_SUARA = ("Bacakan teks berikut dalam bahasa Indonesia dengan gaya ceria, santai, dan alami, "
              "seperti bercerita ke teman. Jeda antar kalimat singkat. Baca persis sesuai teks.")

def minta_suara(teks):
    import urllib.request, urllib.error, base64, time, wave
    if os.path.exists("narasi.wav"):
        return True      # render ulang memakai suara yang sama
    kunci = os.environ.get("GEMINI_API_KEY")
    if not kunci:
        print("GEMINI_API_KEY tidak ada di render.yml", flush=True)
        return False
    isi = json.dumps({"contents": [{"parts": [{"text": GAYA_SUARA + "\n\n" + teks}]}],
        "generationConfig": {"responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": SUARA_GEMINI}}}}}).encode()
    for model in MODEL_TTS:
        for ke in range(2):
            try:
                r = urllib.request.Request(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    data=isi, headers={"Content-Type": "application/json", "x-goog-api-key": kunci})
                d = json.load(urllib.request.urlopen(r, timeout=300))
                bagian = d["candidates"][0]["content"]["parts"][0]["inlineData"]
                suara = base64.b64decode(bagian["data"])
                if suara[:4] == b"RIFF":
                    open("narasi.wav", "wb").write(suara)
                else:       # PCM 16-bit mono
                    laju = re.search(r"rate=(\d+)", bagian.get("mimeType", ""))
                    with wave.open("narasi.wav", "wb") as w:
                        w.setnchannels(1); w.setsampwidth(2)
                        w.setframerate(int(laju.group(1)) if laju else 24000)
                        w.writeframes(suara)
                print("Suara:", SUARA_GEMINI, "dari", model, flush=True)
                return True
            except urllib.error.HTTPError as e:
                print(model, "gagal:", e.code, e.read()[:300].decode(errors="ignore"), flush=True)
                if e.code in (400, 403, 404, 429):
                    break
            except Exception as e:
                print(model, "bermasalah:", type(e).__name__, str(e)[:200], flush=True)
            time.sleep(25)
    return False

WAKTU_KATA = {}   # nomor kalimat -> detik mulai tiap kata

def dengar_kata(file):
    from faster_whisper import WhisperModel
    model = WhisperModel("small", device="cpu", compute_type="int8")
    segmen, _ = model.transcribe(file, language="id", word_timestamps=True,
                                 condition_on_previous_text=False)
    return [(w.word, w.start, w.end) for s_ in segmen for w in s_.words]

def cocokkan(daftar_teks, dengar):
    """Cocokkan kata naskah dengan kata yang terdengar -> (mulai, selesai) tiap kata naskah."""
    from difflib import SequenceMatcher
    bersih = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
    kata = [(i, bersih(k)) for i, t_ in enumerate(daftar_teks) for k in t_.split()]
    huruf_n = "".join(k for _, k in kata)
    huruf_d, waktu_d = "", []
    for w, m, a_ in dengar:
        w = bersih(w)
        for j in range(len(w)):
            huruf_d += w[j]
            waktu_d.append((m+(a_-m)*j/len(w), m+(a_-m)*(j+1)/len(w)))
    peta = [None]*len(huruf_n)
    for blok in SequenceMatcher(None, huruf_n, huruf_d, autojunk=False).get_matching_blocks():
        for j in range(blok.size):
            if blok.size >= 3:
                peta[blok.a+j] = waktu_d[blok.b+j]
    cocok = sum(x is not None for x in peta)/max(1, len(peta))
    hasil, pos = [], 0
    for i, k in kata:
        ada = [x for x in peta[pos:pos+len(k)] if x]
        hasil.append([i, ada[0][0] if ada else None, ada[-1][1] if ada else None])
        pos += len(k)
    for n_, h in enumerate(hasil):      # isi kata yang tidak dikenali dari tetangganya
        if h[1] is None:
            kiri = hasil[n_-1][2] if n_ else 0.0
            kanan = next((x[1] for x in hasil[n_+1:] if x[1] is not None), kiri+0.3)
            sisa = next((j for j, x in enumerate(hasil[n_:]) if x[1] is not None), len(hasil)-n_)
            h[1], h[2] = kiri, kiri+max(0.0, kanan-kiri)/max(1, sisa)
    return hasil, cocok

def potong_narasi(daftar_teks):
    if not minta_suara("\n\n".join(daftar_teks)):
        return False
    try:
        hasil, cocok = cocokkan(daftar_teks, dengar_kata("narasi.wav"))
    except Exception as e:
        print("Penyelarasan gagal:", type(e).__name__, str(e)[:200], flush=True)
        return False
    print(f"Kecocokan suara dengan naskah: {cocok:.0%}", flush=True)
    if cocok < 0.7:
        return False
    total = lama("narasi.wav")
    per = [[h for h in hasil if h[0] == i] for i in range(len(daftar_teks))]
    for i, ks in enumerate(per):
        awal_, akhir_ = ks[0][1], ks[-1][2]
        kiri = (per[i-1][-1][2]+awal_)/2 if i else 0.0
        kanan = (akhir_+per[i+1][0][1])/2 if i+1 < len(per) else total
        a_ = max(kiri, awal_-0.12)
        b_ = min(kanan, akhir_+0.28)
        if b_-a_ < 0.3:
            print("Potongan kalimat", i+1, "terlalu pendek", flush=True)
            return False
        WAKTU_KATA[i] = [max(0.0, k[1]-a_) for k in ks]
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{a_:.3f}", "-t", f"{b_-a_:.3f}",
            "-i", "narasi.wav", "-ar", "44100", f"suara{i}.mp3"], check=True)
    return True

def font(n):
    return ImageFont.truetype(FONT, n)

G = "#1B1B2A"

def latar(d, nama, t, warna, kasur=True):
    if nama in ("kamar", "sekolah", "kantor"):
        d.rectangle([0, 0, W, H], {"kamar": "#3B3566", "sekolah": "#E9C77B", "kantor": "#9DB7C9"}[nama])
        d.rectangle([0, 920, W, H], "#7A5540")
        if nama == "kamar":
            d.rounded_rectangle([60, 290, 300, 560], 20, "#152046", G, 10)
            d.ellipse([200, 320, 260, 380], "#FFF1A8")
            if kasur:      # saat rebahan hanya ada satu kasur
                d.rounded_rectangle([430, 760, 760, 920], 30, "#6C8CD5", G, 8)
        elif nama == "sekolah":
            d.rounded_rectangle([60, 270, 660, 620], 16, "#2F6B4F", "#8A5A3B", 18)
            d.text((360, 340), "A B C  1 2 3", font=font(44), fill="#E8F5E9", anchor="mm")
        else:
            for x in (50, 270, 490):
                d.rectangle([x, 290, x+180, 620], "#DFF1FA", G, 8)
            d.rectangle([0, 820, 190, 850], "#5B3B2A", G, 5)
    elif nama == "meja_kerja":
        d.rectangle([0, 0, W, H], "#E8B98A")
        d.rectangle([0, 920, W, H], "#7A5540")
        d.rounded_rectangle([50, 320, 310, 345], 8, "#8A5A3B", G, 5)        # rak buku
        for i, c in enumerate(("#D94F70", "#2B7BC4", "#139A8B", "#FFD21F", "#6C4AB6")):
            d.rectangle([70+i*38, 250+i % 2*14, 100+i*38, 320], c, G, 4)
        d.ellipse([520, 250, 650, 380], "#FFF8E7", G, 8)                    # jam dinding
        d.line([(585, 315), (585, 270)], fill=G, width=8)
        d.line([(585, 315), (585+35*math.cos(t), 315+35*math.sin(t))], fill="#E5533D", width=6)
        d.rectangle([0, 760, 220, 790], "#5B3B2A", G, 6)                    # meja
        d.rectangle([25, 790, 45, 920], "#5B3B2A", G, 4)
        d.rounded_rectangle([45, 640, 185, 735], 10, "#2E3A5C", G, 6)       # monitor
        d.line([(115, 735), (115, 760)], fill=G, width=12)
        for k in (-1, 0, 1):                                                # tanaman
            d.ellipse([640+k*38-28, 770-abs(k)*-20-70, 640+k*38+28, 790-abs(k)*-20], "#3E9B5F", G, 5)
        d.rounded_rectangle([605, 830, 680, 920], 12, "#C96A3D", G, 6)
    elif nama == "kamar_mandi":
        d.rectangle([0, 0, W, H], "#BFE6EE")
        for x in range(0, W, 90):
            d.line([(x, 0), (x, 920)], fill="#9CCFDB", width=4)
        for y in range(0, 920, 90):
            d.line([(0, y), (W, y)], fill="#9CCFDB", width=4)
        d.rectangle([0, 920, W, H], "#5E8C99")
        d.line([(0, 250), (120, 250), (150, 290)], fill="#8A97A8", width=22)
        d.chord([105, 270, 215, 340], 180, 360, "#8A97A8", G, 6)
        for i in range(36):
            x, y = 110+(i*37) % 120+(i % 5)*6, 320+(t*520+i*97) % 560
            d.line([(x, y), (x+4, y+26)], fill="#3FA9E0", width=6)
    elif nama == "halaman":
        d.rectangle([0, 0, W, H], "#6B4F3A")
        d.rounded_rectangle([50, 230, 670, 920], 24, "#FFF8E7", G, 9)
        aktif = int(t*3) % 9
        for i in range(9):
            y = 290+i*68
            if i == aktif:
                d.rounded_rectangle([80, y-18, 640, y+30], 10, "#FFE14D")
            d.line([(100, y+6), (600-(i*67) % 160, y+6)], fill="#7A7A8C", width=14)
    elif nama == "otak_besar":
        d.rectangle([0, 0, W, H], "#2B2350")
        for dx, dy in ((-150, -30), (0, -110), (150, -30), (-110, 90), (110, 90), (0, 30)):
            d.ellipse([360+dx-130, 470+dy-115, 360+dx+130, 470+dy+115], "#E8779B", G, 8)
        for dx, dy in ((-190, -20), (-80, -130), (50, -135), (170, -40), (-130, 90), (100, 100), (-20, -20)):
            d.arc([360+dx-55, 470+dy-40, 360+dx+55, 470+dy+40], 200, 20, "#B8476C", 11)
            d.arc([360+dx-20, 470+dy, 360+dx+70, 470+dy+65], 20, 190, "#B8476C", 11)
        d.line([(360, 290), (345, 370), (372, 450), (352, 540), (362, 625)], fill=G, width=8, joint="curve")
        for i in range(7):
            a = i*0.9+t*1.5
            px, py = 360+310*math.cos(a), 470+250*math.sin(a)
            d.ellipse([px-18, py-18, px+18, py+18], "#FFE14D", G, 5)
    elif nama == "pohon_apel":
        d.rectangle([0, 0, W, H], "#8FD3F4")
        d.ellipse([-250, 800, 950, 1350], "#7CC66B")
        d.rectangle([0, 930, W, H], "#4E9A4A")
        d.polygon([(75, 960), (105, 520), (165, 520), (200, 960)], "#7A5036", G)
        for x, y, q in ((60, 430, 150), (220, 340, 170), (400, 390, 135), (120, 300, 130)):
            d.ellipse([x-q, y-q, x+q, y+q], "#3E8E4E", G, 6)
        for x, y in ((70, 420), (210, 300), (330, 440), (160, 500), (420, 350)):
            d.ellipse([x-24, y-24, x+24, y+24], "#E5483F", G, 5)
        jatuh = 450+min(1.0, max(0.0, t-0.5)/0.7)**2*170
        d.ellipse([336, jatuh-24, 384, jatuh+24], "#E5483F", G, 5)
    elif nama == "taman":
        d.rectangle([0, 0, W, H], "#8FD3F4")
        d.ellipse([520, 270, 640, 390], "#FFE14D")
        for x, y in ((90, 330), (330, 260)):
            for dx in (0, 45, 90):
                d.ellipse([x+dx, y-(25 if dx == 45 else 0), x+dx+75, y+55], "white")
        d.ellipse([-200, 720, 480, 1200], "#7CC66B")
        d.ellipse([300, 760, 1000, 1220], "#63B35A")
        d.rectangle([0, 920, W, H], "#4E9A4A")
        for x in (75, 650):
            d.rectangle([x-18, 690, x+18, 930], "#7A5036", G, 5)
            d.ellipse([x-90, 540, x+90, 730], "#3E8E4E", G, 6)
        for i in range(60):
            x, y = (i*131) % W, 945+(i*53) % 320
            d.line([(x-8, y-14), (x, y), (x+8, y-14)], fill="#3B7F38", width=4)
    elif nama == "dapur":
        d.rectangle([0, 0, W, H], "#F6D7A7")
        for x in range(30, 660, 220):
            d.rounded_rectangle([x, 240, x+200, 430], 14, "#C9855A", G, 7)
            d.ellipse([x+165, 325, x+185, 345], "#FFF1A8", G, 3)
        d.rectangle([0, 760, W, 920], "#8FB9A8", G, 7)
        d.rectangle([0, 920, W, H], "#A86F4C")
    elif nama == "kafe":
        d.rectangle([0, 0, W, H], "#7B4B3A")
        for i in range(8):
            d.pieslice([i*90, 200, i*90+90, 300], 0, 180, "#F25F5C" if i % 2 else "#FFF3E0")
        d.rounded_rectangle([70, 360, 650, 700], 20, "#BFE3F0", G, 10)
        d.line([(360, 360), (360, 700)], fill=G, width=8)
        for x in (150, 570):
            d.line([(x, 0), (x, 170)], fill=G, width=5)
            d.pieslice([x-45, 140, x+45, 230], 180, 360, "#FFE14D", G, 5)
        d.rectangle([0, 920, W, H], "#4E2F27")
    elif nama == "perpustakaan":
        d.rectangle([0, 0, W, H], "#5A3A2E")
        warna_buku = ("#E4572E", "#17BEBB", "#FFC914", "#76B041", "#8E5BB5")
        for baris in range(4):
            y = 330+baris*170
            for i in range(17):
                t_buku = 100+(i*29+baris*17) % 45
                d.rectangle([20+i*40, y-t_buku, 52+i*40, y], warna_buku[(i+baris) % 5], G, 4)
            d.rectangle([0, y, W, y+18], "#C9975F", G, 4)
        d.rectangle([0, 920, W, H], "#3B2A25")
    elif nama == "ruang_tamu":
        d.rectangle([0, 0, W, H], "#8FBCBB")
        d.rounded_rectangle([90, 300, 300, 500], 10, "#FFF8E7", "#8A5A3B", 14)
        d.polygon([(110, 480), (180, 370), (240, 440), (265, 400), (285, 480)], "#76B041")
        d.line([(580, 420), (580, 920)], fill=G, width=12)
        d.polygon([(520, 430), (550, 320), (610, 320), (640, 430)], "#FFE14D", G)
        d.rounded_rectangle([40, 700, 680, 930], 50, "#E4785A", G, 9)
        d.rectangle([0, 920, W, H], "#B98B62")
    elif nama == "kota":
        d.rectangle([0, 0, W, H], "#1D2B53")
        for i, x in enumerate(range(-20, W, 125)):
            atas = 380+(i*137) % 260
            d.rectangle([x, atas, x+110, 920], "#38426B" if i % 2 else "#2A3358", G, 5)
            for wy in range(atas+25, 880, 55):
                for wx in (x+18, x+66):
                    nyala = (wx+wy+int(t*1.5)) % 7 > 2
                    d.rectangle([wx, wy, wx+24, wy+28], "#FFE14D" if nyala else "#121a36")
        d.rectangle([0, 920, W, H], "#22252F")
        for x in range(-100, W, 180):
            x2 = x+(t*90) % 180
            d.rectangle([x2, 1040, x2+90, 1058], "#FFF8E7")
    elif nama == "bintang":
        d.rectangle([0, 0, W, H], "#141B41")
        for i in range(70):
            px, py = (i*173) % W, (i*97) % 700
            rr = 2+(i+int(t*4)) % 4
            d.ellipse([px-rr, py-rr, px+rr, py+rr], "white")
        d.ellipse([500, 250, 640, 390], "#FFF1A8")
        d.ellipse([470, 230, 600, 360], "#141B41")
        d.ellipse([-250, 850, 620, 1400], "#27385F")
        d.ellipse([200, 890, 1100, 1450], "#1F2D4D")
    elif nama == "kamar_senja":
        d.rectangle([0, 0, W, H], "#5B4A8A")
        d.rounded_rectangle([430, 270, 660, 560], 24, "#F2A07B", G, 10)
        d.ellipse([500, 420, 590, 510], "#FFD98A")
        d.line([(545, 270), (545, 560)], fill=G, width=8)
        for i in range(9):
            x_ = 40+i*80
            d.ellipse([x_-9, 235+int(math.sin(i)*14), x_+9, 253+int(math.sin(i)*14)], "#FFE9A0")
        d.rectangle([0, 920, W, H], "#453563")
    elif nama == "gym":
        d.rectangle([0, 0, W, H], "#34406B")
        for x in (40, 280, 520):
            d.rounded_rectangle([x, 300, x+170, 620], 20, "#8FB8E8", G, 8)
        d.rectangle([0, 920, W, H], "#8A5A3B")
        for y in range(960, H, 70):
            d.line([(0, y), (W, y)], fill="#6E452C", width=5)
    elif nama == "otot":
        d.rectangle([0, 0, W, H], "#8E2F45")
        for i in range(14):
            y = i*100 + math.sin(t*3+i)*18
            d.rounded_rectangle([-60, y, W+60, y+62], 31, "#B8435C")
    else:
        d.rectangle([0, 0, W, H], warna)
        for i in range(0, 360, 30):
            d.pieslice([-700, -250, W+700, H+450], i+t*8, i+t*8+14, (255, 255, 255, 22))

def anggota(d, titik, warna, tebal):
    d.line(titik, fill=G, width=tebal+12, joint="curve")
    d.line(titik, fill=warna, width=tebal, joint="curve")
    x, y = titik[-1]
    d.ellipse([x-22, y-22, x+22, y+22], warna, G, 6)

def karakter(d, t, pose, buka, baju="#19B3A6", rambut="#3A2418", kacamata=False, rasa="", barang=""):
    if baju == "#FF6B4A":
        baju = "#19B3A6"
    gelap = tuple(int(int(baju[i:i+2], 16)*0.78) for i in (1, 3, 5))
    kulit, celana = "#FFD9B3", "#2E3A5C"
    x, y = W//2, 610 + int(math.sin(t*3)*6)
    if pose == "senang":
        y -= int(abs(math.sin(t*6))*45)
    if pose == "lemas":
        y += 35
    if pose == "duduk":
        y += 85
    if pose == "lompat":
        y -= int(abs(math.sin(t*5))*85)
    if pose == "jalan":
        x += int(math.sin(t*1.8)*55)
        y -= int(abs(math.sin(t*7))*14)
    u = min(1.0, t/0.45) - 1
    u = 1 + 2.7*u**3 + 1.7*u**2          # gerak luwes dengan sedikit membal
    kx = x + int(math.sin(t*2)*7)        # kepala bergoyang halus
    if pose == "kursi":
        y = 672 + int(math.sin(t*3)*3)
        kx = x + int(math.sin(t*2)*7)
        d.rounded_rectangle([x-135, y+5, x+135, y+235], 34, "#4A5578", G, 8)        # sandaran
        d.line([(x, y+255), (x, 985)], fill=G, width=30)
        d.line([(x-110, 990), (x+110, 990)], fill=G, width=22)
        for k in (-1, 0, 1):
            d.ellipse([x+k*110-17, 985, x+k*110+17, 1019], "#2A2F45", G, 5)
        d.rounded_rectangle([x-150, y+232, x+150, y+272], 18, "#5B6890", G, 7)      # dudukan
        for k in (-1, 1):
            kaki = [(x+k*40, y+228), (x+k*100, y+252), (x+k*92, 985)]
            d.line(kaki, fill=G, width=54, joint="curve")
            d.line(kaki, fill=celana, width=40, joint="curve")
            d.rounded_rectangle([x+k*100-38, 970, x+k*100+38, 1004], 16, G)
    if pose == "leher":
        kx = x + int(math.sin(t*2.4)*42)     # kepala miring kiri-kanan
    for k in (() if pose in ("duduk", "kursi") else (-1, 1)):   # kaki dan sepatu
        langkah = max(0, math.sin(t*7+(k > 0)*math.pi))*34 if pose == "jalan" else 0
        y -= int(langkah)
        d.line([(x+k*38, y+225), (x+k*48, y+370)], fill=G, width=48)
        d.line([(x+k*38, y+225), (x+k*48, y+370)], fill=celana, width=34)
        d.rounded_rectangle([x+k*48-36+k*10, y+355, x+k*48+36+k*10, y+392], 18, G)
        d.rounded_rectangle([x+k*48-32+k*10, y+378, x+k*48+32+k*10, y+388], 5, "white")
        y += int(langkah)
    if pose == "duduk":
        for k in (-1, 1):
            kaki = [(x+k*40, y+232), (x+k*165, y+272), (x-k*25, y+292)]
            d.line(kaki, fill=G, width=56, joint="curve")
            d.line(kaki, fill=celana, width=42, joint="curve")
            d.rounded_rectangle([x-k*25-36, y+270, x-k*25+36, y+308], 18, G)
    d.rectangle([kx-22, y+30, kx+22, y+65], kulit, G, 6)
    naik = int((math.sin(t*5)+1)*55)
    lengan = []
    for k in (-1, 1):
        bahu = (x+k*66, y+100)
        siku, tangan = (x+k*128, y+160), (x+k*140, y+228)
        tuju = None
        if pose == "angkat":
            tuju = ((x+k*175, y+110-naik//2), (x+k*165, y+40-naik*2))
        elif pose == "senang":
            tuju = ((x+k*165, y+45), (x+k*195, y-50))
        elif pose == "lambai" and k == 1:
            tuju = ((x+168, y+70), (x+180+int(math.sin(t*9)*45), y-45))
        elif pose == "pinggang":
            tuju = ((x+k*155, y+150), (x+k*82, y+200))
        elif pose == "bahu":
            tuju = ((x+k*130, y+175), (x+k*195, y+95+int(math.sin(t*4)*14)))
        elif pose == "rentang":
            tuju = ((x+k*165, y+105), (x+k*232, y+80+int(math.sin(t*4+k)*30)))
        elif pose == "lompat":
            tuju = ((x+k*165, y+30), (x+k*165, y-75))
        elif pose == "jalan":
            tuju = ((x+k*120, y+165), (x+k*135+int(math.sin(t*7)*40), y+220))
        elif pose == "lemas":
            tuju = ((x+k*100, y+190), (x+k*95, y+292))
        elif pose == "pegang" and k == 1:
            tuju = ((x+160, y+175), (x+112, y+150))
        elif pose == "baca":
            tuju = ((x+k*120, y+185), (x+k*78, y+150))
        elif pose == "main_hp":
            tuju = ((x+k*125, y+180), (x+k*42, y+140))
        elif pose == "tunjuk" and k == 1:
            tuju = ((x+168, y+95), (x+228, y+20+int(math.sin(t*6)*10)))
        elif pose == "pikir" and k == 1:
            tuju = ((x+122, y+168), (x+40, y+52))
        elif pose == "minum" and k == 1:
            tuju = ((x+160, y+125), (x+90, y+25))
        elif pose == "duduk":
            tuju = ((x+k*130, y+180), (x+k*128, y+250))
        elif pose == "kursi":
            tuju = ((x+k*125, y+170), (x+k*70, y+232))
        elif pose == "regang":          # dua tangan ke atas, condong kiri-kanan
            ayun = int(math.sin(t*2.6)*38)
            tuju = ((x+k*178+ayun//2, y-25), (x+k*142+ayun, y-205))
        elif pose == "bahu_putar":      # siku berputar, tangan di bahu
            a = t*4.5
            tuju = ((x+k*(172+math.cos(a)*26), y+105+math.sin(a)*55), (x+k*78, y+88+math.sin(a)*12))
        elif pose == "leher" and k == 1:
            tuju = ((x+185, y+55), (x+150+int(math.sin(t*2.4)*20), y-85))
        elif pose == "belajar":
            tuju = ((x+k*135, y+178), (x+k*75+(int(math.sin(t*11)*14) if k == 1 else 0), y+212))
        elif pose == "diam":
            tangan = (tangan[0]+int(math.sin(t*2.5+k)*14), tangan[1])
        if tuju:
            siku, tangan = [tuple(a+(b-a)*u for a, b in zip(p, q)) for p, q in zip((siku, tangan), tuju)]
        lengan.append((bahu, siku, tangan))
    def lengkung(bahu, siku, tangan):
        c = [siku[n]+(siku[n]-(bahu[n]+tangan[n])/2)*0.7 for n in (0, 1)]
        return [tuple((1-u)**2*bahu[n] + 2*(1-u)*u*c[n] + u*u*tangan[n] for n in (0, 1))
                for u in (q/40 for q in range(41))]
    def bulat(titik, jari, warna):
        for (px, py), rr in zip(titik, jari):
            d.ellipse([px-rr, py-rr, px+rr, py+rr], warna)
    jalur = [lengkung(*l) for l in lengan]
    for p in jalur:                          # garis luar, di belakang badan
        bulat(p, [24-6*q/40+6 for q in range(41)], G)
    d.rounded_rectangle([x-92, y+52, x+92, y+262], 48, gelap, G, 8)     # jaket + bayangan
    d.rounded_rectangle([x-80, y+60, x+80, y+240], 42, baju)
    for j, yy in enumerate(range(y+74, y+228, 13)):
        for xx in range(x-68+(j % 2)*6, x+70, 13):
            d.line([(xx-3, yy-3), (xx, yy), (xx+3, yy-3)], fill=gelap, width=2)
    d.arc([x-48, y+25, x+48, y+92], 0, 180, G, 8)
    for k in (-1, 1):
        d.line([(x+k*20, y+88), (x+k*24, y+142)], fill="white", width=7)
    d.rounded_rectangle([x-55, y+178, x+55, y+232], 20, gelap, G, 6)
    for (bahu, siku, tangan), p in zip(lengan, jalur):
        tebal = [22-7*q/40 for q in range(41)]
        bulat(p[14:], [r+6 for r in tebal[14:]], G)
        bulat(p[:29], tebal[:29], baju)      # lengan jaket
        bulat(p[29:], tebal[29:], kulit)
        bulat(p[27:30], [tebal[28]+3]*3, gelap)   # manset
        hx, hy = tangan
        d.ellipse([hx-22, hy-22, hx+22, hy+22], kulit, G, 6)
    if pose == "angkat":
        by = tangan[1]
        d.line([(x-245, by), (x+245, by)], fill=G, width=18)
        for k in (-1, 1):
            d.rounded_rectangle([x+k*245-28, by-75, x+k*245+28, by+75], 16, "#555A7A", G, 7)
    hy = y-62
    for k in (-1, 1):                    # telinga
        d.ellipse([kx+k*114-22, hy-18, kx+k*114+22, hy+32], kulit, G, 7)
    d.rounded_rectangle([kx-116, hy-112, kx+116, hy+108], 100, kulit, G, 8)
    if baju == "#19B3A6":     # Anggik: rambut keriting
        for dx, dy, q in ((-108,-48,34),(-88,-98,44),(-42,-128,50),(18,-134,52),(74,-116,48),(108,-72,42),
                          (114,-30,30),(-56,-84,34),(-8,-94,34),(44,-86,32)):
            d.ellipse([kx+dx-q, hy+dy-q, kx+dx+q, hy+dy+q], rambut, G, 5)
        for dx, dy in ((-62,-108),(-10,-116),(46,-110),(84,-84)):
            d.ellipse([kx+dx-34, hy+dy-26, kx+dx+34, hy+dy+26], rambut)
    else:                     # teman dan orang tua: rambut pendek
        d.chord([kx-124, hy-142, kx+124, hy+62], 180, 360, rambut, G, 7)
    kedip = int(t*10) % 29 == 28
    lirik = int(math.sin(t*1.7)*6)
    for k in (-1, 1):
        ex, ey = kx+k*46, hy+2
        if pose in ("senang", "lompat"):
            d.arc([ex-26, ey-10, ex+26, ey+30], 195, 345, G, 10)
        elif kedip or pose == "lemas":
            d.line([(ex-24, ey+4), (ex+24, ey+4)], fill=G, width=9)
        else:
            d.ellipse([ex-29, ey-31, ex+29, ey+31], "white", G, 6)
            d.ellipse([ex-15+lirik, ey-13, ex+15+lirik, ey+19], G)
            d.ellipse([ex-7+lirik, ey-9, ex+3+lirik, ey+1], "white")
        miring = {"lemas": -14, "pikir": 10*k, "senang": 0}.get(pose, 0)
        d.line([(ex-26, ey-48+k*miring//2), (ex+26, ey-48-k*miring//2)], fill=rambut, width=10)
        d.ellipse([ex+k*20-20, ey+38, ex+k*20+20, ey+56], (250, 176, 160, 255))
    for k in (-1, 1):
        ex = kx+k*46
        if rasa == "marah":
            d.line([(ex-k*28, hy-58), (ex+k*26, hy-36)], fill=G, width=13)
        elif rasa == "kaget":
            d.arc([ex-30, hy-88, ex+30, hy-44], 200, 340, G, 10)
        elif rasa == "ngantuk":
            d.chord([ex-30, hy-31, ex+30, hy+33], 180, 360, kulit, G, 5)
    if rasa == "bingung":
        d.line([(kx+20, hy-68), (kx+72, hy-52)], fill=G, width=11)
    if rasa == "ngantuk":
        for i in range(3):
            d.text((kx+140+i*34, hy-70-i*44-int(t*18) % 20), "z", font=font(34+i*10), fill="white",
                   stroke_width=4, stroke_fill=G)
    my = hy+66
    if rasa in ("kaget", "ngantuk"):
        d.ellipse([kx-22, my-18, kx+22, my+(34 if rasa == "kaget" else 20)], "#7A2030", G, 6)
    elif buka:
        d.chord([kx-28, my-22, kx+28, my+26], 0, 180, "#7A2030", G, 6)
    elif pose == "lemas":
        d.arc([kx-30, my, kx+30, my+36], 200, 340, G, 8)
    else:
        d.arc([kx-34, my-28, kx+34, my+16], 25, 155, G, 8)
    if kacamata:
        for k in (-1, 1):
            d.ellipse([kx+k*46-38, hy-37, kx+k*46+38, hy+41], outline=G, width=7)
    if pose == "lemas":
        for k in (-1, 1):
            jy = hy-40 + (t*120+60*k) % 130
            d.ellipse([kx+k*140-13, jy, kx+k*140+13, jy+34], "#4FC3F7", G, 4)
    if barang:                       # benda di tangan, jari digambar di atasnya
        if pose == "duduk":
            bx, by = x, y+235
        else:
            bx, by = x+112, y+150
        isi = ornamen.pustaka().get(barang)
        if isi:
            ornamen.lukis(d, isi, bx, by-48, 0.8)
            for j in (-1, 0, 1):
                d.ellipse([bx+j*17-11, by-10, bx+j*17+11, by+14], "#FFD9B3", G, 4)
    if pose == "main_hp":
        d.rounded_rectangle([x-48, y+78, x+48, y+202], 18, "#3A4058", G, 7)
        d.rounded_rectangle([x-38, y+88, x+4, y+130], 10, "#262A3D", G, 3)     # modul kamera
        for cx_, cy_ in ((x-26, y+100), (x-8, y+118)):
            d.ellipse([cx_-8, cy_-8, cx_+8, cy_+8], "#0D0F18", "#8A93AE", 3)
        d.ellipse([x-8, y+150, x+8, y+166], "#8A93AE")
        for k in (-1, 1):      # jari memegang sisi HP
            for j in range(3):
                d.ellipse([x+k*48-13, y+128+j*17, x+k*48+13, y+146+j*17], kulit, G, 4)
    if rasa.startswith("hp:") or pose == "dengar":
        d.arc([kx-142, hy-178, kx+142, hy+70], 180, 360, G, 26)
        d.arc([kx-139, hy-175, kx+139, hy+67], 182, 358, "#FF6B6B", 14)
        for k in (-1, 1):
            d.rounded_rectangle([kx+k*128-28, hy-30, kx+k*128+28, hy+58], 24, "#FF6B6B", G, 7)
    if pose == "baca":
        for k in (-1, 1):
            d.polygon([(x, y+120), (x+k*100, y+95), (x+k*100, y+200), (x, y+222)], "#FFF8E7", G)
            d.line([(x, y+120), (x+k*100, y+95), (x+k*100, y+200), (x, y+222), (x, y+120)], fill=G, width=7)
            for j in range(3):
                d.line([(x+k*18, y+140+j*22), (x+k*84, y+124+j*22)], fill="#9A9AA8", width=5)
    if pose in ("bahu_putar", "leher"):     # panah arah gerakan
        pusat = [(x-215, y+60), (x+215, y+60)] if pose == "bahu_putar" else [(x, hy-205)]
        for i, (ax, ay) in enumerate(pusat):
            awal = (t*160) % 360 if pose == "bahu_putar" else 200
            d.arc([ax-45, ay-45, ax+45, ay+45], awal, awal+140 if pose == "leher" else awal+250, "#FFE14D", 12)
    if pose == "minum":
        d.rounded_rectangle([x+40, y-25, x+100, y+85], 18, "white", G, 7)

def benda(d, nama, t, px=590):
    x, y = px, 360 + int(math.sin(t*3)*14)
    r = min(1.0, t*4)
    r = r + math.sin(r*math.pi)*0.2   # muncul memantul
    def kotak(a, b, c, e, isi):
        d.rounded_rectangle([x+a*r, y+b*r, x+c*r, y+e*r], 14*r, isi, G, 7)
    if r <= 0.1:
        return
    if nama in ("baterai_habis", "baterai_isi", "powerbank"):
        p = min(1.0, t/1.6)
        if nama == "baterai_habis":
            p = 1-p
        kotak(-20, -112, 20, -85, G)
        kotak(-60, -90, 60, 110, "white")
        if p > 0.05:
            d.rectangle([x-44*r, y+(95-170*p)*r, x+44*r, y+95*r],
                        "#3DD68C" if p > 0.3 else "#FF4F6D")
        if nama != "baterai_habis":
            d.polygon([(x+10*r, y-55*r), (x-28*r, y+20*r), (x, y+20*r), (x-10*r, y+75*r),
                       (x+30*r, y-5*r), (x+4*r, y-5*r)], "#FFE14D", G)
    elif nama == "barbel":
        d.line([(x-85*r, y), (x+85*r, y)], fill=G, width=16)
        kotak(-105, -60, -65, 60, "#555A7A")
        kotak(65, -60, 105, 60, "#555A7A")
    elif nama == "botol":
        kotak(-25, -110, 25, -70, G)
        kotak(-60, -75, 60, 100, "white")
        kotak(-42, -10, 42, 45, "#FF6B4A")
    elif nama == "gelas":
        d.polygon([(x-62*r, y-90*r), (x+62*r, y-90*r), (x+45*r, y+95*r), (x-45*r, y+95*r)], "#FFFFFF", G)
        d.polygon([(x-52*r, y-35*r), (x+52*r, y-35*r), (x+40*r, y+85*r), (x-40*r, y+85*r)], "#4FC3F7")
        d.line([(x-62*r, y-90*r), (x-45*r, y+95*r), (x+45*r, y+95*r), (x+62*r, y-90*r)], fill=G, width=8)
    elif nama == "kue":
        d.pieslice([x-85*r, y-50*r, x+85*r, y+110*r], 180, 360, "#F4A261", G, 7)
        d.chord([x-85*r, y-50*r, x+85*r, y+110*r], 215, 325, "#F25F9C", G, 5)
        d.ellipse([x-18*r, y-85*r, x+18*r, y-49*r], "#E63946", G, 5)
    elif nama == "laptop":
        kotak(-85, -80, 85, 40, "#222639")
        kotak(-68, -64, 68, 24, "#F7FBFF")
        if int(t*2) % 2:
            d.line([(x-50*r, y-45*r), (x-50*r, y-15*r)], fill=G, width=6)
        kotak(-105, 45, 105, 75, "#B9C6D9")
    elif nama == "hp":
        kotak(-55, -100, 55, 100, "#222639")
        kotak(-40, -75, 40, 65, "#9FE8FF")
    elif nama == "buku":
        kotak(-95, -65, 0, 65, "#FFF8E7")
        kotak(0, -65, 95, 65, "#FFF8E7")
    elif nama == "jam":
        d.ellipse([x-90*r, y-90*r, x+90*r, y+90*r], "white", G, 9)
        for panjang, laju in ((65, 4), (42, 0.5)):
            d.line([(x, y), (x+panjang*r*math.sin(t*laju), y-panjang*r*math.cos(t*laju))], fill=G, width=9)
    elif nama == "air":
        d.polygon([(x, y-100*r), (x-52*r, y+5*r), (x+52*r, y+5*r)], "#4FC3F7")
        d.ellipse([x-55*r, y-38*r, x+55*r, y+70*r], "#4FC3F7", G, 6)
    elif nama == "otak":
        for dx, dy in ((-40, -15), (0, -40), (40, -15), (-30, 30), (30, 30)):
            d.ellipse([x+(dx-45)*r, y+(dy-42)*r, x+(dx+45)*r, y+(dy+42)*r], "#FF9BB5", G, 6)
    elif nama == "petir":
        d.polygon([(x+15*r, y-100*r), (x-50*r, y+15*r), (x-5*r, y+15*r), (x-20*r, y+100*r),
                   (x+55*r, y-20*r), (x+10*r, y-20*r)], "#FFE14D", G)
    elif nama == "matahari":
        for i in range(8):
            a = i*math.pi/4+t
            d.line([(x+68*r*math.cos(a), y+68*r*math.sin(a)), (x+105*r*math.cos(a), y+105*r*math.sin(a))],
                   fill="#FFB800", width=12)
        d.ellipse([x-55*r, y-55*r, x+55*r, y+55*r], "#FFE14D", G, 7)
    elif nama == "robot":
        d.line([(x, y-75*r), (x, y-108*r)], fill=G, width=8)
        d.ellipse([x-12*r, y-124*r, x+12*r, y-100*r], "#FF4F6D", G, 5)
        kotak(-70, -75, 70, 25, "#B9C6D9")
        for k in (-1, 1):
            d.ellipse([x+(k*30-17)*r, y-48*r, x+(k*30+17)*r, y-14*r], "#4FC3F7", G, 5)
        kotak(-45, 35, 45, 100, "#8A97A8")
    elif nama == "balon":
        kotak(-95, -75, 95, 45, "white")
        d.polygon([(x-50*r, y+40*r), (x-70*r, y+100*r), (x-5*r, y+40*r)], "white", G)
        for i in (-1, 0, 1):
            naik = abs(math.sin(t*5+i))*12
            d.ellipse([x+i*45*r-13, y-28-naik, x+i*45*r+13, y-2-naik], "#6C4AB6")
    elif nama == "lampu":
        for i in range(7):
            a = math.pi+i*math.pi/6
            d.line([(x+80*r*math.cos(a), y+80*r*math.sin(a)), (x+112*r*math.cos(a), y+112*r*math.sin(a))], fill="#FFE14D", width=10)
        d.ellipse([x-62*r, y-70*r, x+62*r, y+54*r], "#FFE14D", G, 7)
        kotak(-28, 45, 28, 95, "#8A97A8")
    elif nama == "kopi":
        d.arc([x+30*r, y-30*r, x+100*r, y+40*r], 270, 90, G, 14)
        kotak(-60, -45, 55, 75, "#FFF8E7")
        for i in (-28, 12):
            d.line([(x+i+math.sin(t*4+j+i)*9, y-60-j*22) for j in range(4)], fill="white", width=8, joint="curve")
    elif nama == "headphone":
        d.arc([x-80*r, y-85*r, x+80*r, y+75*r], 180, 360, G, 18)
        kotak(-100, -15, -55, 75, "#F25F5C")
        kotak(55, -15, 100, 75, "#F25F5C")
        d.text((x+math.sin(t*3)*20, y-int(t*30) % 50), "\u266a", font=font(60), fill="#FFE14D", stroke_width=4, stroke_fill=G)
    elif nama == "piala":
        d.arc([x-95*r, y-70*r, x-25*r, y+10*r], 90, 270, "#FFB800", 14)
        d.arc([x+25*r, y-70*r, x+95*r, y+10*r], 270, 90, "#FFB800", 14)
        d.chord([x-62*r, y-135*r, x+62*r, y+40*r], 0, 180, "#FFD21F", G, 7)
        kotak(-14, 38, 14, 75, "#FFB800")
        kotak(-50, 72, 50, 102, "#8A5A3B")
    elif nama == "catatan":
        kotak(-75, -100, 75, 100, "#FFF8E7")
        for i in range(3):
            yy = y+(-55+i*52)*r
            d.line([(x-5*r, yy), (x+55*r, yy)], fill="#7A7A8C", width=9)
            if t > 0.4+i*0.45:
                d.line([(x-55*r, yy), (x-42*r, yy+13), (x-20*r, yy-15)], fill="#2E9E5B", width=11)
    elif nama == "target":
        for rr, isi in ((95, "#F25F5C"), (68, "white"), (42, "#F25F5C"), (16, "white")):
            d.ellipse([x-rr*r, y-rr*r, x+rr*r, y+rr*r], isi, G, 4)
        maju = max(0, 1-t*1.5)*140
        d.line([(x+maju, y-maju), (x+85+maju, y-85-maju)], fill=G, width=11)
    elif nama == "bintang_emas":
        titik = [(x+(100 if i % 2 == 0 else 45)*r*math.sin(i*math.pi/5+math.sin(t*2)*0.3),
                  y-(100 if i % 2 == 0 else 45)*r*math.cos(i*math.pi/5+math.sin(t*2)*0.3)) for i in range(10)]
        d.polygon(titik, "#FFE14D", G)
    elif nama == "hati":
        d.ellipse([x-70*r, y-60*r, x+5*r, y+15*r], "#FF4F6D")
        d.ellipse([x-5*r, y-60*r, x+70*r, y+15*r], "#FF4F6D")
        d.polygon([(x-66*r, y-5*r), (x+66*r, y-5*r), (x, y+75*r)], "#FF4F6D")
    elif nama == "tanya":
        d.text((x, y), "?", font=font(int(190*r)), fill="#FFE14D", anchor="mm",
               stroke_width=8, stroke_fill=G)

CAHAYA = Image.new("L", (W, H), 0)
TEPI = Image.new("L", (W, H), 0)
_c, _t = ImageDraw.Draw(CAHAYA), ImageDraw.Draw(TEPI)
for r in range(520, 0, -10):
    _c.ellipse([W/2-r, 640-r, W/2+r, 640+r], fill=int(75*(1-r/520)**1.3))
for i in range(60):
    _t.rectangle([i*4, i*6, W-i*4, H-i*6], outline=int(120*(1-i/60)**2), width=6)

def buat_tekstur():
    acak = random.Random(7)
    halus = Image.frombytes("L", (W, H), bytes(128+acak.randint(-7, 7) for _ in range(W*H)))
    kasar = Image.frombytes("L", (W//6, H//6), bytes(128+acak.randint(-5, 5) for _ in range((W//6)*(H//6))))
    return ImageChops.add(halus, kasar.resize((W, H), Image.BICUBIC), 1, -128).convert("RGB")
TEKSTUR = buat_tekstur()

import ilustrasi
import ornamen

def mulus(x):
    x = max(0.0, min(1.0, x))
    return x*x*(3-2*x)

def lenting(x, kuat=1.7):
    """0 -> 1 dengan overshoot: lewat sedikit lalu kembali."""
    x = max(0.0, min(1.0, x)) - 1
    return 1 + (kuat+1)*x**3 + kuat*x**2

def judul_sampul(im, judul, t):
    """Judul besar di adegan pembuka (juga jadi calon sampul)."""
    kata = re.sub(r"^(kenapa|mengapa|cara)\s+", "", judul.strip(" ?!."), flags=re.I).upper().split()[:5]
    baris = []
    for k in kata:          # paling banyak 3 baris pendek supaya hurufnya besar
        if baris and (len(" ".join(baris[-1]+[k])) <= 13 or len(baris) == 3):
            baris[-1].append(k)
        else:
            baris.append([k])
    lapis = Image.new("RGBA", (W, 390))
    d = ImageDraw.Draw(lapis)
    for i, b in enumerate([" ".join(x) for x in baris if x]):
        f = font(92)
        while d.textlength(b, font=f) > W-130 and f.size > 40:
            f = font(f.size-4)
        d.text((W/2, 70+i*115), b, font=f, fill="#FFE14D" if i else "white", anchor="mm", stroke_width=12, stroke_fill=G)
    s = 0.8+0.2*lenting(t/0.45, 3)
    lapis = lapis.resize((int(W*s), int(390*s)), Image.BICUBIC).rotate(-3, resample=Image.BICUBIC)
    im.paste(lapis, ((W-lapis.width)//2, 245-lapis.height//2), lapis)

def gambar(t, durasi, teks, v, warna):
    if v.get("sampul"):
        warna = v["warna_sampul"]
    im = Image.new("RGB", (W, H), warna)
    d = ImageDraw.Draw(im, "RGBA")
    if v.get("sampul"):         # sinar berputar berwarna cerah
        for i in range(14):
            a = i*math.pi/7+t*0.35
            d.polygon([(360, 760), (360+1500*math.cos(a), 760+1500*math.sin(a)),
                       (360+1500*math.cos(a+0.22), 760+1500*math.sin(a+0.22))], (255, 255, 255, 45))
    else:
        latar(d, v.get("latar"), t, warna, not v.get("rebah"))
    bayang = Image.new("L", (1, H), 0)   # gradasi gelap ke bawah
    for y in range(H):
        bayang.putpixel((0, y), int(130*(y/H)**2))
    im.paste((15, 10, 30), (0, 0), bayang.resize((W, H)))
    im.paste((255, 244, 214), (0, 0), CAHAYA)
    d = ImageDraw.Draw(im, "RGBA")
    for i in range(14):                  # partikel melayang
        px = (i*197+int(math.sin(t+i)*30)) % W
        py = (H - (t*(25+i % 4*12)+i*131)) % H
        rr = 4+i % 5*3
        d.ellipse([px-rr, py-rr, px+rr, py+rr], (255, 255, 255, 45))
    if v.get("pose") == "senang":        # garis semangat
        for i in range(12):
            a = i*math.pi/6 + t*0.6
            d.line([(360+270*math.cos(a), 600+270*math.sin(a)), (360+330*math.cos(a), 600+330*math.sin(a))],
                   fill=(255, 255, 255, 150), width=9)
    for yy in range(30, H, 56):          # titik-titik halus
        for xx in range(30, W, 56):
            d.ellipse([xx-3, yy-3, xx+3, yy+3], (255, 255, 255, 18))
    d.ellipse([W/2-170, 965, W/2+170, 1005], (0, 0, 0, 70))
    lawan = {"teman": ("#3D7BE0", G, False), "orangtua": ("#8E5BB5", "#B9B9C6", True)}.get(v.get("teman"))
    n = v.get("_n", 0)
    masuk = 0 if v.get("sampul") else 1-lenting(t/0.5)
    geser = masuk*(-200 if n % 2 else 200) if n % 3 != 2 else 0
    pipih = math.sin(min(1, max(0, t-0.3)/0.35)*math.pi)*0.05
    rebah = bool(v.get("rebah"))
    gerak = v.get("gerak")
    if gerak:       # ganti gerakan di tengah kalimat bila ada dua
        v = dict(v, pose=gerak[min(len(gerak)-1, int(t/durasi*len(gerak)))])
        lawan, geser = None, 0
    if rebah:
        lawan = None
    def tempel(cx, skala, *arg, **kw):
        lapis = Image.new("RGBA", (W, H))
        karakter(ImageDraw.Draw(lapis), *arg, **kw)
        lw, lh = int(W*skala*(1+pipih)), int(H*skala*(1-pipih))
        kecil = lapis.resize((lw, lh), Image.BILINEAR)
        if rebah:
            ilustrasi.tidur(im, lapis, t)
        else:       # napas dan ayunan halus supaya tidak kaku
            lh2 = int(lh*(1+0.014*math.sin(t*4.2)))
            kecil = lapis.resize((lw, lh2), Image.BILINEAR).rotate(0 if gerak else math.sin(t*2.1)*1.7, resample=Image.BILINEAR, center=(lw/2, lh2*0.78))
            im.paste(kecil, (int(cx-lw/2), int(1000-1000*lh2/H)), kecil)
    if v.get("ilustrasi"):
        ilustrasi.gambar(im, t, v, font)
    elif gerak:
        tempel(360, 1.0, t, v["pose"], int(t*8) % 2)
    elif lawan:
        reaksi = {"senang": "senang", "lemas": "tunjuk", "tunjuk": "pikir", "minum": "senang"}.get(v.get("pose"), "diam")
        tempel(190-geser, 0.7, t+1.3, reaksi, False, *lawan)
        tempel(500+geser, 0.8, t, v.get("pose"), int(t*8) % 2, rasa=v.get("rasa_", v.get("rasa", "")), barang=v.get("barang", ""))
    else:
        posisi_x = (360, 360, 415, 305)[n % 4] if not v.get("daftar") else 360
        besar = 1.0 if n % 3 != 2 else 0.65+0.35*lenting(t/0.45, 2.2)
        if v.get("sampul"):
            posisi_x, besar, geser = 360, 0.86+0.08*lenting(t/0.5, 3), 0
        if v.get("pose") in ("belajar", "dengar", "duduk"):
            posisi_x, besar, geser, pipih = 360, 1.0, 0, 0
        tempel(posisi_x+geser, besar, t, v.get("pose"), int(t*8) % 2 if v.get("pose") != "dengar" else 0,
               rasa=v.get("rasa_", v.get("rasa", "")),
               barang=v.get("barang", ""))
    d = ImageDraw.Draw(im, "RGBA")
    if v.get("tirai"):
        for i in range(8):
            d.rounded_rectangle([60+i*75, 668+(i % 2)*8, 142+i*75, 1045], 34,
                                "#5FB8D6" if i % 2 else "#7FD0E8", "#1B1B2A", 5)
        d.line([(40, 668), (680, 668)], fill="#8A97A8", width=14)
        for i in range(12):
            bx, br_ = 90+i*52, 16+i % 3*9
            by_ = 670+int(math.sin(t*3+i)*5)
            d.ellipse([bx-br_, by_-br_, bx+br_, by_+br_], "white", "#9CCFDB", 4)
    if v.get("pose") == "belajar":
        for x_ in (80, 610):
            d.rectangle([x_, 850, x_+30, 1010], "#6E452C", G, 5)
        d.rectangle([90, 850, 630, 1012], "#8F5A36", G, 7)       # panel depan, kaki tertutup
        d.line([(360, 870), (360, 995)], fill="#6E452C", width=6)
        for x_ in (315, 405):
            d.ellipse([x_-9, 925, x_+9, 943], "#FFD21F", G, 3)
        d.rounded_rectangle([40, 815, 680, 868], 16, "#B9794B", G, 7)
        d.polygon([(285, 790), (425, 784), (438, 826), (272, 830)], "#FFF8E7", G)
        for j in range(3):
            d.line([(300, 798+j*9), (408, 795+j*9)], fill="#9A9AA8", width=3)
        px_ = 435+int(math.sin(t*11)*14)
        d.line([(px_, 815), (px_+42, 755)], fill=G, width=16)
        d.line([(px_, 815), (px_+42, 755)], fill="#FFD21F", width=9)
        d.rounded_rectangle([95, 760, 150, 818], 10, "#4FC3F7", G, 6)      # gelas
        d.arc([135, 772, 175, 806], 270, 90, G, 7)
    if v.get("musik_on"):
        for i in range(5):
            naik = (t*90+i*120) % 420
            nx = (150, 575)[i % 2]+math.sin(t*3+i)*24
            ny = 700-naik
            warna_ = ("#FFE14D", "#FF8FB1", "#9FE8FF")[i % 3]
            d.ellipse([nx-16, ny, nx+12, ny+22], warna_, G, 4)
            d.line([(nx+10, ny+10), (nx+10, ny-42), (nx+32, ny-32)], fill=warna_, width=7)
    butir = [str(x) for x in v.get("daftar") or []][:3]
    if not butir:
        # properti di sisi berlawanan dari karakter
        sisi = 130 if n % 4 == 1 and not v.get("angka") else 590
        benda(d, v.get("benda"), t, sisi)
        if v.get("ornamen"):
            ornamen.gambar(d, v["ornamen"], t, sisi, 370)
    p = mulus(t/durasi)
    mode = v.get("_n", 0) % 4
    z, fx, fy = 1+0.09*p, 0.5, 0.45
    if v.get("ilustrasi") == "jurnal":
        z = 1.0            # kartu tidak di-zoom supaya tidak terpotong
    if rebah or gerak or v.get("ilustrasi") or v.get("sampul"):
        mode = 0                  # tanpa zoom besar supaya tidak terpotong
    if mode == 1 and not v.get("ilustrasi") and not v.get("daftar") and v.get("benda") in (None, "kosong"):    # close-up
        z, fy = 1.22+0.05*p, 0.5
    elif mode == 2:
        z, fx = 1.07, 0.35+0.3*p
    elif mode == 3:
        z = 1.12-0.11*p
    if t < 0.25 and not v.get("sampul"):
        z += (0.25-t)*0.5
    getar = math.sin(t*60)*max(0, 0.4-t)*14 if v.get("pose") == "lemas" else 0
    cw, ch = W/z, H/z
    x0 = min(max((W-cw)*fx+getar, 0), W-cw)
    y0 = (H-ch)*fy
    im = im.resize((W, H), Image.BILINEAR, box=(x0, y0, x0+cw, y0+ch))
    im.paste((12, 8, 28), (0, 0), TEPI)
    im = ImageChops.add(im, TEKSTUR, 1, -128)
    d = ImageDraw.Draw(im)
    for i, isi in enumerate(butir):
        muncul = (t - i*durasi*0.8/len(butir))*5
        if muncul > 0:
            geser = (1-lenting(muncul))*300
            d.rounded_rectangle([110+geser, 240+i*62, 610+geser, 292+i*62], 18, "#20202C", "#FFD21F", 4)
            d.text((360+geser, 266+i*62), isi[:28], font=font(30), fill="white", anchor="mm")
    if v.get("angka") and t < 1.4:
        d.text((110, 340), v["angka"], font=font(int(120+110*lenting(t/0.35, 2.5))), fill="#FFE14D",
               anchor="mm", stroke_width=12, stroke_fill=G)
    label = str(v.get("label", "")).upper()
    if v.get("sampul"):
        judul_sampul(im, v["sampul"], t)
        d = ImageDraw.Draw(im)
        label = ""
    if label:
        f = font(46)
        while d.textlength(label, font=f) > W-100:
            f = font(f.size-2)
        l = d.textlength(label, font=f)/2 + 28
        turun = (1-lenting(t/0.35, 2.5))*80
        stiker = Image.new("RGBA", (W, 130))
        s2 = ImageDraw.Draw(stiker)
        s2.rounded_rectangle([W/2-l+7, 22, W/2+l+7, 118], 22, G)
        s2.rounded_rectangle([W/2-l, 14, W/2+l, 110], 22, "#FFE14D" if len(label) % 2 else "white", G, 6)
        s2.text((W/2, 62), label, font=f, fill=G, anchor="mm")
        stiker = stiker.rotate(3 if len(label) % 2 else -3, resample=Image.BICUBIC)
        im.paste(stiker, (0, int(95-turun)), stiker)
        d = ImageDraw.Draw(im)
    # subtitle: 3 kata sekali tampil, kata aktif disorot
    kata = teks.split()
    bobot = [len(k)+2 for k in kata]
    posisi, jumlah, aktif = t/durasi*sum(bobot), 0, len(kata)-1
    for i, x in enumerate(bobot):
        jumlah += x
        if posisi < jumlah:
            aktif = i
            break
    if v.get("waktu") and len(v["waktu"]) == len(kata):     # sorot kata tepat saat diucapkan
        aktif = max([j for j, w_ in enumerate(v["waktu"]) if w_ <= t+0.05] or [0])
    mulai_kata = aktif//3*3
    if not (v.get("sampul") and t < 1.0):        # detik pertama bersih untuk sampul
        potong = kata[mulai_kata:mulai_kata+3]
        f = font(52)
        if d.textlength(" ".join(potong), font=f) > W-90:
            f = font(46)
        baris = [[]]
        for i, k in enumerate(potong, mulai_kata):
            calon = " ".join([w for _, w in baris[-1]]+[k])
            if baris[-1] and d.textlength(calon, font=f) > W-90:
                baris.append([])
            baris[-1].append((i, k))
        lebar = max(d.textlength(" ".join(w for _, w in b), font=f) for b in baris)
        d.rounded_rectangle([(W-lebar)/2-28, 1062, (W+lebar)/2+28, 1090+68*len(baris)], 24, "#1C1726", "#FFD21F", 5)
        for n_b, b in enumerate(baris):
            x = (W-d.textlength(" ".join(w for _, w in b), font=f))/2
            for i, k in b:
                d.text((x, 1110+n_b*68-(6 if i == aktif else 0)), k, font=f,
                       fill="#FFE14D" if i == aktif else "white", anchor="lm", stroke_width=5, stroke_fill=G)
                x += d.textlength(k+" ", font=f)
    if 0.04 < t < 0.16 and not v.get("sampul"):                   # sapuan tipis, tidak menutup layar
        tepi = (W+400)*mulus((t-0.04)/0.12)-200
        d.polygon([(tepi, 0), (tepi+170, 0), (tepi+10, H), (tepi-160, H)], "#FFD21F")
    d.rectangle([0, 0, W*(v.get("_n", 0)+t/durasi)/v.get("_jml", 1), 10], "#FFD21F")
    return im

# rapikan pilihan agent: daftar maksimal 2 adegan dan tidak berurutan, tanpa gym untuk topik non-olahraga
olahraga = any(k in " ".join(kalimat).lower() for k in ("olahraga", "gym", "otot", "latihan fisik"))
visual = [dict(x) if isinstance(x, dict) else {} for x in visual]
jumlah, sebelumnya = 0, False
for v in visual:
    pakai = bool(v.get("daftar")) and jumlah < max(2, len(visual)//5) and not sebelumnya
    v["daftar"] = v["daftar"][:3] if pakai else []
    jumlah, sebelumnya = jumlah+pakai, pakai
    if pakai and v.get("pose") in ("senang", "angkat"):
        v["pose"] = "tunjuk"
    if not olahraga:
        if v.get("pose") == "angkat":
            v["pose"] = "senang"
        if v.get("latar") in ("gym", "otot"):
            v["latar"] = "kamar"

# adegan yang kosong diisi otomatis supaya tidak polos
visual += [{} for _ in range(len(kalimat)-len(visual))]
KATA = (("air", "air"), ("otak", "otak"), ("pikir", "otak"), ("baca", "buku"), ("buku", "buku"), ("catat", "buku"),
        ("jam", "jam"), ("waktu", "jam"), ("pagi", "matahari"), ("hp", "hp"), ("ponsel", "hp"), ("energi", "petir"))
for n, (teks, v) in enumerate(zip(kalimat, visual)):
    kata = re.findall(r"[a-z]+", teks.lower())
    if not v.get("pose"):
        v["pose"] = ("tunjuk", "pikir", "diam", "senang")[n % 4]
    if not v.get("latar"):
        v["latar"] = ("kamar", "sinar", "sekolah", "sinar", "kantor")[n % 5]
    if not v.get("benda"):
        v["benda"] = next((b for k, b in KATA if any(w.startswith(k) for w in kata)), "tanya" if "?" in teks else "kosong")
    if not v.get("label"):
        v["label"] = " ".join([w for w in kata if len(w) > 4][:2])

for teks, v in zip(kalimat, visual):
    kecil = teks.lower()
    v["angka"] = next((a for k, a in (("pertama", "1"), ("kedua", "2"), ("ketiga", "3")) if kecil.startswith((k, "langkah "+k, "yang "+k))), "")
    if not v.get("rasa"):
        v["rasa"] = next((r for r, ks in (("ngantuk", ("ngantuk", "lelah", "capek")), ("kaget", ("ternyata", "tiba-tiba", "panik")),
                          ("marah", ("kesal", "marah")), ("bingung", ("bingung", "lupa", "kenapa")))
                          if any(k in kecil for k in ks)), "")
    if v.get("benda") == "buku" and v.get("latar") != "halaman":
        v["pose"], v["benda"] = "baca", "kosong"
    elif v.get("benda") == "hp":
        v["pose"], v["benda"] = "main_hp", "kosong"
    if v.get("latar") in ("halaman", "otak_besar"):
        v["benda"], v["daftar"] = "kosong", []

pikir = 0
for teks, v in zip(kalimat, visual):
    kecil = teks.lower()
    v["rebah"] = any(k in kecil for k in ("rebahan", "berbaring", "tiduran"))
    if v["rebah"]:
        v.update(latar="kamar", pose="diam", benda="kosong", daftar=[])
    elif re.search(r"\b(jalan kaki|jalan-jalan|jalan santai|jalan sore|jalan pagi|taman|luar rumah|udara segar)\b", kecil):
        v.update(latar="taman", pose="senang", benda="kosong")
    elif v.get("latar") == "halaman" and not any(k in kecil for k in ("baca", "buku", "halaman", "paragraf")):
        v["latar"] = "sinar"
    if v.get("pose") == "pikir":
        pikir += 1
        if pikir % 3 != 1:
            v["pose"] = ("tunjuk", "diam")[pikir % 2]

baca = otak = 0
for n, v in enumerate(visual):
    if v.get("pose") == "baca":
        baca += 1
        if baca > 3 or (n and visual[n-1].get("pose") == "baca"):
            v["pose"] = ("tunjuk", "pikir", "diam")[n % 3]
    if v.get("latar") == "otak_besar":
        otak += 1
        if otak > 2:
            v["latar"] = "sinar"
    if n > 1 and v.get("latar") == visual[n-1].get("latar") == visual[n-2].get("latar"):
        v["latar"] = next(x for x in ("sinar", "kantor", "sekolah") if x != v.get("latar"))
    if v.get("rasa") == "ngantuk" and not any(k in kalimat[n].lower() for k in ("ngantuk", "lelah", "capek", "tidur")):
        v["rasa"] = ""

# pemeriksaan akhir: pose, latar, benda, label, dan daftar harus cocok dengan kalimat
label_lama = set()
for teks, v in zip(kalimat, visual):
    kecil = teks.lower()
    malam = re.search(r"\b(malam|tidur|begadang|rebahan)", kecil)
    luar = re.search(r"\b(jalan kaki|jalan-jalan|jalan santai|jalan sore|jalan pagi|taman|luar rumah|udara segar)\b", kecil)
    if v.get("latar") == "taman" and not luar:
        v["latar"] = "kamar" if malam else "sinar"
    if malam and v.get("benda") == "matahari":
        v["benda"] = "kosong"
    if not olahraga and v.get("benda") == "barbel":
        v["benda"] = "kosong"
    masalah = re.search(r"berantakan|stres|lelah|capek|susah|jengkel|buruk|drop|cemas|pusing", kecil)
    solusi = re.search(r"\b(biar|supaya|agar|nggak|tidak)\b", kecil)
    if masalah and not solusi and v.get("pose") in ("senang", "angkat"):
        v["pose"] = "lemas"
    if re.search(r"\b(komentar|follow|ikuti|subscribe)\b", kecil):
        v["daftar"] = []
    label = str(v.get("label", "")).strip().lower()
    if label in label_lama or "keriting" in label or "rambut" in label:
        # pengganti: dua kata penting dari kalimatnya sendiri
        abai = set("yang dengan untuk kamu sudah tetapi saat juga sering kali bisa jadi itu ini akan pada dari karena kalau maka namun apa apakah kenapa semacam tersebut pernahkah merasa biasanya sambil supaya agar lebih sangat saja harus perlu dalam secara berikut jangan tidak nggak adalah bahwa meski demikian bukan berarti coba mulai pertama kedua ketiga semua pernah rambut keriting".split())
        v["label"] = " ".join([w for w in re.findall(r"[a-z]+", kecil) if len(w) > 3 and w not in abai][:2])
    label_lama.add(label)

# variasi: latar, gerak, dan properti tidak diulang berdekatan
def pilih_baru(calon, riwayat, jarak):
    for c in calon:
        if c not in riwayat[-jarak:]:
            return c
    return min(calon, key=lambda c: max((i for i, r in enumerate(riwayat) if r == c), default=-1))

def putar(isi, n):
    k = n % max(1, len(isi))
    return isi[k:] + isi[:k]

LATAR_UMUM = ["kamar", "ruang_tamu", "kafe", "perpustakaan", "dapur", "sinar", "kota", "bintang", "kantor", "sekolah"]
LATAR_KATA = ((r"rumah|kamar", ["kamar", "ruang_tamu", "dapur"]), (r"malam|tidur|begadang", ["kamar", "bintang", "kota"]),
              (r"kerja|kantor|tugas|rencana", ["kantor", "kafe"]), (r"belajar|buku|sekolah|cerdas|pintar", ["perpustakaan", "sekolah"]),
              (r"makan|minum|masak", ["dapur", "kafe"]), (r"umum|orang lain", ["kafe", "kota"]))
BENDA_KATA = ((r"botol", "botol"), (r"\bair\b|segelas|minum|dehidrasi|hidrasi|cairan", "gelas"),
              (r"alarm|\bjam\b|deadline", "jam"), (r"cemilan|camilan|gula|manis", "kue"),
              (r"laptop|layar|ngetik|artikel", "laptop"), (r"ngomong|bicara|suara|cerita|komentar", "balon"), (r"cerdas|pintar|ide|solusi", "lampu"),
              (r"rencana|langkah|tips|catat", "catatan"), (r"tujuan|fokus|target", "target"), (r"dengar|audio", "headphone"),
              (r"santai|pagi|kopi", "kopi"), (r"berhasil|hebat|juara", "piala"), (r"robot|mainan", "robot"), (r"otak|pikir", "otak"))
GERAK = ["tunjuk", "pinggang", "rentang", "diam", "jalan", "pikir", "bahu", "lambai"]
BENDA_UMUM = ["lampu", "bintang_emas", "kopi", "catatan", "target", "headphone", "balon"]
r_latar, r_pose, r_benda = [], [], []
for n, (teks, v) in enumerate(zip(kalimat, visual)):
    kecil = teks.lower()
    if not v.get("rebah") and v.get("latar") not in ("halaman", "otak_besar", "taman", "kamar_mandi", "gym", "otot"):
        cocok = next((c for k, c in LATAR_KATA if re.search(k, kecil)), [])
        v["latar"] = pilih_baru(putar(cocok, n) + putar(LATAR_UMUM, n), r_latar, 4)
    r_latar.append(v.get("latar"))
    if not v.get("rebah") and v.get("pose") not in ("baca", "main_hp", "lemas", "minum", "angkat"):
        if re.search(r"komentar|follow|ikuti", kecil):
            v["pose"] = "lambai"
        elif v.get("pose") == "senang" and "lompat" not in r_pose[-4:]:
            v["pose"] = "lompat"
        elif v.get("pose") in r_pose[-3:]:
            v["pose"] = pilih_baru(putar(GERAK, n), r_pose, 3)
    r_pose.append(v.get("pose"))
    v["benda_2"] = ""
    if v.get("latar") not in ("halaman", "otak_besar") and not v.get("daftar") and not v.get("rebah"):
        cocok = [b for k, b in BENDA_KATA if re.search(k, kecil)]
        asal = [v["benda"]] if v.get("benda") not in (None, "", "kosong", "tanya") else []
        v["benda"] = pilih_baru(cocok + asal + putar(BENDA_UMUM, n), r_benda, 3)
        r_benda.append(v["benda"])
    if v.get("angka"):
        v["daftar"] = []      # angka besar dan daftar tidak saling menimpa

riwayat, hp_akhir = [], -9
for n, (teks, v) in enumerate(zip(kalimat, visual)):
    kecil = teks.lower()
    musik_ = bool(re.search(r"musik|lagu|playlist|headphone|dengar|spotify", kecil)) and not re.search(r"matikan|tanpa musik|hening", kecil)
    duduk = bool(re.search(r"belajar|materi|tugas|ujian|catat|tulis|hafal", kecil)) and not re.search(r"komentar|follow", kecil)
    if duduk and riwayat[-2:] != ["belajar", "belajar"] and not v.get("rebah"):
        v.update(pose="belajar", latar=v.get("latar") if v.get("latar") in ("kamar", "perpustakaan", "kafe") else "kamar", teman="")
    elif musik_ and riwayat[-1:] != ["dengar"] and not v.get("rebah"):
        v.update(pose="dengar", teman="")
    if v.get("pose") == "main_hp":
        if n-hp_akhir < 4:
            v["pose"] = ("tunjuk", "pikir", "diam")[n % 3]
        else:
            hp_akhir = n
    v["musik_on"] = musik_
    v["rasa_"] = ("hp:" if musik_ and v.get("pose") == "belajar" else "") or v.get("rasa", "")
    # hiasan hanya kalau memang disebut di kalimat
    v["benda"] = next((b for k, b in BENDA_KATA if re.search(k, kecil)), "kosong")
    v["benda_2"] = ""
    if v.get("pose") in ("belajar", "dengar"):
        v["benda"] = "kosong"
    if v.get("latar") == "otak_besar" and v["benda"] == "otak":
        v["benda"] = "kosong"
    if re.search(r"\b(minum|segelas)\b", kecil) and not v.get("rebah") and not re.search(r"komentar|favorit", kecil):
        v.update(pose="minum", benda="botol" if "botol" in kecil else "jam" if "alarm" in kecil else "gelas")
    bebas_hp = re.search(r"(tanpa|matikan|jauhkan|menjauhkan|simpan) +(dulu +)?(hp|ponsel|gawai)", kecil)
    sebut_hp = re.search(r"\b(hp|hpmu|ponsel|gawai|scroll|notif|notifikasi)\b", kecil)
    if v.get("pose") == "main_hp" and (bebas_hp or not sebut_hp):
        v["pose"] = ("tunjuk", "pikir", "diam")[n % 3]
    if bebas_hp and v.get("benda") == "hp":
        v["benda"] = "kosong"
    if re.search(r"newton|apel|gravitasi", kecil):
        v.update(latar="pohon_apel", pose="duduk", benda="kosong", teman="", daftar=[], rebah=False, angka="")
    elif (re.search(r"duduk|hening|menyendiri", kecil) and riwayat[-2:] != ["duduk", "duduk"] and not v.get("rebah")
          and not v.get("daftar") and not re.search(r"komentar|follow", kecil)):
        v.update(pose="duduk", teman="")
    riwayat.append(v.get("pose"))

from lapor import lapor
lapor("render", "studio", "merekam suara Puck", 2)
def cek_visual():
    """Gambar satu cuplikan tiap adegan, lalu minta Gemini mengganti yang tidak cocok."""
    import base64, io, urllib.request
    kunci = os.environ.get("GEMINI_API_KEY")
    if not kunci:
        return
    boleh = {"latar": "sinar kamar sekolah kantor kamar_mandi halaman otak_besar taman dapur kafe perpustakaan ruang_tamu kota bintang pohon_apel".split(),
             "pose": "diam tunjuk senang pikir lemas duduk jalan baca belajar minum".split(),
             "benda": "kosong gelas botol kue laptop hp buku jam air otak lampu kopi headphone catatan target".split()}
    ganti_ = 0
    for awal in range(0, len(kalimat), 6):
        bagian = [{"text": "Ini cuplikan adegan video kartun. Untuk adegan yang gambarnya BERTENTANGAN atau tidak nyambung "
            "dengan kalimatnya, balas pengganti. Pilihan sah: " + json.dumps(boleh) +
            '. Balas array JSON [{"n": nomor, "latar": "...", "pose": "...", "benda": "..."}]; array kosong jika semua cocok.'}]
        for n in range(awal, min(awal+6, len(kalimat))):
            v = visual[n]
            v["_n"], v["_jml"] = n, len(kalimat)
            buf = io.BytesIO()
            gambar(1.6, 3.0, kalimat[n], v, WARNA[n % len(WARNA)]).resize((360, 640)).save(buf, "JPEG", quality=80)
            bagian += [{"text": f"Adegan {n}: {kalimat[n]}"},
                       {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode()}}]
        try:
            minta = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent",
                data=json.dumps({"contents": [{"parts": bagian}],
                                 "generationConfig": {"responseMimeType": "application/json"}}).encode(),
                headers={"x-goog-api-key": kunci, "Content-Type": "application/json"})
            teks_ = json.load(urllib.request.urlopen(minta, timeout=90))["candidates"][0]["content"]["parts"][0]["text"]
            for g in json.loads(teks_):
                n = int(g.get("n", -1))
                if awal <= n < min(awal+6, len(kalimat)) and not visual[n].get("tirai") and not visual[n].get("rebah"):
                    for k_, sah in boleh.items():
                        if g.get(k_) in sah:
                            visual[n][k_] = g[k_]
                    ganti_ += 1
        except Exception as e:
            print("Cek visual dilewati:", type(e).__name__, str(e)[:150])
    print("Cek visual: adegan diperbaiki =", ganti_, flush=True)

cek_visual()
k_ = sum(map(ord, kalimat[0])) % len(WARNA)     # minus 4: urutan warna beda tiap video
WARNA = WARNA[k_:] + WARNA[:k_]
pakai_puck = potong_narasi(kalimat)
# minus 10: suara tidak boleh berganti, lebih baik tidak jadi video
if not pakai_puck and os.environ.get("WAJIB_PUCK") == "1":
    sys.exit("Suara Puck gagal. Video tidak dibuat, dicoba lagi di jadwal berikutnya.")
if not pakai_puck:
    print("PERINGATAN: memakai suara cadangan edge-tts", flush=True)
if os.environ.get("GITHUB_STEP_SUMMARY"):
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
        f.write(f"Suara: {'Puck (Gemini)' if pakai_puck else 'CADANGAN edge-tts'}\n\n")

for teks, v in zip(kalimat, visual):
    kecil = teks.lower()
    if v.get("daftar"):
        v["angka"] = ""                       # angka tidak tertutup daftar
    if v.get("pose") == "angkat" and not re.search(r"barbel|angkat beban|\bgym\b", kecil):
        v["pose"] = "tunjuk"
    if re.search(r"\bpagi\b|sepanjang hari|\bsiang\b", kecil) and v.get("latar") in ("kota", "bintang", "kamar"):
        v["latar"] = "taman"
    if re.search(r"\bmandi\b|shower|guyur", kecil):
        v.update(latar="kamar_mandi", pose="diam", benda="kosong", benda_2="", teman="", daftar=[],
                 rebah=False, tirai=True)

for v in visual:      # perbaikan dari agent Kritikus menang atas aturan otomatis
    if isinstance(v, dict) and isinstance(v.get("kunci"), dict):
        v.update(v["kunci"])

# rapikan adegan supaya cocok dengan cerita (berlaku juga atas pilihan Gemini)
kerja = bool(re.search(r"\bkursi|meja kerja|kantor", " ".join(kalimat).lower()))
for n, (teks, v) in enumerate(zip(kalimat, visual)):
    kecil = teks.lower()
    v.pop("gerak", None)
    if v.get("rebah") or v.get("tirai"):
        continue
    ganti_latar = ("kantor", "meja_kerja", "sinar")[n//2 % 3] if kerja else "sinar"
    if not re.search(r"\b(malam|tidur|begadang)", kecil) and v.get("latar") in ("kota", "bintang"):
        v["latar"] = ganti_latar
    if kerja and v.get("latar") in ("kamar", "ruang_tamu", "sekolah", "kafe", "perpustakaan", "dapur", "pohon_apel"):
        v["latar"] = ganti_latar
    if kerja and v.get("latar") in ("kantor", "sinar", "meja_kerja", "taman"):
        v["latar"] = ganti_latar
    if v.get("latar") == "otak_besar" and not re.search(r"otak|pikir|ingat|fokus|memori", kecil):
        v["latar"] = ganti_latar
    if v.get("pose") == "baca" and not re.search(r"baca|buku", kecil):
        v["pose"] = "tunjuk"
    gerak = []
    if re.search(r"tangan (ke )?atas|angkat(lah)? (kedua )?tangan|mengangkat (kedua )?tangan", kecil):
        gerak.append("regang")
    if re.search(r"\bbahu", kecil) and re.search(r"putar|regang", kecil):
        gerak.append("bahu_putar")
    if re.search(r"\bleher", kecil) and re.search(r"putar|regang|miring|tarik", kecil):
        gerak.append("leher")
    if not gerak and re.search(r"regang|bergerak|lakukan sekarang|coba deh|gerakan", kecil) and not re.search(r"jurnal|penelitian", kecil):
        gerak = [("regang", "bahu_putar", "leher")[n % 3]]
    if not gerak and re.search(r"duduk|kursi|encok", kecil) and not re.search(r"berdiri", kecil):
        gerak = ["kursi"]
    if v.get("pose") == "duduk" and kerja and not gerak:
        gerak = ["kursi"]
    if gerak:
        v.update(gerak=gerak, pose=gerak[0], latar=v.get("latar"), benda="kosong",
                 benda_2="", teman="", daftar=[], angka="")

# latar mengikuti waktu cerita, dan cangkir hanya saat memang ada minuman
pagi = any(re.search(r"\bpagi", t.lower()) for t in kalimat[:6])
for n, (teks, v) in enumerate(zip(kalimat, visual)):
    kecil = teks.lower()
    if v.get("benda") == "kopi" and not re.search(r"\b(kopi|ngopi|teh|kafein)", kecil):
        v["benda"] = "kosong"
    if pagi and v.get("latar") in ("kamar", "bintang", "kota") and not v.get("rebah") \
            and not re.search(r"\b(malam|begadang|semalam)", kecil):
        v["latar"] = ("ruang_tamu", "taman", "dapur", "sinar")[n % 4]

ilustrasi.pilih(kalimat, visual, data.get("riset"))

# adegan pembuka khusus: judul besar, ekspresi kaget, warna berbeda tiap video
if visual:
    judul = data.get("judul", "")
    visual[0].update(sampul=judul, warna_sampul=("#FF7A29", "#7B4DFF", "#E8436B", "#0FA3A3", "#2F7BF5")[sum(map(ord, judul)) % 5],
        latar="sinar", pose="bahu", rasa="kaget", rasa_="kaget", daftar=[], angka="", teman="", rebah=False, tirai=False, gerak="")
ornamen.pasang(kalimat, visual, data.get("pilar"))
ornamen.pegang(visual)

daftar = []
for n, teks in enumerate(kalimat):
    if n % 2 == 0:
        lapor("render", "studio", f"menggambar adegan {n+1}/{len(kalimat)}", int(n*90/len(kalimat)))
    v = visual[n] if n < len(visual) and isinstance(visual[n], dict) else {}
    mp3, mp4 = f"suara{n}.mp3", f"adegan{n}.mp4"
    if not pakai_puck:
        buat_suara(teks, mp3)
    durasi = lama(mp3)
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", mp3, "-c:v", "libx264",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "44100", "-shortest", mp4],
        stdin=subprocess.PIPE)
    v["_n"], v["_jml"], v["_dur"] = n, len(kalimat), durasi
    v["waktu"] = WAKTU_KATA.get(n) if pakai_puck else None
    for i in range(math.ceil(durasi*FPS)):
        p.stdin.write(gambar(i/FPS, durasi, teks, v, WARNA[n % len(WARNA)]).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg gagal")
    daftar.append(f"file '{mp4}'")
    print(f"Adegan {n+1}/{len(kalimat)} selesai")

open("daftar.txt", "w").write("\n".join(daftar))
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
    "-i", "daftar.txt", "-c", "copy", "video_v2.mp4"], check=True)
# musik latar lembut + bunyi "pop" tiap ganti adegan (dibuat sendiri, bebas hak cipta)
import wave, array, random
LAJU = 44100
mulai, total = [], 0.0
for n in range(len(kalimat)):
    mulai.append(total)
    total += lama(f"adegan{n}.mp4")
trek = [0.0] * int(total*LAJU)

def nada(awal, frek, panjang, keras, redam):
    i0 = int(awal*LAJU)
    for i in range(min(int(panjang*LAJU), len(trek)-i0)):
        t = i/LAJU
        trek[i0+i] += keras*math.sin(2*math.pi*frek*t)*math.exp(-redam*t)*min(1, t*200)

MUSIK = {   # akor, jeda nada (detik), peredaman, pakai ketukan
    "ceria":    ([(262, 330, 392), (349, 440, 523), (392, 494, 587), (262, 330, 392)], 0.28, 8, True),
    "semangat": ([(220, 262, 330), (175, 220, 262), (262, 330, 392), (196, 247, 294)], 0.24, 9, True),
    "tenang":   ([(262, 330, 392), (220, 262, 330), (175, 220, 262), (196, 247, 294)], 0.55, 3, False),
    "serius":   ([(220, 262, 330), (175, 220, 262), (147, 175, 220), (165, 208, 247)], 0.45, 4, False),
}
tema = data.get("musik")
if tema not in MUSIK:     # naskah lama: tebak dari judul
    j_ = (data.get("judul", "")+" "+" ".join(kalimat)).lower()
    tema = next((m for m, ks in (("serius", ("bahaya", "penyakit", "cemas")), ("semangat", ("olahraga", "tugas", "produktif", "target")),
                ("tenang", ("tidur", "stres", "tenang"))) if any(k in j_ for k in ks)), "ceria")
print("Musik:", tema)
akor, jeda, redam, ketuk = MUSIK[tema]
for k in range(int(total/jeda)+1):
    a_ = akor[(k//8) % 4]
    nada(k*jeda, a_[(0, 1, 2, 1)[k % 4]], jeda*2, 0.045, redam)
    if k % 8 == 0:                    # bass
        nada(k*jeda, a_[0]/2, jeda*7, 0.07, 1.2)
    if ketuk and k % 2 == 0:
        nada(k*jeda, 70 if k % 4 == 0 else 180, 0.12, 0.09, 35)
for t0 in mulai:
    nada(t0, 660, 0.12, 0.18, 30)
    i0, halus = int(max(0, t0-0.15)*LAJU), 0.0     # whoosh
    for i in range(min(int(0.3*LAJU), len(trek)-i0)):
        halus += (random.uniform(-1, 1)-halus)*(0.03+0.25*i/(0.3*LAJU))
        trek[i0+i] += halus*0.35*math.sin(math.pi*i/(0.3*LAJU))
for t0, v in zip(mulai, visual):
    if v.get("angka"):               # ting
        nada(t0+0.05, 1319, 0.5, 0.16, 8)
        nada(t0+0.12, 1760, 0.5, 0.12, 8)
    if v.get("rasa") == "kaget":     # drum
        nada(t0+0.05, 85, 0.45, 0.45, 9)
with wave.open("musik.wav", "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(LAJU)
    w.writeframes(array.array("h", [int(max(-1, min(1, x))*32767) for x in trek]).tobytes())
os.replace("video_v2.mp4", "tanpa_musik.mp4")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", "tanpa_musik.mp4", "-i", "musik.wav",
    "-filter_complex", "[0:a][1:a]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]",
    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-ar", "44100", "video_v2.mp4"], check=True)
print("Selesai: video_v2.mp4")

# judul, deskripsi, dan hashtag tampil di halaman run GitHub
yt = data.get("youtube") or {}
if yt and os.environ.get("GITHUB_STEP_SUMMARY"):
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
        f.write(f"## {yt.get('judul', '')}\n\n{yt.get('deskripsi', '')}\n\n{' '.join(yt.get('hashtag', []))}\n")

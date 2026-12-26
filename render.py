# Agent Editor Video: naskah.md -> video_short.mp4 (9:16)
import subprocess, sys, re, json, math, os
from PIL import Image, ImageDraw, ImageFont
from matplotlib import font_manager

W, H, FPS = 720, 1280, 24
SUARA = "id-ID-ArdiNeural"   # suara wanita: id-ID-GadisNeural
FONT = font_manager.findfont("DejaVu Sans:bold")
WARNA = ["#F4901E", "#2D3A5F", "#6A3FB5", "#178F7A", "#C2456B", "#2474B5"]

import glob
pilih = os.environ.get("FILE_NASKAH") or sorted(glob.glob("antrian/*.json"))[-1]
data = json.load(open(pilih, encoding="utf-8"))
kalimat, visual = data["kalimat"], data["visual"]
print("Render:", pilih, data["judul"])

def buat_suara(teks, file):
    subprocess.run(["edge-tts", "--voice", SUARA, "--rate=+8%",
                    "--text", teks, "--write-media", file], check=True)

def lama(file):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
        "format=duration", "-of", "csv=p=0", file]))

def font(n):
    return ImageFont.truetype(FONT, n)

G = "#1B1B2A"

def latar(d, nama, t, warna):
    if nama == "gym":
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

def karakter(d, t, pose, buka):
    x, y = W//2, 610 + int(math.sin(t*4)*8)
    if pose == "senang":
        y -= int(abs(math.sin(t*6))*60)
    if pose == "lemas":
        y += 45
    for k in (-1, 1):
        anggota(d, [(x+k*45, y+230), (x+k*60, y+300), (x+k*65, y+370)], "#38446B", 28)
    d.rounded_rectangle([x-90, y+50, x+90, y+255], 45, "#FF6B4A", G, 7)
    naik = int((math.sin(t*5)+1)*55)
    for k in (-1, 1):
        bahu = (x+k*75, y+90)
        siku, tangan = (x+k*140, y+150), (x+k*155, y+225)
        if pose == "angkat":
            siku, tangan = (x+k*175, y+110-naik//2), (x+k*165, y+40-naik*2)
        elif pose == "lemas":
            siku, tangan = (x+k*105, y+185), (x+k*100, y+285)
        elif pose == "senang":
            siku, tangan = (x+k*160, y+40), (x+k*190, y-60)
        elif pose == "tunjuk" and k == 1:
            siku, tangan = (x+165, y+90), (x+225, y+10+naik//4)
        elif pose == "minum" and k == 1:
            siku, tangan = (x+160, y+120), (x+95, y+20)
        anggota(d, [bahu, siku, tangan], "#FFD9B3", 24)
    if pose == "angkat":
        by = y+40-naik*2
        d.line([(x-245, by), (x+245, by)], fill=G, width=18)
        for k in (-1, 1):
            d.rounded_rectangle([x+k*245-28, by-75, x+k*245+28, by+75], 16, "#555A7A", G, 7)
    d.ellipse([x-120, y-180, x+120, y+60], "#FFD9B3", G, 7)
    d.chord([x-122, y-188, x+122, y+20], 190, 350, G)
    for k in (-1, 1):
        ex, ey = x+k*45, y-65
        if pose == "senang":
            d.arc([ex-20, ey-10, ex+20, ey+25], 200, 340, G, 8)
        elif pose == "lemas" or int(t*10) % 27 == 0:
            d.line([(ex-18, ey), (ex+18, ey)], fill=G, width=8)
        else:
            d.ellipse([ex-15, ey-15, ex+15, ey+15], G)
    if buka:
        d.ellipse([x-25, y-18, x+25, y+22], "#7A2030", G, 5)
    elif pose == "lemas":
        d.arc([x-40, y-5, x+40, y+55], 200, 340, G, 8)
    else:
        d.arc([x-40, y-45, x+40, y+20], 20, 160, G, 8)
    if pose == "lemas":
        for k in (-1, 1):
            jy = y-90 + (t*120 + 60*k) % 130
            d.ellipse([x+k*140-13, jy, x+k*140+13, jy+34], "#4FC3F7", G, 4)
    if pose == "minum":
        d.rounded_rectangle([x+45, y-30, x+105, y+80], 18, "white", G, 7)
        d.rectangle([x+55, y-55, x+95, y-30], G)

def benda(d, nama, t):
    x, y = 590, 360 + int(math.sin(t*3)*14)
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
    elif nama == "hati":
        d.ellipse([x-70*r, y-60*r, x+5*r, y+15*r], "#FF4F6D")
        d.ellipse([x-5*r, y-60*r, x+70*r, y+15*r], "#FF4F6D")
        d.polygon([(x-66*r, y-5*r), (x+66*r, y-5*r), (x, y+75*r)], "#FF4F6D")
    elif nama == "tanya":
        d.text((x, y), "?", font=font(int(190*r)), fill="#FFE14D", anchor="mm",
               stroke_width=8, stroke_fill=G)

def gambar(t, durasi, teks, v, warna):
    im = Image.new("RGB", (W, H), warna)
    d = ImageDraw.Draw(im, "RGBA")
    latar(d, v.get("latar"), t, warna)
    karakter(d, t, v.get("pose"), int(t*8) % 2)
    benda(d, v.get("benda"), t)
    z = {"masuk": 1+0.10*t/durasi, "keluar": 1.10-0.10*t/durasi}.get(v.get("kamera"), 1)
    if t < 0.2:
        z += (0.2-t)*0.8   # hentakan awal adegan
    if z > 1.001:
        cw, ch = W/z, H/z
        im = im.crop((int((W-cw)/2), int((H-ch)*0.45), int((W+cw)/2), int((H-ch)*0.45+ch))).resize((W, H))
    d = ImageDraw.Draw(im)
    label = str(v.get("label", "")).upper()
    if label:
        f = font(46)
        while d.textlength(label, font=f) > W-100:
            f = font(f.size-2)
        l = d.textlength(label, font=f)/2 + 28
        turun = max(0, 1-t*5)*60
        d.rounded_rectangle([W/2-l, 110-turun, W/2+l, 210-turun], 30, "#FFE14D", G, 6)
        d.text((W/2, 160-turun), label, font=f, fill=G, anchor="mm")
    # subtitle: ukuran tetap, maksimal 2 baris
    kata, f = teks.split(), font(48)
    hal, baris, isi = [], [], []
    for i, k in enumerate(kata):
        if isi and d.textlength(" ".join(kata[j] for j in isi+[i]), font=f) > W-100:
            baris.append(isi)
            isi = []
            if len(baris) == 2:
                hal.append(baris)
                baris = []
        isi.append(i)
    hal.append(baris+[isi])
    bobot = [len(k)+2 for k in kata]
    posisi, jumlah, aktif = t/durasi*sum(bobot), 0, len(kata)-1
    for i, b in enumerate(bobot):
        jumlah += b
        if posisi < jumlah:
            aktif = i
            break
    tampil = next(h for h in hal if aktif <= h[-1][-1])
    for n, br in enumerate(tampil):
        x = (W - d.textlength(" ".join(kata[i] for i in br), font=f))/2
        for i in br:
            d.text((x, 1060+n*70), kata[i], font=f, fill="#FFE14D" if i == aktif else "white",
                   anchor="lm", stroke_width=7, stroke_fill=G)
            x += d.textlength(kata[i]+" ", font=f)
    return im

daftar = []
for n, teks in enumerate(kalimat):
    v = visual[n] if n < len(visual) and isinstance(visual[n], dict) else {}
    mp3, mp4 = f"suara{n}.mp3", f"adegan{n}.mp4"
    buat_suara(teks, mp3)
    durasi = lama(mp3)
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", mp3, "-c:v", "libx264",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "44100", "-shortest", mp4],
        stdin=subprocess.PIPE)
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
print("Selesai: video_v2.mp4")

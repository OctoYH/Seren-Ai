# Adegan ilustrasi ala foto rontgen (digambar dengan kode, bukan citra medis asli)
import math, re
from PIL import Image, ImageDraw, ImageFilter

G = "#1B1B2A"
NAMA = {"hormon": "Hormon stres", "otak": "Otak", "jantung": "Jantung", "paru": "Paru-paru", "perut": "Lambung",
        "mata": "Mata", "tidur": "Otak saat tidur", "otot": "Otot dan sendi", "tubuh": "Tubuh", "adenosin": "Adenosin dan kafein"}
KATA = (("adenosin", r"adenosin|kafein"), ("hormon", r"kortisol|hormon|dopamin|melatonin|adrenalin"), ("jantung", r"jantung|pembuluh darah"),
        ("paru", r"paru-paru|\bparu\b|bernapas|\bnapas"), ("perut", r"\b(perut|lambung|pencernaan)"),
        ("otot", r"\botot|sendi|punggung|leher|peregangan"), ("otak", r"\botak|saraf"))

BAGIAN = ("punggung", "leher", "bahu", "lengan", "kaki")

def pilih(kalimat, visual, riset):
    utama = (riset or {}).get("bagian") if (riset or {}).get("bagian") in BAGIAN else next(
        (b for t in kalimat for b in BAGIAN if b in t.lower()), "")
    jurnal = str((riset or {}).get("jurnal") or "").strip().lower()
    for v in visual:
        v.pop("ilustrasi", None)
    akhir = len(kalimat)-2      # hook dan ajakan penutup tetap Anggik
    kartu = None
    if riset:
        kartu = next((n for n, t in enumerate(kalimat) if 0 < n < akhir and
                      ((jurnal and jurnal in t.lower()) or re.search(r"jurnal|penelitian|studi\b", t.lower()))), None)
        if kartu is None and akhir > 1:
            kartu = max(1, len(kalimat)//2)
    sebelum, jumlah = False, 0      # rontgen paling banyak 4, hanya saat organnya disebut
    kopi = any(re.search(r"adenosin|kafein", t.lower()) for t in kalimat)
    for n, (teks, v) in enumerate(zip(kalimat, visual)):
        if v.get("rebah"):
            v.update(rasa_="ngantuk", rasa="ngantuk")
        jenis = ""
        if n == kartu:
            jenis = "jurnal"
        elif 0 < n < akhir and not sebelum and n+1 != kartu and not v.get("rebah") and not v.get("tirai") and not v.get("gerak"):
            jenis = next((j for j, k in KATA if jumlah < 4 and re.search(k, teks.lower())), "")
        if kopi and 0 < n < akhir and n != kartu and not v.get("rebah") and not v.get("gerak"):
            kecil = teks.lower()
            fase = ("banjir" if re.search(r"efek\w* (kafein )?(habis|hilang|pudar|memudar|luntur)|menumpuk|numpuk|nyerang|menyerang", kecil)
                    else "tahan" if re.search(r"menghambat|menahan|menutup|memblok|menempati|kafein", kecil)
                    else "tumpuk" if "adenosin" in kecil else "")
            if fase:
                jenis = "adenosin"
                v["fase"] = fase
        if jenis:
            v.update(ilustrasi=jenis, daftar=[], angka="", teman="", benda="kosong", benda_2="", tirai=False, rasa="", rasa_="", pose="diam")
            if jenis == "jurnal":
                v.update(riset=riset, label="SUMBER RISET")
            if jenis == "otot":
                v["bagian"] = next((b for b in BAGIAN if b in teks.lower()), utama)
        sebelum, jumlah = bool(jenis), jumlah + bool(jenis and jenis != "jurnal")

def bungkus(d, teks, f, lebar):
    baris = [""]
    for k in str(teks).split():
        calon = (baris[-1]+" "+k).strip()
        if baris[-1] and d.textlength(calon, font=f) > lebar:
            baris.append(k)
        else:
            baris[-1] = calon
    return baris

def kartu_jurnal(d, t, r, font):
    naik = int(max(0, 1-t*2.5)*300)
    d.rounded_rectangle([60, 250+naik, 660, 990+naik], 24, "#FBF8F0", G, 8)
    d.rectangle([68, 278+naik, 652, 288+naik], "#0B6E69")
    for skala in (1.0, 0.9, 0.8, 0.7, 0.6):    # kecilkan huruf sampai semua teks muat
        susun, y = [], 310
        for isi, uk, warna in ((r.get("jurnal", ""), 36, "#0B6E69"), (r.get("tahun", ""), 28, "#777777"),
                               (r.get("judul", ""), 32, G), ("Temuan: " + str(r.get("temuan", "")), 30, "#333333")):
            f = font(int(uk*skala))
            for b in bungkus(d, isi, f, 520):
                susun.append((y, b, f, warna))
                y += f.size+10
            y += int(24*skala)
        if y < 890:
            break
    sorot = [i for i, x in enumerate(susun) if x[3] == "#333333"]
    for i, (y, b, f, warna) in enumerate(susun):
        if y < 890:
            if i in sorot:          # stabilo menyapu baris temuan satu per satu
                isi_ = min(1.0, max(0.0, (t-0.6)*2.2-sorot.index(i)))
                if isi_ > 0:
                    d.rectangle([94, y+naik-2, 94+(d.textlength(b, font=f)+12)*isi_, y+naik+f.size+6], "#FFE98A")
            d.text((100, y+naik), b, font=f, fill=warna)
    d.text((100, 930+naik), "Link sumber ada di deskripsi", font=font(28), fill="#C0392B")

_rangka = {}
def rangka(ukuran):
    """Latar film rontgen berisi rangka, dibuat sekali lalu dipakai ulang."""
    if ukuran in _rangka:
        return _rangka[ukuran]
    L = Image.new("L", ukuran, 0)
    d = ImageDraw.Draw(L)
    # siluet jaringan lunak
    for kotak, r in (([268, 225, 452, 440], 90), ([322, 400, 398, 480], 20), ([205, 450, 515, 860], 100),
                     ([140, 470, 215, 820], 36), ([505, 470, 580, 820], 36), ([225, 820, 350, 1040], 50), ([370, 820, 495, 1040], 50)):
        d.rounded_rectangle(kotak, r, 34)
    def tulang(titik, tebal, terang=150):
        d.line(titik, fill=terang, width=tebal, joint="curve")
        for x, y in (titik[0], titik[-1]):
            d.ellipse([x-tebal*0.8, y-tebal*0.8, x+tebal*0.8, y+tebal*0.8], fill=terang+30)
    # tengkorak
    d.ellipse([292, 240, 428, 385], outline=200, width=9, fill=70)
    d.rounded_rectangle([322, 355, 398, 420], 22, fill=95, outline=180, width=5)
    for x in (335, 385):
        d.ellipse([x-18, 328, x+18, 360], fill=20, outline=170, width=4)
    d.polygon([(360, 360), (350, 384), (370, 384)], fill=25)
    for x in range(334, 390, 9):
        d.line([(x, 396), (x, 408)], fill=225, width=5)
    for i in range(18):     # tulang belakang
        y = 425+i*20
        d.rounded_rectangle([346, y, 374, y+15], 5, fill=165)
        d.line([(332, y+8), (388, y+8)], fill=110, width=4)
    for i in range(7):      # rusuk
        y, lebar = 488+i*31, 100+min(i, 3)*11-max(0, i-4)*12
        for k in (-1, 1):
            titik = [(360+k*(14+lebar*math.sin(a*math.pi/20)), y+a*a*0.17-math.sin(a*math.pi/10)*14) for a in range(0, 17)]
            d.line(titik, fill=140, width=9, joint="curve")
    d.rounded_rectangle([352, 490, 368, 660], 7, fill=175)
    for k in (-1, 1):
        tulang([(360+k*12, 478), (360+k*75, 462), (360+k*135, 482)], 13)      # selangka
        tulang([(360+k*142, 500), (360+k*172, 640)], 20)                       # lengan atas
        tulang([(360+k*172, 660), (360+k*180, 780)], 9)
        tulang([(360+k*188, 660), (360+k*198, 780)], 8)
        for j in range(4):
            tulang([(360+k*(174+j*9), 795), (360+k*(170+j*14), 835)], 4)
        d.ellipse([360+k*55-52, 770, 360+k*55+52, 860], outline=165, width=17)  # panggul
        tulang([(360+k*66, 850), (360+k*72, 940), (360+k*74, 1060)], 24)
    d.polygon([(338, 790), (382, 790), (360, 850)], fill=150)
    pendar = L.filter(ImageFilter.GaussianBlur(11))
    L = Image.blend(L.filter(ImageFilter.GaussianBlur(1)), pendar, 0.3)
    L = Image.eval(L, lambda p: min(255, int(p*1.25)))
    film = Image.new("RGB", ukuran, (5, 12, 24))
    film.paste((200, 236, 255), (0, 0), L)
    _rangka[ukuran] = film
    return film

def organ(im, jenis, t, bagian=""):
    denyut = 1+0.08*math.sin(t*7)
    cahaya = Image.new("RGBA", im.size)
    d = ImageDraw.Draw(cahaya)
    def bulat(x, y, rx, ry, warna, a=235):
        d.ellipse([x-rx, y-ry, x+rx, y+ry], warna+(a,))
    if jenis in ("otak", "hormon", "tidur"):
        for dx, dy in ((-28, 0), (0, -16), (28, 0), (-16, 16), (16, 16)):
            bulat(360+dx, 296+dy, 28*denyut, 25*denyut, (255, 110, 165))
        if jenis == "hormon":                    # kelenjar di atas ginjal
            for k in (-1, 1):
                bulat(360+k*52, 690, 32, 46, (190, 90, 80), 200)
                d.polygon([(360+k*52-28, 650), (360+k*52+28, 650), (360+k*52, 612)], (255, 190, 60, 255))
    elif jenis == "jantung":
        x, y, s = 385, 570, 48*denyut
        d.polygon([(x, y+s), (x-s, y-s*0.2), (x+s, y-s*0.2)], (255, 79, 94, 240))
        for k in (-1, 1):
            bulat(x+k*s/2, y-s*0.25, s/2, s/2, (255, 79, 94), 240)
    elif jenis == "paru":
        for k in (-1, 1):
            bulat(360+k*60, 580, 44*denyut, 96*denyut, (90, 200, 255), 200)
        d.line([(360, 430), (360, 535)], fill=(210, 240, 255, 255), width=12)
    elif jenis == "perut":
        d.chord([310, 640, 440, 760+12*math.sin(t*5)], 300, 190, (255, 170, 80, 240))
        d.line([(360, 425), (355, 660)], fill=(255, 170, 80, 220), width=14)
    elif jenis == "mata":
        for x in (335, 385):
            bulat(x, 344, 15*denyut, 12*denyut, (255, 235, 90))
    elif jenis == "otot" and bagian:      # nyala hanya di bagian yang dibahas
        daerah = {"punggung": [(360+k*34, 600, 24, 150) for k in (-1, 1)], "leher": [(360, 430, 34, 46)],
                  "bahu": [(360+k*120, 490, 46, 34) for k in (-1, 1)], "lengan": [(360+k*160, 610, 26, 130) for k in (-1, 1)],
                  "kaki": [(360+k*69, 935, 30, 100) for k in (-1, 1)]}[bagian]
        for x, y, rx, ry in daerah:
            bulat(x, y, rx*denyut, ry, (255, 95, 75), 215)
    elif jenis == "otot":
        for k in (-1, 1):
            bulat(360+k*157, 570, 26*denyut, 74, (255, 95, 75), 190)
            bulat(360+k*69, 935, 30*denyut, 88, (255, 95, 75), 190)
    else:
        bulat(360, 640, 110*denyut, 180*denyut, (120, 220, 255), 90)
    im.paste(cahaya.filter(ImageFilter.GaussianBlur(20)), (0, 0), cahaya.filter(ImageFilter.GaussianBlur(20)))
    halus = cahaya.filter(ImageFilter.GaussianBlur(2))
    im.paste(halus, (0, 0), halus.split()[3].point(lambda a: int(a*0.85)))

def kartu_kecil(im, t, v, font):
    penuh = Image.new("RGB", im.size, "#0E1A33")
    kartu_jurnal(ImageDraw.Draw(penuh, "RGBA"), 9, v["riset"], font)
    p = min(1.0, t/0.35)
    d = ImageDraw.Draw(im, "RGBA")
    d.rectangle([0, 0, im.width, im.height], "#0E1A33")
    potong = penuh.crop((56, 246, 664, 994))
    s = 1-0.54*p
    potong = potong.resize((int(608*s), int(748*s)), Image.BICUBIC)
    im.paste(potong, (int(56+(14-56)*p), int(246+(330-246)*p+math.sin(t*2)*6)))

def adenosin(im, t, fase, font):
    """Otak, reseptor, bulatan adenosin (A) dan kafein (K). Skema sederhana, bukan skala asli."""
    d = ImageDraw.Draw(im, "RGBA")
    d.rectangle([0, 0, im.width, im.height], "#14163A")
    for dx, dy in ((-105, 0), (0, -55), (105, 0), (-60, 60), (60, 60), (0, 10)):
        d.ellipse([360+dx-90, 360+dy-75, 360+dx+90, 360+dy+75], "#E8779B", G, 6)
    d.ellipse([200, 290, 520, 470], "#E8779B")          # badan otak menyatu
    for x, y, r, a0, a1 in ((275, 340, 45, 180, 20), (360, 315, 40, 20, 200), (445, 345, 45, 160, 0),
                            (255, 405, 38, 0, 190), (330, 390, 42, 190, 10), (420, 420, 45, 180, 340), (470, 390, 32, 20, 220)):
        d.arc([x-r, y-r*0.7, x+r, y+r*0.7], a0, a1, "#A83E66", 9)
    d.line([(360, 288), (348, 345), (372, 405), (355, 465)], fill="#A83E66", width=9, joint="curve")
    def butir(x, y, huruf, warna):
        d.ellipse([x-34, y-34, x+34, y+34], warna, G, 5)
        d.text((x, y), huruf, font=font(34), fill="white", anchor="mm")
    d.rounded_rectangle([40, 790, 680, 880], 26, "#3E5C9A", G, 7)
    for i in range(4):
        x = 135+i*150
        d.chord([x-44, 750, x+44, 838], 0, 180, "#14163A", "#9FE8FF", 6)       # reseptor
        turun = min(1.0, max(0.0, t*1.6-i*0.25))
        if fase == "tahan":
            butir(x, 540+245*turun, "K", "#9B5B32")
            lompat = abs(math.sin(t*3+i))*55
            butir(x+58, 640-lompat, "A", "#7B61D9")
        elif fase == "banjir":
            butir(x, 785-200*min(1.0, t*1.2), "K", "#9B5B32") if t < 0.9 else None
            datang = min(1.0, max(0.0, t*1.5-0.5-i*0.15))
            butir(x, 520+265*datang, "A", "#7B61D9")
            butir(x+60, 590+math.sin(t*4+i)*14, "A", "#7B61D9")
        else:
            butir(x, 520+265*turun, "A", "#7B61D9")
    ket = {"tumpuk": "Adenosin bikin ngantuk", "tahan": "Kafein menempati tempatnya",
           "banjir": "Kafein pergi, adenosin masuk"}[fase]
    d.rounded_rectangle([70, 910, 650, 975], 18, "#FFE14D", G, 5)
    d.text((360, 942), ket, font=font(32), fill=G, anchor="mm")
    d.text((660, 1010), "gambar ilustrasi", font=font(22), fill=(255, 255, 255, 170), anchor="rm")

def gambar(im, t, v, font):
    jenis = v["ilustrasi"]
    if jenis == "adenosin":
        adenosin(im, t, v.get("fase", "tumpuk"), font)
        return
    if jenis == "jurnal":
        d = ImageDraw.Draw(im, "RGBA")
        d.rectangle([0, 0, im.width, im.height], "#0E1A33")
        kartu_jurnal(d, t, v["riset"], font)
        return
    im.paste(rangka(im.size), (0, 0))
    organ(im, jenis, t, v.get("bagian", ""))
    d = ImageDraw.Draw(im, "RGBA")
    y = 250+(t*230) % 790                       # garis pemindai
    d.line([(60, y), (660, y)], fill=(127, 233, 255, 120), width=4)
    f = font(30)
    nama = "Otot " + v["bagian"] if v.get("bagian") else NAMA[jenis]
    lebar = d.textlength(nama, font=f)/2+26
    d.rounded_rectangle([200-lebar, 915, 200+lebar, 970], 16, "#FFE14D", G, 5)
    d.text((200, 942), nama, font=f, fill=G, anchor="mm")
    d.text((660, 955), "gambar ilustrasi", font=font(22), fill=(255, 255, 255, 170), anchor="rm")
    if jenis == "hormon":                       # kurva ilustratif, tanpa angka
        d.rounded_rectangle([500, 250, 690, 400], 18, "#FBF8F0", G, 6)
        titik = [(518+i*7.6, 300+min(70, i*4)+math.sin(i*0.9+t*6)*6) for i in range(int(min(1, t/1.6)*20)+2)]
        d.line(titik, fill="#E5533D", width=7, joint="curve")
    if jenis == "tidur":                        # gelombang otak lambat
        d.line([(450+i*8, 300+math.sin(i*0.55-t*4)*28) for i in range(30)], fill=(160, 140, 255, 255), width=7, joint="curve")
        for i in range(3):
            d.text((185+i*30, 330-i*42-math.sin(t*2+i)*8), "Z", font=font(30+i*10), fill="#FFFFFF")

def tidur(im, lapis, t):
    """Anggik di kasur: kepala di bantal, badan tertutup selimut."""
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([40, 720, 80, 1030], 14, "#7A5236", G, 6)
    d.rounded_rectangle([640, 830, 680, 1030], 14, "#7A5236", G, 6)
    d.rounded_rectangle([70, 870, 650, 990], 30, "#F4F1EA", G, 7)
    d.rounded_rectangle([90, 790, 300, 900], 50, "white", G, 7)
    b = lapis.getbbox()
    kepala = lapis.crop((b[0], b[1], b[2], b[1]+int((b[3]-b[1])*0.47)))
    s = 270/kepala.width
    kepala = kepala.resize((270, int(kepala.height*s)), Image.BICUBIC).rotate(72, resample=Image.BICUBIC, expand=True)
    im.paste(kepala, (95, 880-kepala.height+45), kepala)
    d = ImageDraw.Draw(im, "RGBA")
    nafas = math.sin(t*2.2)*8
    d.rounded_rectangle([285, 815-nafas, 655, 985], 70, "#6C8CD5", G, 7)
    d.rounded_rectangle([285, 815-nafas, 350, 985], 30, "#A9BEEB", G, 6)

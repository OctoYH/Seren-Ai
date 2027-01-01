# Adegan ilustrasi (digambar dengan kode, bergaya kartun, bukan citra medis asli)
import math, textwrap
from PIL import Image, ImageDraw

G = "#1B1B2A"
NEON = "#7FE9FF"

def pilih(kalimat, visual, riset):
    kata = (("hormon", r"\b(kortisol|hormon|stres|dopamin|melatonin)"), ("jantung", r"\b(jantung|darah)\b"),
            ("paru", r"\b(napas|bernapas|paru|oksigen)"), ("perut", r"\b(makan|minum|perut|lambung|pencernaan)\b"),
            ("otak", r"\b(otak|pikiran|fokus|ingatan|saraf)"))
    import re
    sebelum, jumlah, ada_jurnal = False, 0, False
    for n, (teks, v) in enumerate(zip(kalimat, visual)):
        if v.get("rebah"):
            v.update(rasa_="ngantuk", rasa="ngantuk")
        kecil, jenis = teks.lower(), ""
        if riset and not ada_jurnal and (riset["jurnal"].lower() in kecil or re.search(r"jurnal|penelitian|studi", kecil)):
            jenis, ada_jurnal = "jurnal", True
        elif 0 < n < len(kalimat)-2 and not sebelum and not v.get("rebah"):
            jenis = next((j for j, k in kata if jumlah < 5 and re.search(k, kecil)), "")
        if jenis:
            v.update(ilustrasi=jenis, daftar=[], angka="", teman="", benda="kosong", benda_2="", tirai=False, rasa="", pose="diam")
            if jenis == "jurnal":
                v["riset"] = riset
        sebelum, jumlah = bool(jenis), jumlah+bool(jenis)

def gambar(im, t, v, font):
    d = ImageDraw.Draw(im, "RGBA")
    jenis, W = v["ilustrasi"], im.width
    d.rectangle([0, 0, W, im.height], "#0E1A33")
    for x in range(0, W, 60):
        d.line([(x, 0), (x, im.height)], fill=(127, 233, 255, 22), width=2)
    for y in range(0, im.height, 60):
        d.line([(0, y), (W, y)], fill=(127, 233, 255, 22), width=2)
    if jenis == "jurnal":
        r, naik = v["riset"], int(max(0, 1-t*2.5)*300)
        d.rounded_rectangle([60, 260+naik, 660, 940+naik], 24, "#FBF8F0", G, 8)
        y = 300+naik
        for isi, uk, warna, lebar in ((r["jurnal"], 38, "#0B6E69", 23), (str(r["tahun"]), 30, "#777", 30),
                                      (r["judul"], 34, G, 27), ("Temuan: " + r["temuan"], 30, "#333", 30)):
            for baris in textwrap.wrap(isi, lebar)[:5]:
                d.text((100, y), baris, font=font(uk), fill=warna)
                y += uk+10
            y += 22
        d.text((100, 890+naik), "Link sumber ada di deskripsi", font=font(28), fill="#C0392B")
        return
    # siluet tembus pandang
    for kotak, r in (([285, 250, 435, 420], 75), ([220, 440, 500, 850], 90), ([150, 460, 215, 790], 30), ([505, 460, 570, 790], 30),
                     ([245, 830, 340, 1010], 40), ([380, 830, 475, 1010], 40)):
        d.rounded_rectangle(kotak, r, (127, 233, 255, 40), NEON, 5)
    for i in range(12):
        d.ellipse([350, 428+i*32, 370, 450+i*32], (220, 250, 255, 150))
        if i < 6:
            for k in (-1, 1):
                d.arc([360+k*60-70, 480+i*34, 360+k*60+70, 540+i*34], 180, 360, (220, 250, 255, 110), 5)
    denyut = 1+0.09*math.sin(t*7)
    def cahaya(x, y, r, warna):
        for i in range(4, 0, -1):
            rr = r*denyut*(1+i*0.25)
            d.ellipse([x-rr, y-rr, x+rr, y+rr], warna+(28,))
    if jenis in ("otak", "hormon"):
        cahaya(360, 320, 52, (255, 120, 170))
        for dx, dy in ((-28, 0), (0, -18), (28, 0), (-14, 20), (16, 20)):
            d.ellipse([360+dx-30*denyut, 320+dy-30*denyut, 360+dx+30*denyut, 320+dy+30*denyut], "#F27BA5", G, 4)
    if jenis == "jantung":
        cahaya(385, 570, 50, (255, 80, 80))
        s = 48*denyut
        d.polygon([(385, 570+s), (385-s, 570-s*0.2), (385+s, 570-s*0.2)], "#FF4F5E")
        for k in (-1, 1):
            d.ellipse([385+k*s/2-s/2, 570-s*0.75, 385+k*s/2+s/2, 570+s*0.25], "#FF4F5E")
    if jenis == "paru":
        cahaya(360, 580, 80, (120, 220, 255))
        for k in (-1, 1):
            d.ellipse([360+k*55-42*denyut, 580-90*denyut, 360+k*55+42*denyut, 580+90*denyut], "#8FD3FF", G, 5)
        d.line([(360, 450), (360, 540)], fill="white", width=12)
    if jenis == "perut":
        cahaya(370, 700, 60, (255, 180, 80))
        d.chord([310, 640, 440, 770*denyut], 300, 190, "#FFB15C", G, 5)
        d.line([(360, 430), (355, 650)], fill="#FFB15C", width=14)
    nama = {"hormon": "Hormon stres", "otak": "Otak", "jantung": "Jantung", "paru": "Paru-paru", "perut": "Lambung"}[jenis]
    d.rounded_rectangle([110, 895, 340, 950], 16, "#FFE14D", G, 5)
    d.text((225, 922), nama, font=font(30), fill=G, anchor="mm")
    if jenis == "hormon":          # kurva ilustratif, tanpa angka
        d.rounded_rectangle([455, 700, 700, 930], 18, "#FBF8F0", G, 6)
        titik = [(475+i*10, 770+min(110, i*6)+math.sin(i*0.9+t*6)*7) for i in range(int(min(1, t/1.6)*20)+2)]
        d.line(titik, fill="#E5533D", width=8, joint="curve")
        d.text((578, 725), "ilustrasi", font=font(24), fill="#777", anchor="mm")
    for i in range(16):             # partikel mengalir
        a = t*1.6+i*0.4
        x, y = 360+math.sin(a*1.7+i)*90, 940-((t*110+i*47) % 620)
        d.ellipse([x-5, y-5, x+5, y+5], (127, 233, 255, 170))
    d.line([(60, 220+(t*260) % 780), (660, 220+(t*260) % 780)], fill=(127, 233, 255, 90), width=4)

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

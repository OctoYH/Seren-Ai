# Rapat evaluasi: keenam agent menilai konten terakhir, hasilnya dipakai konten berikutnya
import os, json, glob, time
from google import genai
from lapor import lapor, data

naskah = json.load(open(sorted(glob.glob("antrian/*.json"))[-1], encoding="utf-8"))
lama = json.load(open("catatan_rapat.json", encoding="utf-8")) if os.path.exists("catatan_rapat.json") else {"pelajaran": []}
lapor("rapat", "rapat", "rapat evaluasi")
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
tugas = ("Ini rapat evaluasi tim pembuat video pendek. Agent: perencana, penulis, editor, sutradara, animator, pemeriksa. "
    "Dari naskah dan rencana visual berikut, tiap agent menyebut SATU kekurangan nyata di bagiannya dan perbaikannya, "
    "santai, maksimal 12 kata. Jangan mengarang data penonton. Durasi video WAJIB 1 sampai 2 menit (210-260 kata): jangan pernah menyarankan memendekkan video. Lalu tulis maksimal 6 pelajaran singkat untuk konten berikutnya, "
    "gabungkan dengan pelajaran lama yang masih relevan.\n"
    'Balas JSON {"rapat":[{"siapa":"perencana","teks":"..."}],"pelajaran":["..."]}\n'
    + json.dumps({"konten": naskah, "pelajaran_lama": lama["pelajaran"]}, ensure_ascii=False))
for model in ("gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.5-flash-lite"):
    try:
        hasil = json.loads(client.models.generate_content(model=model, contents=tugas,
            config={"response_mime_type": "application/json"}).text)
        break
    except Exception as e:
        print(model, "gagal:", str(e)[:200]); time.sleep(30)
else:
    data["rusak"] = True
    raise SystemExit("Rapat gagal")
hasil["pelajaran"] = hasil.get("pelajaran", [])[:6]
json.dump(hasil, open("catatan_rapat.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
data.update(rapat=hasil.get("rapat", [])[:6], waktu_rapat=int(time.time()))
for r in data["rapat"]:
    print(r.get("siapa"), ":", r.get("teks"))

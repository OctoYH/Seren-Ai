# Cari studi nyata di Europe PMC; dipakai hanya jika kutipannya benar-benar ada di abstrak
import json, re, urllib.request, urllib.parse

def cari(agent, ide):
    k = agent('Kamu peneliti. Beri 2 sampai 4 kata kunci bahasa Inggris untuk mencari studi tentang ide ini. Balas JSON {"kata":"..."}',
              json.dumps(ide, ensure_ascii=False), True)["kata"]
    url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urllib.parse.urlencode(
        {"query": f"({k}) AND HAS_ABSTRACT:y AND HAS_DOI:y sort_cited:y", "format": "json", "resultType": "core", "pageSize": 8})
    hasil = json.load(urllib.request.urlopen(url, timeout=30))["resultList"]["result"]
    # tanpa nama jurnal tidak bisa dikutip
    hasil = [h for h in hasil if h.get("journalInfo", {}).get("journal", {}).get("title") and h.get("doi")]
    studi = [{"no": i, "judul": h.get("title", ""), "abstrak": re.sub(r"<[^>]+>", " ", h.get("abstractText", ""))[:2500]}
             for i, h in enumerate(hasil)]
    p = agent('Kamu peneliti yang ketat. Pilih SATU studi yang temuannya LANGSUNG mendukung ide. Jika tidak ada, balas {"no":-1}. '
              'Studi harus membahas bagian tubuh, kelompok orang, dan kondisi yang sama dengan ide; kalau berbeda anggap tidak ada. '
              'Balas JSON {"no":0,"kutipan":"salin persis satu kalimat hasil dari abstrak","temuan":"satu kalimat Indonesia, '
              'tidak melebihi isi kutipan, tanpa angka tambahan"}', json.dumps({"ide": ide, "studi": studi}, ensure_ascii=False), True)
    i = p.get("no", -1)
    rata = lambda x: re.sub(r"\W+", "", x).lower()
    if not (isinstance(i, int) and 0 <= i < len(hasil)) or len(rata(p.get("kutipan", ""))) < 30 \
            or rata(p["kutipan"]) not in rata(studi[i]["abstrak"]):
        return None
    h = hasil[i]
    return {"judul": h.get("title", ""), "jurnal": h.get("journalInfo", {}).get("journal", {}).get("title", ""),
            "tahun": h.get("pubYear", ""), "url": "https://doi.org/" + h["doi"], "temuan": p.get("temuan", "")}

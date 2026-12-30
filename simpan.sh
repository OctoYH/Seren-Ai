# Simpan video ke branch "siap_upload" (riwayat tidak menumpuk, hanya 12 video terakhir)
set -e
naskah=$(ls antrian/*.json | sort | tail -1)
nama=$(basename "$naskah" .json)
git config --global user.name bot
git config --global user.email bot@users.noreply.github.com
url="https://x-access-token:${GITHUB_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"
rm -rf /tmp/s && mkdir -p /tmp/s/siap_upload
if git ls-remote --exit-code "$url" siap_upload >/dev/null; then
  git clone -q --depth 1 -b siap_upload "$url" /tmp/lama
  cp /tmp/lama/siap_upload/* /tmp/s/siap_upload/
fi
cp video_v2.mp4 "/tmp/s/siap_upload/$nama.mp4"
python3 - "$naskah" "/tmp/s/siap_upload/$nama.txt" <<'PY'
import json, sys
y = json.load(open(sys.argv[1], encoding="utf-8")).get("youtube") or {}
open(sys.argv[2], "w", encoding="utf-8").write(
    f"{y.get('judul','')}\n\n{y.get('deskripsi','')}\n\n" + " ".join("#" + h.lstrip("#") for h in y.get("hashtag", [])) + "\n")
PY
cd /tmp/s
ls siap_upload/*.mp4 | sort | head -n -12 | while read f; do rm "$f" "${f%.mp4}.txt"; done
git init -q -b siap_upload && git add . && git commit -qm "video siap upload"
git push -qf "$url" siap_upload

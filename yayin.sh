#!/usr/bin/env bash
# veri dalına güvenli yayın: dalın SON halini alır, üstüne yalnızca bu işin dosyalarını koyar ve dal bu arada
# başka bir iş tarafından değiştirildiyse göndermez (--force-with-lease), baştan dener. Böylece saatlik bot, geri test ve
# strateji testi aynı anda yayın yapsa da biri ötekinin yeni verisini ezmez.
# Kullanım (proje kökünden): bash yayin.sh canli|geritest|strateji|n2
set -euo pipefail
case "${1:-}" in canli|geritest|strateji|n2) ;; *) echo "kullanım: yayin.sh canli|geritest|strateji|n2" >&2; exit 2;; esac
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
for i in 1 2 3 4 5 6; do
  git fetch -q --depth=1 origin refs/heads/veri
  once=$(git rev-parse FETCH_HEAD)
  d="$tmp/$i"; mkdir "$d"
  git archive "$once" | tar -x -C "$d"
  if [[ $1 == canli ]]; then
    rm -rf "$d/coin"
    cp -R veri/coin veri/hafiza.json veri/ozet.json veri/surum.json "$d/"
    if [[ -f veri/grafik.json ]]; then cp veri/grafik.json "$d/"; fi
  elif [[ $1 == n2 ]]; then
    cp veri/n2_model.json veri/n2_egitim.json "$d/"
  else
    cp "veri/$1.json" "$d/"
  fi
  git -C "$d" init -q -b veri
  git -C "$d" add -A
  git -C "$d" -c user.name='github-actions[bot]' -c user.email='41898282+github-actions[bot]@users.noreply.github.com' \
    commit -qm "$1 $(date -u +%Y-%m-%dT%H:%MZ)"
  git fetch -q "$d" refs/heads/veri
  yeni=$(git rev-parse FETCH_HEAD)
  # dal yalnızca son veriyi tutar (geçmişsiz); ama ancak beklediğimiz haldeyse üzerine yazılır
  if git push -q --force-with-lease="refs/heads/veri:$once" origin "$yeni:refs/heads/veri"; then
    echo "yayınlandı ($1, deneme $i)"
    exit 0
  fi
  echo "veri dalı bu arada değişti, yeniden deneniyor ($i)" >&2
  sleep $((i * 3))
done
exit 1

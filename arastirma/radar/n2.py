"""N2 gölge modeli: N1 ile AYNI girdiler, hedefler, ağaç ayarları ve eşikler; tek fark her ay o güne kadarki
olgun veriyle yeniden eğitilmesi. Ön kayıt: N2_ONKAYIT.md. Canlı karar, bildirim ve emir üretmez.

Kullanım (arastirma/radar içinden): python n2.py <noktalar.json.xz> <cikti_klasoru>
Çıktı: n2_model.json (canlı gölge defteri okur) ve n2_egitim.json (eğitim özeti)."""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path

import numpy as np

import net1
import secim

SURUM = "N2"
GETIRI_ESIK, ORTAK_ESIK = .30, .52  # N1 ile aynı, değiştirilmez (N2_ONKAYIT.md)


def egit(arsiv, cikti):
    veri = Path(arsiv).read_bytes()
    sha = hashlib.sha256(veri).hexdigest()
    d, _, _ = secim.oku(arsiv, sha)
    t = d["T"]
    uygun, x, sonra = net1.girdiler(d)
    r, y = net1.hedef(d, sonra)
    # N1'in nihai modeliyle aynı seçim: uygun, her 6. UTC saati, sonucu olgunlaşmış (en az 74 saat önce)
    i = np.flatnonzero(uygun & (t % 6 == 0) & (t < t.max() - 74))
    reg, clf = net1.egit(x, r, y, i)
    model = dict(surum=SURUM, canli=False, golge=True, veri_sha256=sha, girdi=net1.ISIM, n=len(i),
                 son_saat=int(t[i].max()), egitim_utc=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                 parametre=net1.PARAM, esik=dict(getiri=GETIRI_ESIK, ortak=ORTAK_ESIK),
                 getiri=net1.ihrac(reg), ortak_logit=net1.ihrac(clf))
    dene = x[i[::max(1, len(i) // 500)]]
    np.testing.assert_allclose([net1.oku_model(model["getiri"], z) for z in dene], reg.predict(dene), atol=1e-10)
    np.testing.assert_allclose([net1.oku_model(model["ortak_logit"], z) for z in dene], clf.decision_function(dene),
                               atol=1e-10)
    cikti = Path(cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    metin = json.dumps(model, allow_nan=False, separators=(",", ":")) + "\n"
    (cikti / "n2_model.json").write_text(metin)
    ozet = dict(surum=SURUM, model_sha256=hashlib.sha256(metin.encode()).hexdigest(), veri_sha256=sha,
                parite=len(d["semboller"]), satir=len(t), egitim_ornek=len(i),
                son_egitim_saati_utc=dt.datetime.fromtimestamp(int(t[i].max()) * 3600, dt.timezone.utc).isoformat(),
                egitim_utc=model["egitim_utc"], basari_orani_egitim=round(float(y[i].mean()), 4))
    (cikti / "n2_egitim.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(ozet, ensure_ascii=False))
    return ozet


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("arsiv")
    p.add_argument("cikti")
    a = p.parse_args()
    egit(a.arsiv, a.cikti)

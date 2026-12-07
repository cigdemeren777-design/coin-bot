from . import b_fiyat, b_trend, b_momentum, b_volatilite, b_hacim, b_defter, b_piyasa, b_goreli, b_vadeli  # noqa: F401,E501  (botları kaydeder)
from .ortak import KAYIT

# Sembolden bağımsız botlar: her çalıştırmada yalnızca bir kez çalışır
GENEL_BOTLAR = {61, 62, 63, 64, 80, 81}


def tum_botlar():
    return sorted(KAYIT, key=lambda x: x[0])

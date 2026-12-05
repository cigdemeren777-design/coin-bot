/**
 * Oyunun temel sabitleri. Birimler: metre, saniye, radyan.
 *
 * ÖNEMLİ: Bu dosya hem istemcide (tahmin) hem sunucuda (yetkili simülasyon)
 * kullanılır. Bir değeri değiştirmek iki tarafı da aynı anda değiştirir;
 * böylece istemci tahmini sunucuyla birebir tutar.
 */

/** Simülasyon hızı (Hz). Her girdi tam olarak bir adım ilerletir. */
export const TICK_RATE = 30;
/** Bir simülasyon adımının süresi (sn). */
export const DT = 1 / TICK_RATE;

/** Yerçekimi (m/sn²). Gerçeğinden (9.81) biraz güçlü: zıplamalar daha seri hissettirir. */
export const GRAVITY = 20;

/** Hareket gövdesinin yarı genişliği (oyuncu, eksene hizalı bir kutu ile çarpışır). */
export const PLAYER_HALF_WIDTH = 0.33;
/** Ayakta boy (m). */
export const PLAYER_HEIGHT = 1.8;
/** Eğilmiş boy (m). */
export const CROUCH_HEIGHT = 1.2;
/** Ayakta göz yüksekliği (m, ayak tabanından). */
export const EYE_HEIGHT = 1.62;
/** Eğilmiş göz yüksekliği (m). */
export const CROUCH_EYE_HEIGHT = 1.04;
/** Takılmadan çıkılabilecek en yüksek basamak (m). */
export const STEP_HEIGHT = 0.45;

/** Koşma hızı (m/sn). */
export const RUN_SPEED = 5.6;
/** Eğilirken hız çarpanı. */
export const CROUCH_SPEED_MULT = 0.45;
/** Nişan alırken (ADS) hız çarpanı. */
export const ADS_SPEED_MULT = 0.62;
/** Zıplama ilk hızı (m/sn). Adımlı hesapta tepe noktası ≈ 1.1 m (1 m'lik sandığa çıkılır). */
export const JUMP_SPEED = 7.0;
/** Yerdeyken ivme katsayısı (Quake tarzı: hedef hızın saniyedeki katı). ~0.1 sn'de tam hıza çıkar. */
export const GROUND_ACCEL = 10;
/** Havadayken ivme katsayısı. Havada az kontrol. */
export const AIR_ACCEL = 1.6;
/** Yer sürtünmesi (1/sn). */
export const FRICTION = 8;
/** Sürtünmenin "en az bu hızdaymış gibi" uygulandığı eşik (m/sn): yavaşken çabuk durur. */
export const STOP_SPEED = 1.5;
/** Eğilme/kalkma hızı (oran/sn). */
export const CROUCH_RATE = 7;
/** En fazla düşme hızı (m/sn). */
export const MAX_FALL_SPEED = 30;

/** Yukarı/aşağı bakış sınırı (radyan, ~86°). */
export const PITCH_LIMIT = 1.5;

/** Can. */
export const MAX_HP = 100;
/** Hasar almadan bu kadar saniye geçince can kendiliğinden dolmaya başlar. */
export const REGEN_DELAY_SECONDS = 5;
/** Can dolma hızı (can/sn). Boştan tam cana ~8 sn. */
export const REGEN_PER_SECOND = 12;
/** Ölünce yeniden doğma süresi (sn). */
export const RESPAWN_SECONDS = 3;
/** Doğunca hasar almama süresi (sn). */
export const SPAWN_PROTECTION_SECONDS = 2;

/** Joystick girdisinin tam değeri: mf/mr alanları -100..100 arasında gönderilir. */
export const AXIS_MAX = 100;

/** Gecikme telafisinde en fazla ne kadar geri sarılır (ms). */
export const MAX_REWIND_MS = 600;
/** Uzaktaki oyuncuların ne kadar geriden yumuşatılarak çizileceği (ms). */
export const INTERP_DELAY_MS = 100;
/** Sunucunun durum gönderme aralığı (ms). Simülasyonla aynı: 30 Hz. */
export const PATCH_INTERVAL_MS = 1000 / TICK_RATE;

/**
 * HIZLI SOHBET VE SESLİ KONUŞMA (ortak tanımlar)
 *
 * Hızlı sohbet: yalnız hazır mesajlar gönderilir (serbest yazı yok: küfür/taciz
 * denetimi gerekmez, iki dilde de herkes kendi dilinde okur). Ağdan yalnızca
 * mesajın sıra numarası gider.
 *
 * Sesli konuşma: tarayıcılar arasında doğrudan (WebRTC, eşler arası) ses.
 * Sunucu yalnızca bağlantı kurma mesajlarını (teklif/cevap/ağ adayları) iletir;
 * sesin kendisi sunucudan geçmez.
 */

/** Hazır mesajlar (sıra numarası ağdan gider; sıra değişirse eski istemciler yanlış okur). */
export const QUICK_CHAT: ReadonlyArray<{ tr: string; en: string }> = [
  { tr: "Düşman burada!", en: "Enemy here!" },
  { tr: "Yardım et!", en: "Help me!" },
  { tr: "Beni takip et", en: "Follow me" },
  { tr: "Bekle", en: "Wait" },
  { tr: "Saldır!", en: "Attack!" },
  { tr: "Güzel atış!", en: "Nice shot!" },
  { tr: "Teşekkürler", en: "Thanks" },
  { tr: "İyi oyundu", en: "Good game" },
];

/** Aynı oyuncudan iki hızlı mesaj arası en az (ms): sohbeti boğmasın. */
export const CHAT_COOLDOWN_MS = 1500;

/** Ses bağlantı mesajının en büyük boyutu (karakter): kötüye kullanımı sınırlar. */
export const RTC_MAX_LEN = 12000;

export function validChat(i: unknown): number {
  return Number.isInteger(i) && (i as number) >= 0 && (i as number) < QUICK_CHAT.length ? (i as number) : -1;
}

/** Herkese açık STUN sunucusu (ağ adresini öğrenmek için; ses buradan geçmez). */
export const DEFAULT_ICE: Array<{ urls: string | string[]; username?: string; credential?: string }> = [
  { urls: "stun:stun.l.google.com:19302" },
];

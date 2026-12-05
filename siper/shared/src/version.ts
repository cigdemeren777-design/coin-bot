/**
 * AĞ PROTOKOLÜ SÜRÜMÜ
 *
 * Sunucu ile oyun sayfası aynı veri biçimini (MatchState şeması, mesajlar)
 * kullanmalıdır. Biçim değişen her güncellemede bu sayı bir artırılır.
 * Sayfa, bağlanmadan önce sunucunun /health cevabındaki sayıyla karşılaştırır;
 * uymazsa bozuk ekran yerine açık bir uyarı gösterir (ör. sunucu henüz
 * yeni sürüme güncellenmemişse).
 */
export const PROTOCOL = 4;

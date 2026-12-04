/**
 * Ağ şemaları (Colyseus Schema 5).
 *
 * - PlayerInput: istemcinin her simülasyon adımında gönderdiği girdi.
 *   Sadece düz (flat) ilkel alanlar olabilir.
 * - Player / MatchState: sunucunun yetkili durumu; her değişiklik
 *   otomatik olarak tüm istemcilere gider.
 */
import { schema, t, type SchemaType } from "@colyseus/schema";

/** Bir adımlık oyuncu girdisi. Sunucu her alanı `sanitize` ile sınırlar. */
export const PlayerInput = schema({
  /** İleri/geri (-100..100). Joystick analog olduğu için tam sayı ölçekli. */
  mf: t.int8().default(0),
  /** Sağ/sol (-100..100). */
  mr: t.int8().default(0),
  /** Bakış yönü (radyan, -π..π). 0 = -Z yönü. */
  yaw: t.float32().default(0),
  /** Yukarı/aşağı bakış (radyan). */
  pitch: t.float32().default(0),
  fire: t.boolean().default(false),
  jump: t.boolean().default(false),
  crouch: t.boolean().default(false),
  ads: t.boolean().default(false),
  reload: t.boolean().default(false),
}, "PlayerInput");
export type PlayerInput = SchemaType<typeof PlayerInput>;

export const Player = schema({
  // --- kimlik ---
  name: t.string().default(""),
  /** Renk sırası (karakter görünümü için). */
  color: t.uint8().default(0),
  /** Takım: 0 = yok (herkes tek), 1 = mavi, 2 = kırmızı. */
  team: t.uint8().default(0),
  /** Spread (dağılım) için oyuncuya özel tohum. Sunucu atar. */
  seed: t.uint16().default(0),

  // --- hareket (tahmin edilen alanlar) ---
  x: t.float32().default(0),
  y: t.float32().default(0),
  z: t.float32().default(0),
  vx: t.float32().default(0),
  vy: t.float32().default(0),
  vz: t.float32().default(0),
  grounded: t.boolean().default(false),
  /** Eğilme oranı: 0 = ayakta, 1 = tam eğilmiş. */
  crouch: t.float32().default(0),
  yaw: t.float32().default(0),
  pitch: t.float32().default(0),

  // --- silah (tahmin edilen alanlar) ---
  weapon: t.uint8().default(0),
  ammo: t.uint8().default(0),
  reserve: t.uint16().default(0),
  /** Şarjör değiştirmenin kalan süresi (sn). 0 = değiştirmiyor. */
  reloadT: t.float32().default(0),
  /** Bir sonraki atışa kalan süre (sn). */
  fireCd: t.float32().default(0),
  /** Seri atış sayacı: geri tepme deseninde neredeyiz (zamanla azalır). */
  spray: t.float32().default(0),
  /** Toplam atış sayacı (16 bit, başa döner). Dağılım tohumunun parçası. */
  shots: t.uint16().default(0),
  /** Tetik önceki adımda basılı mıydı (tek atışlı silahlar için). */
  trig: t.boolean().default(false),
  ads: t.boolean().default(false),

  // --- yaşam (sunucu belirler) ---
  alive: t.boolean().default(false),
  hp: t.uint8().default(0),
  /** Yeniden doğma anı (oda saati, ms). */
  respawnAt: t.float64().default(0),
  /** Doğuş korumasının bittiği an (oda saati, ms). */
  protUntil: t.float64().default(0),

  // --- skor ---
  kills: t.uint16().default(0),
  deaths: t.uint16().default(0),
  /** Ölmeden üst üste öldürme (seri). */
  streak: t.uint8().default(0),
}, "Player");
export type Player = SchemaType<typeof Player>;

export const MatchState = schema({
  players: t.map(Player),
  serverName: t.string().default(""),
  /** Açık sunucu numarası (1..10); özel odada 0. */
  serverId: t.uint8().default(0),
  /** Özel oda kodu (açık sunucuda ""). */
  code: t.string().default(""),
  mapId: t.string().default(""),
  mode: t.string().default(""),
  /** 0 = oynanıyor, 1 = maç bitti (skor tablosu). */
  phase: t.uint8().default(0),
  /** Bu evrenin bittiği an (oda saati, ms). */
  phaseEndsAt: t.float64().default(0),
  /** Maç sonunda kazananın adı. */
  winner: t.string().default(""),
  /** Öldürme hedefi. */
  killLimit: t.uint16().default(0),
}, "MatchState");
export type MatchState = SchemaType<typeof MatchState>;

/**
 * İstemcinin tahmin ettiği (reconciler'ın aynaladığı) oyuncu alanları.
 * Paylaşılan `stepPlayer` fonksiyonu yalnızca bunları okur/yazar.
 */
export const PREDICTED_FIELDS = [
  "x", "y", "z", "vx", "vy", "vz", "grounded", "crouch", "yaw", "pitch",
  "weapon", "ammo", "reserve", "reloadT", "fireCd", "spray", "shots", "trig", "ads",
  "alive", "seed",
] as const;

/** Gecikme telafisi için geçmişi tutulan alanlar (hitbox konumu). */
export const REWIND_FIELDS = ["x", "y", "z", "crouch"] as const;

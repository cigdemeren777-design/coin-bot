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
  /** Silah seçimi (tek adımlık): 0 = yok, 1 = sıradaki, 2..4 = yuva 0..2. */
  sel: t.int8().default(0),
  /** Fırlatma (tek adımlık): 0 = yok, 1 = el bombası, 2 = bıçak fırlat. */
  thr: t.uint8().default(0),
  /** Kullan (basılı tutulur): bomba modunda kurma / imha. */
  use: t.boolean().default(false),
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
  /** Elde tutulan silahın kimliği (yuvadan türetilir). */
  weapon: t.uint8().default(0),
  /** Elde tutulan yuva: 0 = ana silah, 1 = tabanca, 2 = bıçak. */
  slot: t.uint8().default(0),
  /** Ana silahın kimliği (doğarken oyuncunun seçimi). */
  primary: t.uint8().default(0),
  /** Ana silah: şarjördeki ve yedek mermi. */
  ammoP: t.uint8().default(0),
  resP: t.uint16().default(0),
  /** Tabanca: şarjördeki ve yedek mermi. */
  ammoS: t.uint8().default(0),
  resS: t.uint16().default(0),
  /** Kalan el bombası. */
  gren: t.uint8().default(0),
  /** Kalan sis ve flaş bombası. */
  smoke: t.uint8().default(0),
  flash: t.uint8().default(0),
  /** Fırlatılabilir bıçağın yenilenmesine kalan süre (sn). */
  knifeCd: t.float32().default(0),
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
  /** Zırh (yelek): hasar önce zırhtan düşer. */
  armor: t.uint8().default(0),
  /** Radar (5'li seri ödülü) bitiş anı (oda saati, ms). */
  radarUntil: t.float64().default(0),
  /** Yeniden doğma anı (oda saati, ms). */
  respawnAt: t.float64().default(0),
  /** Doğuş korumasının bittiği an (oda saati, ms). */
  protUntil: t.float64().default(0),

  // --- skor ---
  kills: t.uint16().default(0),
  deaths: t.uint16().default(0),
  /** Silah kilitli mi (Silah Oyunu / Sadece Bıçak: silah değiştirilemez). */
  lock: t.boolean().default(false),
  /** Ölmeden üst üste öldürme (seri). */
  streak: t.uint8().default(0),
  /** Bomba modu: raunt başında beklemede (hareket ve ateş yok). */
  frz: t.boolean().default(false),
  /** Bomba modu: yaptığı iş (bomb.ts ACT_*) ve ilerlemesi 0..1. */
  act: t.uint8().default(0),
  actT: t.float32().default(0),
}, "Player");
export type Player = SchemaType<typeof Player>;

/** Haritadaki toplanabilir eşya (şimdilik zırh yeleği). */
export const Pickup = schema({
  x: t.float32().default(0),
  y: t.float32().default(0),
  z: t.float32().default(0),
  /** 1 = zırh yeleği. */
  kind: t.uint8().default(1),
  /** Yerde mi (alınınca bir süre kaybolur). */
  active: t.boolean().default(true),
}, "Pickup");
export type Pickup = SchemaType<typeof Pickup>;

export const MatchState = schema({
  players: t.map(Player),
  pickups: t.array(Pickup),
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
  /** Gece mi? (özel odada oda kuran seçer) */
  night: t.boolean().default(false),
  /** Oda sahibinin oturum kimliği (özel oda; açık sunucuda ""). */
  host: t.string().default(""),
  /** Maç sonu madalyaları (JSON: Medal[]). */
  medals: t.string().default(""),
  /** Oda şifreli mi? */
  locked: t.boolean().default(false),
  /** Etkileşimli eşyaların durumu: her eşya için bir rakam (harita sırasıyla), bkz. PropDef. */
  props: t.string().default(""),
  /** Hava: 0 açık, 1 yağmur, 2 kum fırtınası (bkz. weather.ts). */
  weather: t.uint8().default(0),
  /** Takım Ölüm Maçı: Mavi (1) ve Kırmızı (2) takımın öldürmeleri. */
  score1: t.uint16().default(0),
  score2: t.uint16().default(0),
  // --- Bomba modu (bkz. bomb.ts) ---
  /** Raunt numarası (1'den başlar), evresi, saldıran takım. */
  round: t.uint8().default(0),
  rphase: t.uint8().default(0),
  atk: t.uint8().default(0),
  /** Bombanın durumu, yeri, taşıyanı ve kurulduğu nokta (0 A, 1 B, -1 yok). */
  bomb: t.uint8().default(0),
  bx: t.float32().default(0),
  by: t.float32().default(0),
  bz: t.float32().default(0),
  carrier: t.string().default(""),
  bSite: t.int8().default(-1),
  /** Son rauntu kazanan takım ve nedeni (bomb.ts WHY_*). */
  rWin: t.uint8().default(0),
  rWhy: t.uint8().default(0),
}, "MatchState");
export type MatchState = SchemaType<typeof MatchState>;

/**
 * İstemcinin tahmin ettiği (reconciler'ın aynaladığı) oyuncu alanları.
 * Paylaşılan `stepPlayer` fonksiyonu yalnızca bunları okur/yazar.
 */
export const PREDICTED_FIELDS = [
  "x", "y", "z", "vx", "vy", "vz", "grounded", "crouch", "yaw", "pitch",
  "weapon", "slot", "primary", "ammoP", "resP", "ammoS", "resS", "gren", "smoke", "flash", "knifeCd", "reloadT", "fireCd", "spray", "shots", "trig", "ads",
  "alive", "seed", "lock", "frz",
] as const;

/** Gecikme telafisi için geçmişi tutulan alanlar (hitbox konumu). */
export const REWIND_FIELDS = ["x", "y", "z", "crouch"] as const;

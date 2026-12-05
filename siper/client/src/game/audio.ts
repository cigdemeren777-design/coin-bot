/**
 * SES (WebAudio ile kodda üretilen sesler)
 *
 * Prototip için ses dosyası indirmeden; gürültü + filtre + osilatörle
 * silah, adım, şarjör, isabet sesleri üretilir. Diğer oyuncuların sesleri
 * 3D konumludur (sağdan gelen ses sağ kulaktan duyulur, uzaktaki boğuk).
 * 4. aşamada CC0 ses kayıtlarıyla zenginleşecek.
 *
 * Tarayıcılar sesi ancak kullanıcı bir butona dokunduktan sonra açar;
 * bu yüzden `unlock()` OYNA butonunda çağrılır.
 */
import { Surface } from "@siper/shared/maps/index";
import { settings } from "../settings.ts";

/**
 * Menü müziği: Am – F – C – G döngüsü (her akor 2.4 sn). Yumuşak pad + seyrek arpej.
 * Frekanslar Hz; kodla çalınır, dosya yok.
 */
const CHORDS: number[][] = [
  [220.0, 261.63, 329.63],   // Am
  [174.61, 220.0, 261.63],   // F
  [196.0, 261.63, 329.63],   // C (G-C-E)
  [196.0, 246.94, 293.66],   // G
];
const CHORD_SEC = 2.4;

type Vec3 = { x: number; y: number; z: number };

export class GameAudio {
  private ctx: AudioContext | null = null;
  private master!: GainNode;
  /** Flaşta seslerin boğuklaşması için alçak geçiren süzgeç (normalde etkisiz). */
  private muffle!: BiquadFilterNode;
  private reverbIn!: GainNode;
  private noise!: AudioBuffer;
  private lastStep = 0;
  private lastImpact = 0;
  private impactsThisFrame = 0;
  private readonly mobile = matchMedia("(pointer: coarse)").matches;
  /** Hava ortam sesi: istenen tür ve çalan düğümler. */
  private ambientKind = 0;
  private ambientNodes: { src: AudioScheduledSourceNode[]; gain: GainNode } | null = null;
  /** Müzik çıkışı (efektlerden ayrı ses düzeyi) ve zamanlayıcı. */
  private musicOut!: GainNode;
  /** Sesli konuşma çıkışı (arkadaşların sesi; ayrı ses düzeyi). */
  private voiceOut!: GainNode;
  private musicOn = false;
  private musicTimer = 0;
  private musicNext = 0;
  private musicStep = 0;

  /** İlk dokunuşta çağrılmalı. */
  unlock(): void {
    if (this.ctx) { void this.ctx.resume(); return; }
    const AC = window.AudioContext ?? (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    if (!AC) return;
    const ctx = new AC({ latencyHint: "interactive" });
    this.ctx = ctx;
    const comp = ctx.createDynamicsCompressor();
    comp.threshold.value = -14;
    comp.ratio.value = 6;
    this.master = ctx.createGain();
    this.master.gain.value = settings.sfxVol;
    this.muffle = ctx.createBiquadFilter();
    this.muffle.type = "lowpass";
    this.muffle.frequency.value = 20000;
    this.master.connect(this.muffle).connect(comp).connect(ctx.destination);
    this.musicOut = ctx.createGain();
    this.musicOut.gain.value = settings.musicVol * 0.5;
    this.musicOut.connect(ctx.destination);
    this.voiceOut = ctx.createGain();
    this.voiceOut.gain.value = settings.voiceVol;
    this.voiceOut.connect(ctx.destination);

    // 1 sn beyaz gürültü (tüm patlama/adım seslerinin hammaddesi)
    const len = ctx.sampleRate;
    this.noise = ctx.createBuffer(1, len, ctx.sampleRate);
    const d = this.noise.getChannelData(0);
    for (let i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;

    // Basit yankı (beton avlu hissi)
    const ir = ctx.createBuffer(2, Math.floor(ctx.sampleRate * 1.1), ctx.sampleRate);
    for (let ch = 0; ch < 2; ch++) {
      const data = ir.getChannelData(ch);
      for (let i = 0; i < data.length; i++) data[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / data.length, 3.2);
    }
    const conv = ctx.createConvolver();
    conv.buffer = ir;
    const wet = ctx.createGain();
    wet.gain.value = 0.22;
    this.reverbIn = ctx.createGain();
    this.reverbIn.connect(conv).connect(wet).connect(this.master);
    void ctx.resume();
    // Ses açılmadan önce istenen hava sesi şimdi başlasın
    if (this.ambientKind) { const k = this.ambientKind; this.ambientKind = 0; this.ambient(k); }
    if (this.musicOn) { this.musicOn = false; this.music(true); }
  }

  get ready(): boolean {
    return !!this.ctx && this.ctx.state === "running";
  }

  /** Dinleyici (kamera) konumu ve yönü. Her kare. */
  setListener(p: Vec3, fwd: Vec3): void {
    const ctx = this.ctx;
    if (!ctx) return;
    const l = ctx.listener;
    if (l.positionX) {
      const t = ctx.currentTime;
      l.positionX.setValueAtTime(p.x, t); l.positionY.setValueAtTime(p.y, t); l.positionZ.setValueAtTime(p.z, t);
      l.forwardX.setValueAtTime(fwd.x, t); l.forwardY.setValueAtTime(fwd.y, t); l.forwardZ.setValueAtTime(fwd.z, t);
      l.upX.setValueAtTime(0, t); l.upY.setValueAtTime(1, t); l.upZ.setValueAtTime(0, t);
    } else {
      // Eski Safari
      (l as unknown as { setPosition(x: number, y: number, z: number): void }).setPosition(p.x, p.y, p.z);
      (l as unknown as { setOrientation(a: number, b: number, c: number, d: number, e: number, f: number): void }).setOrientation(fwd.x, fwd.y, fwd.z, 0, 1, 0);
    }
    this.impactsThisFrame = 0;
  }

  /** Konumlu çıkış (null = kendi sesimiz, ortada). */
  private out(pos: Vec3 | null, listener?: Vec3): AudioNode {
    const ctx = this.ctx!;
    if (!pos) return this.master;
    const pan = ctx.createPanner();
    pan.panningModel = this.mobile ? "equalpower" : "HRTF";
    pan.distanceModel = "inverse";
    pan.refDistance = 3;
    pan.rolloffFactor = 1.1;
    pan.maxDistance = 200;
    if (pan.positionX) {
      pan.positionX.value = pos.x; pan.positionY.value = pos.y; pan.positionZ.value = pos.z;
    } else {
      (pan as unknown as { setPosition(x: number, y: number, z: number): void }).setPosition(pos.x, pos.y, pos.z);
    }
    // Uzaktaki ses boğuklaşır
    let node: AudioNode = pan;
    if (listener) {
      const dist = Math.hypot(pos.x - listener.x, pos.y - listener.y, pos.z - listener.z);
      const lp = ctx.createBiquadFilter();
      lp.type = "lowpass";
      lp.frequency.value = Math.max(900, 16000 * Math.exp(-dist / 35));
      lp.connect(pan);
      node = lp;
    }
    pan.connect(this.master);
    return node;
  }

  private noiseSrc(offset = Math.random() * 0.5): AudioBufferSourceNode {
    const s = this.ctx!.createBufferSource();
    s.buffer = this.noise;
    s.loop = true;
    s.loopStart = offset;
    return s;
  }

  /** Zarflı gürültü patlaması. */
  private burst(dest: AudioNode, t: number, type: BiquadFilterType, freq: number, q: number, gain: number, decay: number, attack = 0.002): void {
    const ctx = this.ctx!;
    const src = this.noiseSrc();
    const f = ctx.createBiquadFilter();
    f.type = type; f.frequency.value = freq; f.Q.value = q;
    const g = ctx.createGain();
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(gain, t + attack);
    g.gain.exponentialRampToValueAtTime(0.0008, t + attack + decay);
    src.connect(f).connect(g).connect(dest);
    src.start(t, Math.random() * 0.5);
    src.stop(t + attack + decay + 0.05);
  }

  /** Kısa ton (tık, ding, gümbürtü). */
  private tone(dest: AudioNode, t: number, type: OscillatorType, f0: number, f1: number, gain: number, decay: number): void {
    const ctx = this.ctx!;
    const o = ctx.createOscillator();
    o.type = type;
    o.frequency.setValueAtTime(f0, t);
    o.frequency.exponentialRampToValueAtTime(Math.max(20, f1), t + decay);
    const g = ctx.createGain();
    g.gain.setValueAtTime(gain, t);
    g.gain.exponentialRampToValueAtTime(0.0008, t + decay);
    o.connect(g).connect(dest);
    o.start(t);
    o.stop(t + decay + 0.02);
  }

  /**
   * Silah sesi. pos = null → kendi silahımız. `weapon`: silah kimliği; her silahın
   * kendi tınısı var (tabanca keskin, pompalı tok ve uzun, keskin nişancı çok güçlü
   * ve yankılı, hafif makineli kısa ve hızlı). Bıçakta savurma sesi.
   */
  gunshot(pos: Vec3 | null, listener?: Vec3, weapon = 0): void {
    if (!this.ready) return;
    const ctx = this.ctx!;
    const t = ctx.currentTime;
    const dest = this.out(pos, listener);
    const v = pos ? 1 : 0.75;
    if (weapon === 5) {
      // Bıçak: havayı yaran "vuş"
      this.burst(dest, t, "bandpass", 1800, 1.5, 0.35 * v, 0.12, 0.03);
      this.burst(dest, t + 0.03, "bandpass", 3200, 2, 0.2 * v, 0.08, 0.02);
      return;
    }
    // [çatırtı frek., patlama frek., gövde frek., gövde süresi, göğüs vuruşu, yankı, ses düzeyi]
    const prof: Record<number, [number, number, number, number, number, number, number]> = {
      0: [2500, 1100, 420, 0.24, 140, 0.45, 1],
      1: [3200, 1500, 520, 0.16, 180, 0.35, 0.8],
      2: [2900, 1300, 480, 0.15, 160, 0.3, 0.75],
      3: [1800, 800, 300, 0.38, 100, 0.6, 1.25],
      4: [2200, 900, 260, 0.45, 80, 0.9, 1.4],
    };
    const [crack, blast, bodyF, bodyD, thump, rev, vol] = prof[weapon] ?? prof[0];
    const k = v * vol;
    this.burst(dest, t, "highpass", crack, 0.7, 0.5 * k, 0.03);      // mekanik çatırtı
    this.burst(dest, t, "bandpass", blast, 0.9, 1.1 * k, 0.11);      // patlama
    this.burst(dest, t, "lowpass", bodyF, 0.7, 1.0 * k, bodyD);      // gövde
    this.tone(dest, t, "sine", thump, 42, 0.9 * k, 0.13);            // göğüs vuruşu
    this.burst(this.reverbIn, t, "bandpass", 900, 0.6, rev * k * (pos ? 0.8 : 1), 0.12 + rev * 0.2);
    // Pompalı/keskin nişancı: atıştan sonra pompa/sürgü sesi (kendi silahımızda)
    if (!pos && (weapon === 3 || weapon === 4)) {
      this.burst(this.master, t + 0.22, "bandpass", 1600, 3, 0.35, 0.05);
      this.burst(this.master, t + 0.42, "bandpass", 2200, 3, 0.4, 0.05);
    }
  }

  /** El bombası patlaması: derin gümbürtü + uzun yankı. */
  explosion(pos: Vec3, listener: Vec3): void {
    if (!this.ready) return;
    const t = this.ctx!.currentTime;
    const dest = this.out(pos, listener);
    this.burst(dest, t, "lowpass", 180, 0.7, 2.2, 0.9, 0.004);
    this.burst(dest, t, "bandpass", 700, 0.6, 1.4, 0.35);
    this.tone(dest, t, "sine", 70, 28, 1.6, 0.7);
    this.burst(this.reverbIn, t + 0.02, "lowpass", 500, 0.5, 1.2, 0.9);
  }

  /** Flaş bombası patlaması: keskin, yüksek bir pat. */
  flashbang(pos: Vec3, listener: Vec3): void {
    if (!this.ready) return;
    const t = this.ctx!.currentTime;
    const dest = this.out(pos, listener);
    this.burst(dest, t, "highpass", 1200, 0.7, 1.6, 0.35, 0.001);
    this.burst(dest, t, "lowpass", 400, 0.7, 1.2, 0.4, 0.002);
    this.burst(this.reverbIn, t + 0.01, "bandpass", 2000, 0.6, 0.8, 0.7);
  }

  /** Flaşa yakalanınca: `dur` sn kulak çınlar, diğer sesler boğuklaşır. */
  deafen(dur: number): void {
    if (!this.ready) return;
    const ctx = this.ctx!, t = ctx.currentTime;
    const f = this.muffle.frequency;
    f.cancelScheduledValues(t);
    f.setValueAtTime(380, t);
    f.setValueAtTime(380, t + dur * 0.5);
    f.exponentialRampToValueAtTime(20000, t + dur * 1.2);
    // Çınlama (boğukluk süzgecinden geçmez)
    const o = ctx.createOscillator();
    o.type = "sine";
    o.frequency.value = 3600;
    const g = ctx.createGain();
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(0.09 * settings.sfxVol, t + 0.05);
    g.gain.setValueAtTime(0.09 * settings.sfxVol, t + dur * 0.4);
    g.gain.exponentialRampToValueAtTime(0.0005, t + dur * 1.2);
    o.connect(g).connect(ctx.destination);
    o.start(t);
    o.stop(t + dur * 1.2 + 0.05);
  }

  /** Kurulu bombanın bip sesi (son saniyelerde daha tiz). */
  bombBeep(pos: Vec3, listener: Vec3, urgent: boolean): void {
    if (!this.ready) return;
    const t = this.ctx!.currentTime;
    const f = urgent ? 2900 : 2300;
    this.tone(this.out(pos, listener), t, "square", f, f, 0.12, 0.09);
  }

  /** Bomba kuruldu / imha edildi: kısa elektronik ses (herkese, konumsuz). */
  bombSignal(planted: boolean): void {
    if (!this.ready) return;
    const t = this.ctx!.currentTime;
    const notes = planted ? [880, 1320, 1760] : [1760, 1320, 880];
    notes.forEach((f, i) => this.tone(this.master, t + i * 0.11, "square", f, f, 0.08, 0.1));
  }

  /** Sis bombası dumanı salarken: uzun fısıltı. */
  smoke(pos: Vec3, listener: Vec3): void {
    if (!this.ready) return;
    const t = this.ctx!.currentTime;
    const dest = this.out(pos, listener);
    this.burst(dest, t, "bandpass", 2600, 0.8, 0.5, 2.6, 0.08);
    this.burst(dest, t, "lowpass", 700, 0.7, 0.3, 1.8, 0.05);
  }

  /**
   * Sürekli hava sesi: 1 yağmur (hışırtı + damla tıkırtısı), 2 kum fırtınası
   * (uğuldayan rüzgâr), 0 sus. Aynı tür yeniden istenirse bir şey yapmaz.
   */
  ambient(kind: number): void {
    if (kind === this.ambientKind && (this.ambientNodes || !kind)) return;
    this.ambientKind = kind;
    const ctx = this.ctx;
    // Eskisini yavaşça kıs
    if (this.ambientNodes && ctx) {
      const old = this.ambientNodes;
      old.gain.gain.setTargetAtTime(0, ctx.currentTime, 0.4);
      setTimeout(() => old.src.forEach((s) => s.stop()), 2000);
    }
    this.ambientNodes = null;
    if (!kind || !ctx) return;
    const t = ctx.currentTime;
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0, t);
    gain.gain.setTargetAtTime(1, t, 0.8);
    gain.connect(this.master);
    const src: AudioScheduledSourceNode[] = [];
    const noise = (type: BiquadFilterType, freq: number, q: number, level: number): GainNode => {
      const n = this.noiseSrc();
      const f = ctx.createBiquadFilter();
      f.type = type; f.frequency.value = freq; f.Q.value = q;
      const g = ctx.createGain();
      g.gain.value = level;
      n.connect(f).connect(g).connect(gain);
      n.start();
      src.push(n);
      return g;
    };
    if (kind === 1) {
      noise("lowpass", 1400, 0.4, 0.22);   // geniş yağmur hışırtısı
      noise("highpass", 5000, 0.5, 0.06);  // ince damla cızırtısı
    } else {
      const wind = noise("bandpass", 380, 0.9, 0.35);
      noise("highpass", 2500, 0.4, 0.05);  // savrulan kum
      // Rüzgâr dalgalanması: yavaş LFO ses düzeyini oynatır
      const lfo = ctx.createOscillator();
      lfo.frequency.value = 0.17;
      const depth = ctx.createGain();
      depth.gain.value = 0.18;
      lfo.connect(depth).connect(wind.gain);
      lfo.start();
      src.push(lfo);
    }
    this.ambientNodes = { src, gain };
  }

  /** Ayarlardan gelen ses düzeyleri (0..1). */
  setVolumes(sfx: number, music: number, voice = settings.voiceVol): void {
    if (!this.ctx) return;
    const t = this.ctx.currentTime;
    this.master.gain.setTargetAtTime(sfx, t, 0.05);
    this.musicOut.gain.setTargetAtTime(music * 0.5, t, 0.05);
    this.voiceOut.gain.setTargetAtTime(voice, t, 0.05);
  }

  /** Sesli konuşma için ses bağlamı ve çıkış düğümü (ses henüz açılmadıysa null). */
  voiceOutput(): { ctx: AudioContext; dest: AudioNode } | null {
    return this.ctx ? { ctx: this.ctx, dest: this.voiceOut } : null;
  }

  /** Menü müziği aç/kapa (maça girince kapanır). Ses açılmadan istenirse sonra başlar. */
  music(on: boolean): void {
    if (on === this.musicOn) return;
    this.musicOn = on;
    clearInterval(this.musicTimer);
    this.musicTimer = 0;
    if (!on || !this.ctx) return;
    this.musicNext = this.ctx.currentTime + 0.1;
    // Önden çalma: her 0.5 sn'de, 1 sn ileriye kadar olan akorları zamanla
    const tick = () => {
      const ctx = this.ctx!;
      while (this.musicNext < ctx.currentTime + 1) {
        this.playChord(this.musicNext, CHORDS[this.musicStep % CHORDS.length]);
        this.musicStep++;
        this.musicNext += CHORD_SEC;
      }
    };
    tick();
    this.musicTimer = window.setInterval(tick, 500);
  }

  /** Bir akor: yumuşak pad (yavaş giriş/çıkış) + iki arpej notası. */
  private playChord(t: number, notes: number[]): void {
    const ctx = this.ctx!;
    const lp = ctx.createBiquadFilter();
    lp.type = "lowpass";
    lp.frequency.value = 1200;
    lp.connect(this.musicOut);
    for (const f of notes) {
      for (const det of [-4, 4]) {
        const o = ctx.createOscillator();
        o.type = "triangle";
        o.frequency.value = f;
        o.detune.value = det;
        const g = ctx.createGain();
        g.gain.setValueAtTime(0, t);
        g.gain.linearRampToValueAtTime(0.05, t + 0.8);
        g.gain.linearRampToValueAtTime(0, t + CHORD_SEC + 0.6);
        o.connect(g).connect(lp);
        o.start(t);
        o.stop(t + CHORD_SEC + 0.7);
      }
    }
    // Bas notası (bir oktav aşağı)
    this.musicNote(lp, t, notes[0] / 2, 0.09, CHORD_SEC);
    // Arpej: üst notalar, yarım ve bir buçuk vuruşta
    this.musicNote(lp, t + 0.6, notes[2] * 2, 0.03, 0.9);
    this.musicNote(lp, t + 1.8, notes[1] * 2, 0.025, 0.9);
  }

  private musicNote(dest: AudioNode, t: number, f: number, gain: number, len: number): void {
    const ctx = this.ctx!;
    const o = ctx.createOscillator();
    o.type = "sine";
    o.frequency.value = f;
    const g = ctx.createGain();
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(gain, t + 0.04);
    g.gain.exponentialRampToValueAtTime(0.0005, t + len);
    o.connect(g).connect(dest);
    o.start(t);
    o.stop(t + len + 0.05);
  }

  /** Cam kırılması: tiz şangırtı + dağılan kırıntı çınlamaları. */
  glass(pos: Vec3, listener: Vec3): void {
    if (!this.ready) return;
    const t = this.ctx!.currentTime;
    const dest = this.out(pos, listener);
    this.burst(dest, t, "highpass", 3500, 0.8, 1.0, 0.25);
    this.burst(dest, t, "bandpass", 6000, 2, 0.6, 0.4);
    for (let i = 0; i < 6; i++) {
      const tt = t + 0.04 + Math.random() * 0.35;
      const f = 3000 + Math.random() * 4000;
      this.tone(dest, tt, "sine", f, f * 0.95, 0.12, 0.06);
    }
  }

  /** Kapı: açılırken gıcırtı + tok vuruş, kapanırken yalnız tok vuruş. */
  door(pos: Vec3, listener: Vec3, opening: boolean): void {
    if (!this.ready) return;
    const t = this.ctx!.currentTime;
    const dest = this.out(pos, listener);
    if (opening) this.tone(dest, t, "sawtooth", 420, 560, 0.05, 0.3);
    this.burst(dest, t + (opening ? 0.05 : 0.25), "lowpass", 300, 1, 0.5, 0.12);
    this.tone(dest, t + (opening ? 0.05 : 0.25), "sine", 110, 70, 0.4, 0.1);
  }

  /** Hazır mesaj geldi: kısa, yumuşak iki notalı bildirim. */
  chatPing(): void {
    if (!this.ready) return;
    const t = this.ctx!.currentTime;
    this.tone(this.master, t, "sine", 880, 880, 0.12, 0.08);
    this.tone(this.master, t + 0.08, "sine", 1320, 1320, 0.1, 0.1);
  }

  /** Metal "tık": el bombası sekmesi, bıçak saplanması. */
  clink(pos: Vec3, listener: Vec3, high = false): void {
    if (!this.ready) return;
    const t = this.ctx!.currentTime;
    const dest = this.out(pos, listener);
    this.tone(dest, t, "triangle", high ? 2600 : 1500, high ? 2400 : 1300, 0.25, 0.08);
    this.burst(dest, t, "bandpass", high ? 4000 : 2500, 4, 0.25, 0.04);
  }

  /** El bombası/bıçak atma: kısa savrulma. */
  throwSound(): void {
    if (!this.ready) return;
    const t = this.ctx!.currentTime;
    this.burst(this.master, t, "bandpass", 1200, 1.2, 0.3, 0.15, 0.04);
  }

  /** Silah değiştirme: metal sürtünmesi. */
  draw(): void {
    if (!this.ready) return;
    const t = this.ctx!.currentTime;
    this.burst(this.master, t, "bandpass", 2600, 3, 0.25, 0.06);
    this.burst(this.master, t + 0.12, "bandpass", 1900, 3, 0.3, 0.05);
  }

  /** Zırh alındı / radar açıldı: kısa yükselen ton. */
  pickup(): void {
    if (!this.ready) return;
    const t = this.ctx!.currentTime;
    this.tone(this.master, t, "triangle", 600, 900, 0.3, 0.12);
    this.tone(this.master, t + 0.1, "triangle", 900, 1300, 0.3, 0.15);
  }

  /** Adım sesi (kısa aralıklarla sınırlandırılır). */
  footstep(pos: Vec3 | null, listener?: Vec3, loud = 1): void {
    if (!this.ready) return;
    const ctx = this.ctx!;
    const t = ctx.currentTime;
    if (pos === null) {
      if (t - this.lastStep < 0.2) return;
      this.lastStep = t;
    }
    const dest = this.out(pos, listener);
    const g = (pos ? 0.55 : 0.18) * loud;
    this.burst(dest, t, "bandpass", 700 + Math.random() * 300, 1.2, g, 0.06, 0.004);
    this.burst(dest, t + 0.012, "lowpass", 260, 0.8, g * 0.8, 0.05, 0.003);
  }

  land(): void {
    if (!this.ready) return;
    const t = this.ctx!.currentTime;
    this.burst(this.master, t, "lowpass", 300, 0.7, 0.35, 0.12, 0.003);
  }

  jump(): void {
    if (!this.ready) return;
    const t = this.ctx!.currentTime;
    this.burst(this.master, t, "bandpass", 500, 1, 0.12, 0.05, 0.003);
  }

  /** Şarjör değiştirme: çıkar, tak, mekanizmayı çek. */
  reload(duration: number): void {
    if (!this.ready) return;
    const t = this.ctx!.currentTime;
    const m = this.master;
    this.burst(m, t + duration * 0.15, "bandpass", 2200, 3, 0.35, 0.04);
    this.tone(m, t + duration * 0.16, "square", 900, 500, 0.06, 0.04);
    this.burst(m, t + duration * 0.6, "bandpass", 1800, 3, 0.45, 0.05);
    this.tone(m, t + duration * 0.61, "square", 700, 400, 0.08, 0.05);
    this.burst(m, t + duration * 0.85, "bandpass", 3000, 4, 0.4, 0.03);
    this.burst(m, t + duration * 0.9, "bandpass", 2400, 4, 0.45, 0.04);
  }

  dryFire(): void {
    if (!this.ready) return;
    const t = this.ctx!.currentTime;
    this.burst(this.master, t, "bandpass", 3200, 5, 0.35, 0.025);
  }

  /** İsabet onayı (hitmarker sesi). */
  hit(head: boolean, kill: boolean): void {
    if (!this.ready) return;
    const t = this.ctx!.currentTime;
    const m = this.master;
    if (kill) {
      this.tone(m, t, "triangle", 1400, 1300, 0.35, 0.08);
      this.tone(m, t + 0.07, "triangle", 950, 900, 0.35, 0.16);
    } else if (head) {
      this.tone(m, t, "sine", 2600, 2500, 0.35, 0.18);
      this.burst(m, t, "highpass", 5000, 1, 0.2, 0.02);
    } else {
      this.burst(m, t, "bandpass", 3800, 2, 0.45, 0.03);
      this.tone(m, t, "square", 1900, 1700, 0.06, 0.03);
    }
  }

  /** Vurulma sesi. */
  hurt(): void {
    if (!this.ready) return;
    const t = this.ctx!.currentTime;
    this.tone(this.master, t, "sine", 160, 60, 0.6, 0.18);
    this.burst(this.master, t, "lowpass", 600, 1, 0.4, 0.08);
  }

  /** Merminin yüzeye çarpma sesi (yakındaysa). */
  impact(pos: Vec3, surface: number, listener: Vec3): void {
    if (!this.ready) return;
    const dist = Math.hypot(pos.x - listener.x, pos.y - listener.y, pos.z - listener.z);
    if (dist > 30 || this.impactsThisFrame > 2) return;
    const ctx = this.ctx!;
    const t = ctx.currentTime;
    if (t - this.lastImpact < 0.03) return;
    this.lastImpact = t;
    this.impactsThisFrame++;
    const dest = this.out(pos, listener);
    if (surface === Surface.Metal) {
      this.tone(dest, t, "sine", 2400 + Math.random() * 1600, 1800, 0.25, 0.25);
      this.burst(dest, t, "highpass", 3000, 1, 0.3, 0.03);
    } else if (surface === Surface.Wood) {
      this.burst(dest, t, "bandpass", 800, 4, 0.5, 0.05);
      this.tone(dest, t, "triangle", 300, 200, 0.2, 0.06);
    } else if (surface === Surface.Flesh) {
      this.burst(dest, t, "lowpass", 500, 1, 0.5, 0.07);
    } else {
      this.burst(dest, t, "bandpass", 1600, 1.5, 0.4, 0.04);
      this.burst(dest, t, "lowpass", 700, 1, 0.25, 0.06);
    }
  }
}

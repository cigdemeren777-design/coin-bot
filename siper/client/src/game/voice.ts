/**
 * SESLİ KONUŞMA (WebRTC, eşler arası)
 *
 * Odadaki sesli konuşmaya katılan her oyuncu diğerleriyle doğrudan bir ses
 * bağlantısı kurar (en fazla 11 bağlantı; yalnız ses, ~24 kbit/sn). Sunucu sesi
 * taşımaz, yalnızca bağlantı kurma mesajlarını iletir.
 *
 * Bağlantıyı her çiftte oturum kimliği küçük olan taraf başlatır: ses kanalını o
 * ekler ve teklif yapar; öbür taraf gelen teklifin kanalını kullanıp cevap verir
 * (iki taraf da kanal eklerse sesler yanlış kanala gider). Yeniden bağlanmada
 * çakışma olursa "kibar/kaba eş" yöntemi (perfect negotiation) çözer.
 *
 * Mikrofon yalnızca gerektiğinde istenir (bas-konuş düğmesine ilk basışta ya da
 * açık mikrofon seçiliyse). İzin verilmese de diğerleri dinlenebilir.
 *
 * Not: Bazı mobil ağlarda doğrudan bağlantı kurulamaz; o zaman bir TURN
 * aktarıcısı gerekir (sunucuda TURN_URL/TURN_USERNAME/TURN_CREDENTIAL ortam
 * değişkenleriyle eklenir).
 */
import { DEFAULT_ICE } from "@siper/shared/chat";

interface Peer {
  pc: RTCPeerConnection;
  /** Bizim sesimizi gönderen uç (cevap veren tarafta teklif gelince belli olur). */
  sender: RTCRtpSender | null;
  audio: HTMLAudioElement;
  node: AudioNode | null;
  polite: boolean;
  makingOffer: boolean;
  ignoreOffer: boolean;
}

type Send = (type: string, msg: unknown) => void;

export type MicMode = "ptt" | "open";

export class VoiceChat {
  private peers = new Map<string, Peer>();
  private ice: RTCIceServer[] = DEFAULT_ICE as RTCIceServer[];
  private track: MediaStreamTrack | null = null;
  private micPromise: Promise<MediaStreamTrack | null> | null = null;
  private active = false;
  private talking = false;
  private levelTimer = 0;
  /** Mikrofon izni reddedildi mi? (düğmede gösterilir) */
  micDenied = false;
  /** Birisi konuşmaya başladı/bıraktı (kendimiz dahil: sid = ""). */
  onTalk: (sid: string, on: boolean) => void = () => {};

  /**
   * @param send odaya mesaj gönderir
   * @param mySid kendi oturum kimliğimiz
   * @param output uzak sesleri bağlayacağımız ses düğümü (ses düzeyi ayarı için); yoksa doğrudan çalınır
   */
  constructor(private send: Send, private mySid: string, private output: () => { ctx: AudioContext; dest: AudioNode } | null, private mode: MicMode) {}

  setIce(servers: RTCIceServer[]): void {
    if (Array.isArray(servers) && servers.length) this.ice = servers;
  }

  /** Sesli konuşmaya katıl (dinleme). Açık mikrofonda mikrofon da istenir. */
  start(): void {
    if (this.active) return;
    this.active = true;
    this.send("voice", { on: true });
    if (this.mode === "open") void this.ensureMic().then(() => this.setTalking(true));
  }

  /** Ayrıl: tüm bağlantılar kapanır, mikrofon bırakılır. */
  stop(): void {
    if (!this.active) return;
    this.active = false;
    this.send("voice", { on: false });
    for (const sid of [...this.peers.keys()]) this.drop(sid);
    clearInterval(this.levelTimer);
    this.track?.stop();
    this.track = null;
    this.micPromise = null;
    this.talking = false;
  }

  get isActive(): boolean {
    return this.active;
  }

  get isTalking(): boolean {
    return this.talking;
  }

  /** Sunucu: sesli konuşmadaki diğerleri (katıldığımızda). */
  onList(list: string[]): void {
    for (const sid of list) if (sid !== this.mySid) this.connect(sid);
  }

  /** Sunucu: biri katıldı/ayrıldı. */
  onVoice(sid: string, on: boolean): void {
    if (!this.active || sid === this.mySid) return;
    if (on) this.connect(sid);
    else { this.drop(sid); this.onTalk(sid, false); }
  }

  /** Sunucu: bir eşten bağlantı mesajı. */
  async onRtc(from: string, d: { desc?: RTCSessionDescriptionInit; ice?: RTCIceCandidateInit }): Promise<void> {
    if (!this.active) return;
    const peer = this.peers.get(from) ?? this.connect(from);
    const pc = peer.pc;
    try {
      if (d.desc) {
        const collision = d.desc.type === "offer" && (peer.makingOffer || pc.signalingState !== "stable");
        peer.ignoreOffer = !peer.polite && collision;
        if (peer.ignoreOffer) return;
        await pc.setRemoteDescription(d.desc);
        if (d.desc.type === "offer") {
          // Cevap veren taraf: teklifle gelen ses kanalını çift yönlü yap, mikrofonu bağla
          const tr = pc.getTransceivers()[0];
          if (tr && !peer.sender) {
            tr.direction = "sendrecv";
            peer.sender = tr.sender;
            if (this.track) await tr.sender.replaceTrack(this.track);
          }
          await pc.setLocalDescription();
          this.send("rtc", { to: from, d: { desc: pc.localDescription?.toJSON() } });
        }
      } else if (d.ice) {
        try { await pc.addIceCandidate(d.ice); } catch (e) { if (!peer.ignoreOffer) console.warn("ses: aday eklenemedi", e); }
      }
    } catch (e) {
      console.warn("ses: bağlantı mesajı işlenemedi", e);
    }
  }

  /** Bas-konuş: düğmeye basılınca true, bırakılınca false. */
  async setTalking(on: boolean): Promise<void> {
    if (!this.active) return;
    if (on && !this.track) await this.ensureMic();
    if (!this.track) { on = false; }
    if (this.track) this.track.enabled = on;
    if (this.mode === "open") {
      // Açık mikrofonda "konuşuyor" göstergesini ses düzeyi belirler
      this.talking = false;
      return;
    }
    if (on === this.talking) return;
    this.talking = on;
    this.send("talk", { on });
    this.onTalk("", on);
  }

  /** Açık mikrofonda susturma (dokun aç/kapa). */
  toggleMute(): boolean {
    if (!this.track) { void this.ensureMic(); return true; }
    this.track.enabled = !this.track.enabled;
    if (!this.track.enabled && this.talking) { this.talking = false; this.send("talk", { on: false }); this.onTalk("", false); }
    return this.track.enabled;
  }

  get micOn(): boolean {
    return !!this.track && this.track.enabled;
  }

  /** Mikrofonu bir kez iste; tüm bağlantılara ekle. */
  private ensureMic(): Promise<MediaStreamTrack | null> {
    if (this.micPromise) return this.micPromise;
    this.micPromise = (async () => {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
        const track = stream.getAudioTracks()[0] ?? null;
        if (!track || !this.active) { track?.stop(); return null; }
        track.enabled = false;
        this.track = track;
        for (const p of this.peers.values()) void p.sender?.replaceTrack(track);
        if (this.mode === "open") this.watchLevel(stream);
        return track;
      } catch (e) {
        console.warn("ses: mikrofon izni yok", e);
        this.micDenied = true;
        return null;
      }
    })();
    return this.micPromise;
  }

  /** Açık mikrofon: ses düzeyinden "konuşuyor" göstergesi (0.2 sn'de bir). */
  private watchLevel(stream: MediaStream): void {
    const out = this.output();
    if (!out) return;
    const an = out.ctx.createAnalyser();
    an.fftSize = 512;
    out.ctx.createMediaStreamSource(stream).connect(an);
    const buf = new Float32Array(an.fftSize);
    let quiet = 0;
    this.levelTimer = window.setInterval(() => {
      an.getFloatTimeDomainData(buf);
      let sum = 0;
      for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i];
      const loud = Math.sqrt(sum / buf.length) > 0.02 && this.micOn;
      quiet = loud ? 0 : quiet + 1;
      const on = loud || (this.talking && quiet < 4); // kısa duraklamalarda gösterge sönmesin
      if (on !== this.talking) {
        this.talking = on;
        this.send("talk", { on });
        this.onTalk("", on);
      }
    }, 200);
  }

  /** Bir eşle bağlantı kur (varsa olanı döndür). */
  private connect(sid: string): Peer {
    const old = this.peers.get(sid);
    if (old) return old;
    const pc = new RTCPeerConnection({ iceServers: this.ice });
    // Kimliği küçük olan başlatır: kanalı ekler (bu, teklifi tetikler)
    let sender: RTCRtpSender | null = null;
    if (this.mySid < sid) {
      const tr = pc.addTransceiver("audio", { direction: "sendrecv" });
      if (this.track) void tr.sender.replaceTrack(this.track);
      sender = tr.sender;
    }
    const audio = document.createElement("audio");
    audio.autoplay = true;
    audio.setAttribute("playsinline", "");
    const peer: Peer = { pc, sender, audio, node: null, polite: this.mySid > sid, makingOffer: false, ignoreOffer: false };
    this.peers.set(sid, peer);

    pc.onnegotiationneeded = async () => {
      try {
        peer.makingOffer = true;
        await pc.setLocalDescription();
        this.send("rtc", { to: sid, d: { desc: pc.localDescription?.toJSON() } });
      } catch (e) {
        console.warn("ses: teklif yapılamadı", e);
      } finally {
        peer.makingOffer = false;
      }
    };
    pc.onicecandidate = (e) => { if (e.candidate) this.send("rtc", { to: sid, d: { ice: e.candidate.toJSON() } }); };
    pc.ontrack = (e) => {
      const stream = e.streams[0] ?? new MediaStream([e.track]);
      audio.srcObject = stream;
      const out = this.output();
      if (out) {
        // Ses düzeyi ayarı için WebAudio'dan geçir. (Chrome uzak sesi ancak bir
        // öğeye bağlıyken verir: öğe sessiz çalar, ses WebAudio'dan duyulur.)
        audio.muted = true;
        peer.node = out.ctx.createMediaStreamSource(stream);
        peer.node.connect(out.dest);
      }
      void audio.play().catch(() => {});
    };
    pc.onconnectionstatechange = () => {
      if (pc.connectionState === "failed") pc.restartIce();
    };
    return peer;
  }

  private drop(sid: string): void {
    const p = this.peers.get(sid);
    if (!p) return;
    p.node?.disconnect();
    p.audio.srcObject = null;
    p.pc.close();
    this.peers.delete(sid);
  }

  /** Test/teşhis: eşlerin bağlantı durumu. */
  states(): Record<string, string> {
    const o: Record<string, string> = {};
    for (const [sid, p] of this.peers) o[sid] = p.pc.connectionState;
    return o;
  }
}

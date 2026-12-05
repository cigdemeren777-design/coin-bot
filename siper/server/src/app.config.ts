/**
 * Sunucu yapılandırması: odalar, sağlık kontrolü ve (varsa) istemci dosyaları.
 */
import { modeMaxPlayers } from "@siper/shared/modes";
import fs from "node:fs";
import { PROTOCOL } from "@siper/shared/version";
import path from "node:path";
import { fileURLToPath } from "node:url";
import express from "express";
import { defineRoom, defineServer, matchMaker } from "colyseus";
import { MatchRoom, ROOM_PRIVATE, ROOM_PUBLIC, type MatchMetadata } from "./rooms/MatchRoom.ts";
import { MAX_PLAYERS, normalizeCode, PUBLIC_SERVERS, type ServerListEntry } from "@siper/shared/servers";

const here = path.dirname(fileURLToPath(import.meta.url));

/** Derlenmiş istemci (client/dist) bulunursa sunucu onu da yayınlar: tek adresten oynanabilir. */
function findClientDist(): string | undefined {
  const candidates = [
    process.env.CLIENT_DIST,
    path.resolve(here, "../../client/dist"),
    path.resolve(here, "../client/dist"),
  ].filter(Boolean) as string[];
  return candidates.find((p) => fs.existsSync(path.join(p, "index.html")));
}

const startedAt = Date.now();

const server = defineServer({
  rooms: {
    // Açık sunucular: aynı serverId ile gelenler aynı odaya düşer (10 sabit sunucu).
    [ROOM_PUBLIC]: defineRoom(MatchRoom).filterBy(["serverId"]),
    // Özel odalar: kodla bulunur (GET /api/private/:code → oda kimliği).
    [ROOM_PRIVATE]: defineRoom(MatchRoom),
  },

  express: (app) => {
    // Sağlık kontrolü: barındırma servisi ve "sunucu uyanıyor" ekranı kullanır.
    app.get("/health", async (_req, res) => {
      res.set("Access-Control-Allow-Origin", "*");
      res.set("Cache-Control", "no-store");
      let rooms = 0, players = 0;
      try {
        const list = [...await matchMaker.query({ name: ROOM_PUBLIC }), ...await matchMaker.query({ name: ROOM_PRIVATE })];
        rooms = list.length;
        players = list.reduce((n, r) => n + r.clients, 0);
      } catch { /* boş */ }
      res.json({ ok: true, protocol: PROTOCOL, rooms, players, uptime: Math.round((Date.now() - startedAt) / 1000) });
    });

    // Sunucu listesi: her zaman 10 satır; çalışan odaların oyuncu sayısı eklenir.
    app.get("/api/servers", async (_req, res) => {
      res.set("Access-Control-Allow-Origin", "*");
      res.set("Cache-Control", "no-store");
      const running = await matchMaker.query({ name: ROOM_PUBLIC });
      const list: ServerListEntry[] = PUBLIC_SERVERS.map((s) => {
        const r = running.find((x) => (x.metadata as MatchMetadata | undefined)?.serverId === s.id);
        return { id: s.id, name: s.name, map: s.map, mode: s.mode, weather: s.weather, players: r?.clients ?? 0, max: modeMaxPlayers(s.mode, MAX_PLAYERS) };
      });
      res.json(list);
    });

    // Özel oda kodu → oda kimliği (istemci sonra joinById ile girer).
    app.get("/api/private/:code", async (req, res) => {
      res.set("Access-Control-Allow-Origin", "*");
      res.set("Cache-Control", "no-store");
      const code = normalizeCode(req.params.code);
      if (!code) { res.status(400).json({ error: "bad_code" }); return; }
      const rooms = await matchMaker.query({ name: ROOM_PRIVATE });
      const r = rooms.find((x) => (x.metadata as MatchMetadata | undefined)?.code === code);
      if (!r) { res.status(404).json({ error: "not_found" }); return; }
      const max = r.maxClients || MAX_PLAYERS;
      if (r.clients >= max) { res.status(409).json({ error: "full" }); return; }
      const meta = r.metadata as MatchMetadata | undefined;
      res.json({ roomId: r.roomId, players: r.clients, max, map: meta?.map ?? "depo", locked: meta?.locked === true });
    });

    const dist = findClientDist();
    if (dist) {
      console.log("İstemci dosyaları yayınlanıyor:", dist);
      app.use(express.static(dist, { index: "index.html", maxAge: "1h" }));
    }
  },
});

export default server;

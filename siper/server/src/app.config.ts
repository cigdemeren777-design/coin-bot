/**
 * Sunucu yapılandırması: odalar, sağlık kontrolü ve (varsa) istemci dosyaları.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import express from "express";
import { defineRoom, defineServer, matchMaker } from "colyseus";
import { MatchRoom } from "./rooms/MatchRoom.ts";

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
    // Aynı serverId ile gelenler aynı odaya düşer (sunucu listesi, Aşama 3).
    match: defineRoom(MatchRoom).filterBy(["serverId"]),
  },

  express: (app) => {
    // Sağlık kontrolü: barındırma servisi ve "sunucu uyanıyor" ekranı kullanır.
    app.get("/health", async (_req, res) => {
      res.set("Access-Control-Allow-Origin", "*");
      res.set("Cache-Control", "no-store");
      let rooms = 0, players = 0;
      try {
        const list = await matchMaker.query({ name: "match" });
        rooms = list.length;
        players = list.reduce((n, r) => n + r.clients, 0);
      } catch { /* boş */ }
      res.json({ ok: true, rooms, players, uptime: Math.round((Date.now() - startedAt) / 1000) });
    });

    const dist = findClientDist();
    if (dist) {
      console.log("İstemci dosyaları yayınlanıyor:", dist);
      app.use(express.static(dist, { index: "index.html", maxAge: "1h" }));
    }
  },
});

export default server;

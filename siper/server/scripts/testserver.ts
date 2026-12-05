/**
 * YALNIZ TEST İÇİN: sunucuyu bu süreçte başlatır ve odaları dışarıdan yönetmek için
 * yerel bir kontrol adresi açar (ör. bomba modunda oyuncuyu noktaya taşımak).
 * Canlı sunucuda kullanılmaz (giriş noktası src/index.ts'dir).
 *
 * Kullanım: PORT=2567 npx tsx scripts/testserver.ts
 *   POST http://localhost:2599/eval  gövde: JS kodu (room = ilk oda, rooms = hepsi) → JSON sonuç
 */
import { createServer } from "node:http";
import { listen } from "@colyseus/tools";
import { matchMaker } from "colyseus";
import app from "../src/app.config.ts";

await listen(app, Number(process.env.PORT ?? 2567));

createServer((req, res) => {
  let body = "";
  req.on("data", (c) => { body += c; });
  req.on("end", async () => {
    try {
      const list = await matchMaker.query({});
      const rooms = list.map((r) => matchMaker.getLocalRoomById(r.roomId)).filter(Boolean);
      const fn = new Function("room", "rooms", `return (async () => { ${body} })();`);
      const out = await fn(rooms[0], rooms);
      res.end(JSON.stringify(out ?? null));
    } catch (e) {
      res.statusCode = 500;
      res.end(String(e));
    }
  });
}).listen(2599, "127.0.0.1");
console.log("test kontrol adresi: http://127.0.0.1:2599/eval");

/**
 * Sunucu giriş noktası. PORT ortam değişkenini dinler (yoksa 2567).
 */
import { listen } from "@colyseus/tools";
import app from "./app.config.ts";

listen(app);

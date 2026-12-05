/**
 * HAVA DURUMU: açık, yağmur, kum fırtınası.
 *
 * Yalnızca görüntü ve sesi değiştirir (görüş mesafesi kısalır), oyun
 * kurallarını değiştirmez. Özel odada oda kuran seçer; açık sunucularda
 * sunucu tanımında yazar.
 */
export const WEATHER_CLEAR = 0;
export const WEATHER_RAIN = 1;
export const WEATHER_SAND = 2;
export const WEATHERS = [WEATHER_CLEAR, WEATHER_RAIN, WEATHER_SAND] as const;
export type Weather = (typeof WEATHERS)[number];

export function validWeather(v: unknown): Weather {
  return v === WEATHER_RAIN || v === WEATHER_SAND ? v : WEATHER_CLEAR;
}

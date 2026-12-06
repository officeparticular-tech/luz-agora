"""Guarda a previsão de radiação da Open-Meteo em solar.json (cópia de reserva da app).

A app pede a previsão diretamente à Open-Meteo com a orientação configurada;
este ficheiro só é usado se esse pedido falhar.
Coordenadas aproximadas (~1 km) de São João dos Montes.
"""
import json
import sys
import urllib.request

URL = ("https://api.open-meteo.com/v1/forecast?latitude=38.95&longitude=-9.04"
       "&minutely_15=global_tilted_irradiance,direct_normal_irradiance,shortwave_radiation,temperature_2m"
       "&daily=sunshine_duration,sunrise,sunset"
       "&tilt=10&azimuth=25&past_days=1&forecast_days=3"
       "&timeformat=unixtime&timezone=GMT")


def main(path="solar.json"):
    try:
        req = urllib.request.Request(URL, headers={"User-Agent": "luz-agora/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            j = json.loads(r.read())
        m = j["minutely_15"]
        out = {"tilt": 10, "azimuth": 25, "minutely_15": {
            "time": m["time"],
            "global_tilted_irradiance": m["global_tilted_irradiance"],
            "direct_normal_irradiance": m["direct_normal_irradiance"],
            "shortwave_radiation": m["shortwave_radiation"],
            "temperature_2m": m["temperature_2m"]}, "daily": j.get("daily")}
    except Exception as e:
        print("Open-Meteo falhou:", e)
        return 0
    with open(path, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print("Gravados", len(out["minutely_15"]["time"]), "valores solares")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))

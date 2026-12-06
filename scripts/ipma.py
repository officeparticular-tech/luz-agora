"""Confirmação do sol com o IPMA: previsão diária e radiação medida.

- Previsão diária para Lisboa (globalIdLocal 1110600, a ~22 km).
- Radiação observada na estação IPMA mais próxima com piranómetro.
Grava ipma.json para a app.
"""
import json
import math
import sys
import time
import urllib.request
from datetime import datetime, timezone

LAT, LON = 38.95, -9.04
BASE = "https://api.ipma.pt/open-data"


def get(path):
    req = urllib.request.Request(BASE + path, headers={"User-Agent": "luz-agora/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def dist(la, lo):
    x = math.radians(lo - LON) * math.cos(math.radians((la + LAT) / 2))
    y = math.radians(la - LAT)
    return 6371 * math.hypot(x, y)


def main(path="ipma.json"):
    out = {"updated": int(time.time())}
    try:
        types = {t["idWeatherType"]: t["descWeatherTypePT"] for t in get("/weather-type-classe.json")["data"]}
        fc = get("/forecast/meteorology/cities/daily/1110600.json")["data"]
        out["forecast"] = [{
            "date": d["forecastDate"], "type": d["idWeatherType"],
            "desc": types.get(d["idWeatherType"], ""),
            "rain": float(d.get("precipitaProb") or 0),
            "tmin": float(d["tMin"]), "tmax": float(d["tMax"])} for d in fc]
        print("Previsão IPMA ok", len(fc))
    except Exception as e:
        print("Previsão IPMA falhou:", e)

    try:
        st = get("/observation/meteorology/stations/stations.json")
        names = {}
        for f in st:
            p = f["properties"]
            lo, la = f["geometry"]["coordinates"][:2]
            names[str(p["idEstacao"])] = (p["localEstacao"], dist(la, lo))
        obs = get("/observation/meteorology/stations/observations.json")
        # escolher a estação mais próxima (até 45 km) com radiação válida nas últimas horas
        best = None
        for sid, (name, km) in sorted(names.items(), key=lambda kv: kv[1][1]):
            if km > 45:
                break
            series = []
            for ts, rows in obs.items():
                r = (rows or {}).get(sid) or {}
                rad = r.get("radiacao")
                if rad is not None and rad >= 0:
                    t = int(datetime.strptime(ts, "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc).timestamp())
                    series.append([t, round(rad / 3.6, 1)])  # kJ/m² na hora -> W/m² médio
            if series:
                best = {"id": sid, "name": name, "km": round(km, 1), "rad": sorted(series)}
                break
        if best:
            out["obs"] = best
            print("Radiação observada:", best["name"], best["km"], "km,", len(best["rad"]), "horas")
    except Exception as e:
        print("Observações IPMA falharam:", e)

    if len(out) == 1:
        return 0
    with open(path, "w") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))

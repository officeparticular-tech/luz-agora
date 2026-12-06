"""Acerta o modelo solar com a produção mensal real (SolaX, 2026).

Usa o histórico meteorológico da Open-Meteo para calcular a produção que o
modelo daria em cada mês, com várias alturas de sombra a sul (árvores), e
escolhe a altura e o fator de acerto que melhor batem com os valores reais.
Resultado em calib.json.
"""
import json
import math
import sys
import urllib.request
from datetime import datetime, timezone

LAT, LON = 38.95, -9.04
TILT, AZ = 10, 25          # graus; AZ: 0 = sul, + para oeste
KWP, LOSS, INV = 3.24, 0.14, 3.0
# kWh por mês, lidos do gráfico SolaX de 2026 (jan–nov)
REAL = {1: 95, 2: 175, 3: 418, 4: 425, 5: 535, 6: 560,
        7: 565, 8: 485, 9: 415, 10: 290, 11: 130}


def sunpos(ts, lat=LAT, lon=LON):
    d = datetime.fromtimestamp(ts, timezone.utc)
    doy = d.timetuple().tm_yday
    hr = d.hour + d.minute / 60
    g = 2 * math.pi / 365 * (doy - 1 + (hr - 12) / 24)
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                    - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g)
            - 0.006758 * math.cos(2 * g) + 0.000907 * math.sin(2 * g)
            - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    tst = hr * 60 + eqt + 4 * lon
    ha = math.radians(tst / 4 - 180)
    la = math.radians(lat)
    cz = math.sin(la) * math.sin(decl) + math.cos(la) * math.cos(decl) * math.cos(ha)
    cz = max(-1, min(1, cz))
    zen = math.acos(cz)
    az = math.degrees(math.atan2(math.sin(ha), math.cos(ha) * math.sin(la) - math.tan(decl) * math.cos(la))) + 180
    return 90 - math.degrees(zen), az  # elevação, azimute a partir do norte


def cos_inc(el, az):
    zen = math.radians(90 - el)
    b = math.radians(TILT)
    gs = math.radians(az - 180 - AZ)
    return math.cos(zen) * math.cos(b) + math.sin(zen) * math.sin(b) * math.cos(gs)


def power(gti, dni, ta, el, az, horizon):
    if not gti or gti <= 0:
        return 0.0
    if el < horizon and 90 <= az <= 270 and dni:
        beam = dni * max(0.0, cos_inc(el, az))
        gti = max(0.0, gti - beam)
    tc = (ta if ta is not None else 15) + gti / 800 * 25
    p = gti / 1000 * KWP * (1 - LOSS) * (1 - 0.004 * (tc - 25))
    return max(0.0, min(p, INV))


def main(path="calib.json"):
    url = ("https://archive-api.open-meteo.com/v1/archive"
           f"?latitude={LAT}&longitude={LON}&start_date=2026-01-01&end_date=2026-11-30"
           "&hourly=global_tilted_irradiance,direct_normal_irradiance,temperature_2m"
           f"&tilt={TILT}&azimuth={AZ}&timezone=GMT&timeformat=unixtime")
    req = urllib.request.Request(url, headers={"User-Agent": "luz-agora/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        h = json.loads(r.read())["hourly"]
    rows = []
    for t, g, dn, ta in zip(h["time"], h["global_tilted_irradiance"],
                            h["direct_normal_irradiance"], h["temperature_2m"]):
        el, az = sunpos(t - 1800)  # valores médios da hora anterior
        rows.append((datetime.fromtimestamp(t - 1800, timezone.utc).month, g, dn, ta, el, az))

    results = []
    for H in [x * 2.5 for x in range(0, 21)]:
        model = {m: 0.0 for m in REAL}
        for m, g, dn, ta, el, az in rows:
            if m in model:
                model[m] += power(g, dn, ta, el, az, H)
        logs = [math.log(REAL[m] / model[m]) for m in REAL if model[m] > 0]
        cal = math.exp(sum(logs) / len(logs))
        err = math.sqrt(sum((l - math.log(cal)) ** 2 for l in logs) / len(logs))
        results.append({"horizon": H, "cal": round(cal, 3), "rms_log": round(err, 4),
                        "model": {m: round(v, 1) for m, v in model.items()}})
    best = min(results, key=lambda r: r["rms_log"])
    out = {"best": best, "real": REAL, "all": results}
    with open(path, "w") as f:
        json.dump(out, f, indent=1)
    print("Melhor: sombra até", best["horizon"], "graus, fator", best["cal"], "erro", best["rms_log"])
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))

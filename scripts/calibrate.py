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
# dias com curva conhecida (dezembro 2026, céu quase limpo): sombra opaca entre ~150° e ~202° de azimute
DIAS = {"2026-12-11": 2.60, "2026-12-12": 2.80, "2026-12-13": 2.40}
A1, A2 = 145, 202
# novembro 2026, kWh por dia (gráfico SolaX; soma 129,4)
NOV = [7.3, 7.3, 6.9, 7.1, 6.0, 3.2, 4.6, 2.1, 4.1, 1.7, 0.3, 4.5, 9.2, 4.7, 4.0,
       2.5, 4.2, 2.1, 4.0, 7.4, 0.2, 3.6, 7.8, 3.9, 3.4, 3.1, 3.9, 3.7, 3.3, 3.3]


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


def power(gti, dni, ta, el, az, horizon, tau=0.0, ha=None, taua=0.0):
    """Sombra em duas zonas: A (obstáculo opaco entre A1 e A2 de azimute, até ha graus)
    e B (resto do lado sul, até horizon graus, deixa passar tau do sol direto)."""
    if not gti or gti <= 0:
        return 0.0
    if dni and 90 <= az <= 270:
        t = 1.0
        if ha is not None and A1 <= az <= A2 and el < ha:
            t = taua
        elif el < horizon:
            t = tau
        if t < 1:
            beam = dni * max(0.0, cos_inc(el, az))
            gti = max(0.0, gti - beam * (1 - t))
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
        dt = datetime.fromtimestamp(t - 1800, timezone.utc)
        rows.append((dt.month, dt.day, g, dn, ta, el, az))

    # dias recentes (previsão/análise da Open-Meteo dos últimos dias)
    url2 = ("https://api.open-meteo.com/v1/forecast"
            f"?latitude={LAT}&longitude={LON}&past_days=7&forecast_days=1"
            "&hourly=global_tilted_irradiance,direct_normal_irradiance,temperature_2m"
            f"&tilt={TILT}&azimuth={AZ}&timezone=GMT&timeformat=unixtime")
    req = urllib.request.Request(url2, headers={"User-Agent": "luz-agora/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        h2 = json.loads(r.read())["hourly"]
    recent = []
    for t, g, dn, ta in zip(h2["time"], h2["global_tilted_irradiance"],
                            h2["direct_normal_irradiance"], h2["temperature_2m"]):
        dt = datetime.fromtimestamp(t - 1800, timezone.utc)
        if dt.strftime("%Y-%m-%d") in DIAS:
            el, az = sunpos(t - 1800)
            recent.append((dt.strftime("%Y-%m-%d"), g, dn, ta, el, az))

    results = []
    for HA in (28, 30, 32, 34, 38):
        for TA in (0.0, 0.1, 0.2):
            for H in (25, 30, 35, 40, 45):
                for tau in (0.1, 0.2, 0.3, 0.4, 0.5):
                    model = {m: 0.0 for m in REAL}
                    nov = [0.0] * 30
                    for m, dd, g, dn, ta, el, az in rows:
                        if m in model:
                            p = power(g, dn, ta, el, az, H, tau, HA, TA)
                            model[m] += p
                            if m == 11:
                                nov[dd - 1] += p
                    days = {k: 0.0 for k in DIAS}
                    for k, g, dn, ta, el, az in recent:
                        days[k] += power(g, dn, ta, el, az, H, tau, HA, TA)
                    logs = [math.log(REAL[m] / model[m]) for m in REAL if model[m] > 0]
                    cal = math.exp(sum(logs) / len(logs))
                    e_m = math.sqrt(sum((l - math.log(cal)) ** 2 for l in logs) / len(logs))
                    e_d = math.sqrt(sum((a - cal * b) ** 2 for a, b in zip(NOV, nov)) / 30) / (sum(NOV) / 30)
                    e_r = math.sqrt(sum(((cal * days[k]) / DIAS[k] - 1) ** 2 for k in DIAS) / len(DIAS)) if all(days.values()) else 9
                    results.append({"ha": HA, "taua": TA, "horizon": H, "tau": tau, "cal": round(cal, 3),
                                    "err_month": round(e_m, 4), "err_nov_daily": round(e_d, 4), "err_dez": round(e_r, 4),
                                    "score": round(e_m + 0.5 * e_d + e_r, 4),
                                    "model": {m: round(v * cal, 1) for m, v in model.items()},
                                    "dez": {k: round(v * cal, 2) for k, v in days.items()}})
    best = min(results, key=lambda r: r["score"])
    out = {"best": best, "real": REAL, "dias": DIAS, "a1": A1, "a2": A2,
           "top": sorted(({k: r[k] for k in ("ha", "taua", "horizon", "tau", "cal", "err_month", "err_nov_daily", "err_dez", "score", "dez")} for r in results), key=lambda r: r["score"])[:15]}
    with open(path, "w") as f:
        json.dump(out, f, indent=1)
    print("Melhor:", {k: best[k] for k in ("ha", "taua", "horizon", "tau", "cal", "err_month", "err_nov_daily", "err_dez", "dez")})
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))

"""Descarrega os preços marginais OMIE (Portugal) e grava precos.json.

Fonte principal: ficheiros marginalpdbcpt_AAAAMMDD.1 do OMIE.
Os períodos OMIE contam a partir da meia-noite de Madrid (CET/CEST).
Reserva: API do Energy-Charts (zona PT).
"""
import json
import sys
import time
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

MAD = ZoneInfo("Europe/Madrid")
UA = {"User-Agent": "luz-agora/1.0 (uso pessoal)"}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("latin-1")


def parse_omie(text, day):
    """Devolve lista de (unix_seconds, €/MWh) para um dia OMIE."""
    rows = []
    for line in text.splitlines():
        f = [x.strip() for x in line.split(";")]
        if len(f) < 5 or not f[0].isdigit() or len(f[0]) != 4:
            continue
        try:
            per = int(f[3])
            price = float(f[4].replace(",", "."))
        except ValueError:
            continue
        rows.append((per, price))
    if not rows:
        return []
    n = max(p for p, _ in rows)
    # 24/23/25 períodos = horário; 96/92/100 = quarto de hora
    dur = 3600 if n <= 25 else 900
    start = int(datetime(day.year, day.month, day.day, tzinfo=MAD).timestamp())
    return [(start + (p - 1) * dur, v) for p, v in sorted(rows)]


def from_omie(days):
    out = {}
    for d in days:
        name = f"marginalpdbcpt_{d:%Y%m%d}.1"
        url = f"https://www.omie.es/pt/file-download?parents=marginalpdbcpt&filename={name}"
        try:
            for t, v in parse_omie(get(url), d):
                out[t] = v
            print("OMIE ok", name)
        except Exception as e:  # dia ainda não publicado, etc.
            print("OMIE falhou", name, e)
    return out


def from_energy_charts(days):
    url = (f"https://api.energy-charts.info/price?bzn=PT"
           f"&start={days[0]:%Y-%m-%d}&end={days[-1]:%Y-%m-%d}")
    try:
        j = json.loads(get(url))
        print("energy-charts ok")
        return {t: v for t, v in zip(j["unix_seconds"], j["price"]) if v is not None}
    except Exception as e:
        print("energy-charts falhou", e)
        return {}


def main(path="precos.json"):
    today = datetime.now(MAD).date()
    days = [today + timedelta(days=k) for k in (-1, 0, 1)]
    data, source = from_omie(days), "omie.es"
    if not any(datetime.fromtimestamp(t, MAD).date() == today for t in data):
        data, source = from_energy_charts(days), "energy-charts.info"
    if not data:
        print("Sem dados; mantém o ficheiro anterior.")
        return 0
    ts = sorted(data)
    new = {"source": source, "unix_seconds": ts, "price": [data[t] for t in ts]}
    try:
        with open(path) as f:
            old = json.load(f)
        if {k: old.get(k) for k in new} == new:
            print("Sem alterações.")
            return 0
    except Exception:
        pass
    new["updated"] = int(time.time())
    with open(path, "w") as f:
        json.dump(new, f, separators=(",", ":"))
    print("Gravados", len(ts), "preços de", source)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))

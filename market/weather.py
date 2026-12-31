"""Daily max temperature and rain at the store -> data/weather.json.
Source: NASA POWER (free, public, no key, commercial use allowed). Publishes a few days late."""
import json, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAT, LON = 18.4866, -69.857  # Santo Domingo Este


def main():
    data = json.loads((ROOT / 'data' / 'analytics.json').read_text(encoding='utf-8'))
    start, end = data['coverage']['first'][:10].replace('-', ''), data['cutoff'][:10].replace('-', '')
    url = ('https://power.larc.nasa.gov/api/temporal/daily/point?parameters=T2M_MAX,PRECTOTCORR&community=AG'
           '&latitude=%s&longitude=%s&start=%s&end=%s&format=JSON' % (LAT, LON, start, end))
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'weather-check'}), timeout=120) as res:
        values = json.load(res)['properties']['parameter']
    days = {}
    for key, high in values['T2M_MAX'].items():
        if high > -100:  # -999 means not published yet
            rain = values['PRECTOTCORR'].get(key, -999)
            days['%s-%s-%s' % (key[:4], key[4:6], key[6:])] = [round(high, 1), round(rain, 1) if rain >= 0 else None]
    if not days:
        raise SystemExit('NASA POWER no devolvió datos')
    (ROOT / 'data' / 'weather.json').write_text(json.dumps({'source': 'NASA POWER', 'lat': LAT, 'lon': LON, 'days': days}, separators=(',', ':')), encoding='utf-8')
    temps = sorted(v[0] for v in days.values())
    print(len(days), 'días; temperatura máxima entre', temps[0], 'y', temps[-1], '; último', max(days))


if __name__ == '__main__':
    main()

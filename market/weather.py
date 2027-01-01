"""Daily max temperature and rain at the store -> data/weather.json.
Source: NASA POWER (free, public, no key, commercial use allowed). Publishes a few days late."""
import json, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAT, LON = 18.4866, -69.857  # Santo Domingo Este


def hourly(first_year, end):
    """Temperature of each hour (local solar time, minutes away from the store clock), one year per request."""
    out = {}
    for year in range(first_year, int(end[:4]) + 1):
        url = ('https://power.larc.nasa.gov/api/temporal/hourly/point?parameters=T2M&community=AG&time-standard=LST'
               '&latitude=%s&longitude=%s&start=%d0101&end=%s&format=JSON' % (LAT, LON, year, min(end, '%d1231' % year)))
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'weather-check'}), timeout=180) as res:
            values = json.load(res)['properties']['parameter']['T2M']
        for key, value in values.items():
            day = '%s-%s-%s' % (key[:4], key[4:6], key[6:8])
            out.setdefault(day, [None] * 24)[int(key[8:10])] = round(value, 1) if value > -100 else None
    return {day: temps for day, temps in out.items() if any(t is not None for t in temps)}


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
    result = {'source': 'NASA POWER', 'lat': LAT, 'lon': LON, 'days': days}
    out = ROOT / 'data' / 'weather.json'
    try:  # the last three calendar years are enough for the hour-by-hour grid
        result['hours'] = hourly(int(end[:4]) - 2, end)
    except (OSError, KeyError, ValueError) as error:
        print('temperatura por hora no disponible:', error)
        if out.exists():
            result['hours'] = json.loads(out.read_text(encoding='utf-8')).get('hours', {})
    out.write_text(json.dumps(result, separators=(',', ':')), encoding='utf-8')
    temps = sorted(v[0] for v in days.values())
    print(len(days), 'días; temperatura máxima entre', temps[0], 'y', temps[-1], '; último', max(days))


if __name__ == '__main__':
    main()

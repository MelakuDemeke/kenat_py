"""
Generates reference-data.json: expected values shared by every Kenat port's tests
(TypeScript, Python, Dart, PHP, Java).

Nothing here calls Kenat. Every value comes from an independent source:

* Ethiopian <-> Gregorian: the Julian Day Number formula with the Amete Mihret
  epoch (JDN 1724221 = Meskerem 1, year 1).
* Fasika: Meeus' Julian computus (the Orthodox Easter rule), shifted to the
  Gregorian calendar. Other movable feasts are fixed offsets from Fasika.
* Fixed holidays: Genna is 7 January (Julian 25 December); Timket is Tir 11;
  Meskel is Meskerem 17; Adwa, Labour Day and Patriots' Day are 2 March, 1 May
  and 5 May; Downfall of the Derg is 28 May (public 1992-2024).
* Public holidays: Proclamation No. 1334/2024 (12 days off).
* Islamic holidays: dates Ethiopia observed (python-holidays' confirmed
  Ethiopian dates 2018-2025, cross-checked with published holiday lists).
* Ge'ez numerals and Ethiopian time: standard forms, written out by hand.
* Hijri dates: the Umm al-Qura calendar from the hijridate package
  (pip install hijridate), independent of Kenat's own embedded table.

Run:  python tools/generate_reference_data.py > reference-data.json
Then copy the file into each port (see the README next to it in each repo).
"""
import datetime
import json
import sys

EPOCH = 1724221


def eth_to_jdn(y, m, d):
    return EPOCH - 1 + 365 * (y - 1) + y // 4 + 30 * (m - 1) + d


def greg_to_jdn(date):
    return date.toordinal() + 1721425


def jdn_to_greg(jdn):
    return datetime.date.fromordinal(jdn - 1721425)


def greg_to_eth(date):
    """Inverse of eth_to_jdn by search from an estimate (no shared code with Kenat)."""
    jdn = greg_to_jdn(date)
    year = (4 * (jdn - EPOCH) + 1463) // 1461
    while eth_to_jdn(year + 1, 1, 1) <= jdn:
        year += 1
    while eth_to_jdn(year, 1, 1) > jdn:
        year -= 1
    days = jdn - eth_to_jdn(year, 1, 1)
    return [year, days // 30 + 1, days % 30 + 1]


def is_eth_leap(y):
    return y % 4 == 3


def orthodox_easter(year):
    a, b, c = year % 4, year % 7, year % 19
    d = (19 * c + 15) % 30
    e = (2 * a + 4 * b - d + 34) % 7
    month = (d + e + 114) // 31
    day = (d + e + 114) % 31 + 1
    return datetime.date(year, month, day) + datetime.timedelta(days=13)


def iso(date):
    return date.isoformat()


def conversions():
    out = []
    # A spread of days from 1800 to 2200 (every 97th day), plus edge cases.
    day, end = datetime.date(1800, 1, 1), datetime.date(2200, 12, 31)
    while day <= end:
        out.append({'gregorian': iso(day), 'ethiopian': greg_to_eth(day)})
        day += datetime.timedelta(days=97)
    edges = set()
    for y in range(1890, 2100):
        for m, d in ((1, 1), (13, 5)):
            edges.add(jdn_to_greg(eth_to_jdn(y, m, d)))
        if is_eth_leap(y):
            edges.add(jdn_to_greg(eth_to_jdn(y, 13, 6)))
    for gy in (1900, 2000, 2024, 2100):
        for m, d in ((2, 28), (3, 1)):
            edges.add(datetime.date(gy, m, d))
        if gy % 4 == 0 and (gy % 100 or gy % 400 == 0):
            edges.add(datetime.date(gy, 2, 29))
    for day in sorted(edges):
        out.append({'gregorian': iso(day), 'ethiopian': greg_to_eth(day)})
    return out


MOVABLE_OFFSETS = {
    'nineveh': -69, 'abiyTsome': -55, 'debreZeit': -28, 'hosanna': -7, 'siklet': -2,
    'fasika': 0, 'rikbeKahnat': 24, 'erget': 39, 'paraclete': 49, 'tsomeHawaryat': 50,
}


def movable_feasts():
    out = {}
    for gy in range(1901, 2100):
        fasika = orthodox_easter(gy)
        out[str(gy - 8)] = {k: iso(fasika + datetime.timedelta(days=o)) for k, o in MOVABLE_OFFSETS.items()}
    return out


def fixed_holidays():
    out = {}
    for ey in range(1990, 2031):
        start = jdn_to_greg(eth_to_jdn(ey, 1, 1))
        gy = start.year + 1
        days = {
            'enkutatash': start,
            'meskel': jdn_to_greg(eth_to_jdn(ey, 1, 17)),
            'gena': datetime.date(gy, 1, 7),
            'timket': jdn_to_greg(eth_to_jdn(ey, 5, 11)),
            'adwa': datetime.date(gy, 3, 2),
            'labour': datetime.date(gy, 5, 1),
            'patriots': datetime.date(gy, 5, 5),
        }
        if 1992 <= gy <= 2024:
            days['dergDownfall'] = datetime.date(gy, 5, 28)
        out[str(ey)] = {k: {'gregorian': iso(v), 'ethiopian': greg_to_eth(v)} for k, v in days.items()}
    return out


CONFIRMED_ISLAMIC = {
    'eidFitr': ['2018-06-15', '2019-06-04', '2020-05-24', '2021-05-13',
                '2022-05-02', '2023-04-21', '2024-04-10', '2025-03-30'],
    'eidAdha': ['2018-08-22', '2019-08-11', '2020-07-31', '2021-07-20',
                '2022-07-09', '2023-06-28', '2024-06-16', '2025-06-06'],
    'moulid': ['2018-11-21', '2019-11-10', '2020-10-29', '2021-10-18',
               '2022-10-08', '2023-09-27', '2024-09-15', '2025-09-05'],
}

PUBLIC_HOLIDAYS_2018 = sorted([
    'enkutatash', 'meskel', 'gena', 'timket', 'adwa', 'labour', 'patriots',
    'siklet', 'fasika', 'eidFitr', 'eidAdha', 'moulid',
])

GEEZ = [
    [1, '፩'], [9, '፱'], [10, '፲'], [11, '፲፩'], [19, '፲፱'], [20, '፳'], [99, '፺፱'],
    [100, '፻'], [101, '፻፩'], [110, '፻፲'], [123, '፻፳፫'], [200, '፪፻'], [999, '፱፻፺፱'],
    [1000, '፲፻'], [1001, '፲፻፩'], [2018, '፳፻፲፰'], [9999, '፺፱፻፺፱'],
    [10000, '፼'], [10001, '፼፩'], [12345, '፼፳፫፻፵፭'], [99999, '፱፼፺፱፻፺፱'],
    [100000, '፲፼'], [1000000, '፻፼'], [100000000, '፼፼'],
]

ETHIOPIAN_TIME = [
    # [gregorian hour, ethiopian hour, period]
    [0, 6, 'night'], [1, 7, 'night'], [5, 11, 'night'], [6, 12, 'day'], [7, 1, 'day'],
    [12, 6, 'day'], [17, 11, 'day'], [18, 12, 'night'], [19, 1, 'night'], [23, 5, 'night'],
]


def fasts():
    out = {}
    for gy in range(1901, 2100):
        ey = gy - 8
        fasika = orthodox_easter(gy)
        genna_day = 28 if is_eth_leap(ey - 1) else 29
        timket = jdn_to_greg(eth_to_jdn(ey, 5, 11))
        def span(first, last):
            return [iso(fasika + datetime.timedelta(days=first)), iso(fasika + datetime.timedelta(days=last))]
        entry = {
            'abiyTsome': span(-55, -1),
            # Great Lent's three parts: 8 + 40 + 7 days.
            'tsomeHirkal': span(-55, -48),
            'tsomeArba': span(-47, -8),
            'himamat': span(-7, -1),
            'nineveh': span(-69, -67),
            'tsomeNebiyat': [[ey, 3, 15], [ey, 4, genna_day - 1]],
            'tsomeHawaryatEnd': [ey, 11, 4],
            'filseta': [[ey, 12, 1], [ey, 12, 15]],
            'tsomeTsige': [[ey, 1, 26], [ey, 3, 6]],
            # Gahad: the eves of Timket and Genna, every year.
            'gahad': [ey, 5, 10],
            'gahadGenna': [ey, 4, genna_day - 1],
        }
        out[str(ey)] = entry
    return out


def hijri_dates():
    """Umm al-Qura dates from hijridate: a spread of days plus month starts."""
    from hijridate import Gregorian
    days = set()
    day = datetime.date(1924, 8, 1)
    while day <= datetime.date(2077, 10, 17):
        days.add(day)
        day += datetime.timedelta(days=53)
    for gy in range(2000, 2041):
        for gm in range(1, 13):
            days.add(datetime.date(gy, gm, 1))
    out = []
    for day in sorted(days):
        h = Gregorian(day.year, day.month, day.day).to_hijri()
        out.append({'gregorian': iso(day), 'hijri': [h.year, h.month, h.day]})
    return out


def ramadan_starts():
    """Gregorian date of 1 Ramadan (Umm al-Qura) for 1410-1499 AH."""
    from hijridate import Hijri
    out = {}
    for hy in range(1410, 1500):
        g = Hijri(hy, 9, 1).to_gregorian()
        out[str(hy)] = iso(datetime.date(g.year, g.month, g.day))
    return out


def main():
    data = {
        'description': 'Expected values shared by every Kenat port. Generated by '
                       'tools/generate_reference_data.py from independent sources; '
                       'do not edit by hand.',
        'conversions': conversions(),
        'movableFeasts': movable_feasts(),
        'fixedHolidays': fixed_holidays(),
        'publicHolidayKeys2018': PUBLIC_HOLIDAYS_2018,
        'memorialHolidayKeys': ['beherbehereseb', 'martyrsDay'],
        'confirmedIslamicHolidays': CONFIRMED_ISLAMIC,
        'fasts': fasts(),
        'geez': GEEZ,
        'hijri': hijri_dates(),
        'ramadanStarts': ramadan_starts(),
        'ethiopianTime': ETHIOPIAN_TIME,
    }
    json.dump(data, sys.stdout, ensure_ascii=False, separators=(',', ':'))
    sys.stdout.write('\n')


if __name__ == '__main__':
    main()

"""
Accuracy tests against independent algorithms and published real-world dates.

Every expectation in this file comes from a source that is independent of the
library's own code:

* An independent Ethiopian <-> Julian Day Number formula (Amete Mihret epoch,
  JDN 1724221) checks toEC/toGC on every day from 1900 to 2100.
* Meeus' Julian computus (the Orthodox Easter rule) checks Fasika for every
  year in the supported range.
* Published Ethiopian public-holiday dates (timeanddate.com, calendarific.com,
  holidaydb.com, UNECA's holiday list, Ethiopian News Agency reports) check
  fixed, movable and Islamic holidays for recent years.
"""
import datetime
import random

import pytest

from kenat import toEC, toGC, toGeez, toArabic, Time, getBahireHasab, get_holiday, get_holidays_for_year
from kenat.day_arithmetic import addDays, diffInDays
from kenat.fasting import get_fasting_period
from kenat.constants import FastingKeys
from kenat.utils import is_valid_ethiopian_date


# --------------------------------------------------------------------------
# Independent reference algorithms
# --------------------------------------------------------------------------

AMETE_MIHRET_EPOCH_JDN = 1724221  # JDN of Meskerem 1, year 1 (Amete Mihret)


def ethiopian_to_jdn(year, month, day):
    return AMETE_MIHRET_EPOCH_JDN - 1 + 365 * (year - 1) + year // 4 + 30 * (month - 1) + day


def gregorian_to_jdn(date):
    return date.toordinal() + 1721425


def orthodox_easter(year):
    """Meeus' Julian computus, converted to the Gregorian calendar (valid 1900-2099)."""
    a, b, c = year % 4, year % 7, year % 19
    d = (19 * c + 15) % 30
    e = (2 * a + 4 * b - d + 34) % 7
    month = (d + e + 114) // 31
    day = (d + e + 114) % 31 + 1
    julian = datetime.date(year, month, day)
    return julian + datetime.timedelta(days=13)


def _as_date(value):
    if isinstance(value, datetime.date):
        return value
    return datetime.date(value['year'], value['month'], value['day'])


def _eth(value):
    return (value['year'], value['month'], value['day'])


# --------------------------------------------------------------------------
# Conversions
# --------------------------------------------------------------------------

class TestConversionsAgainstJdn:
    def test_every_day_1900_to_2100(self):
        day = datetime.date(1900, 1, 1)
        end = datetime.date(2100, 12, 31)
        failures = []
        while day <= end:
            eth = toEC(day.year, day.month, day.day)
            if not is_valid_ethiopian_date(eth['year'], eth['month'], eth['day']):
                failures.append((day, eth, 'invalid'))
            elif ethiopian_to_jdn(*_eth(eth)) != gregorian_to_jdn(day):
                failures.append((day, eth, 'jdn'))
            elif toGC(*_eth(eth)) != day:
                failures.append((day, eth, 'round trip'))
            day += datetime.timedelta(days=1)
        assert failures == []

    @pytest.mark.parametrize('eth, greg', [
        # Ethiopian Millennium: Meskerem 1, 2000 = 12 September 2007
        ((2000, 1, 1), datetime.date(2007, 9, 12)),
        # Pagume 6 exists only in leap years (year % 4 == 3)
        ((2015, 13, 6), datetime.date(2023, 9, 11)),
        ((2011, 13, 6), datetime.date(2019, 9, 11)),
        ((2019, 13, 6), datetime.date(2027, 9, 11)),
        # Last day of a common year
        ((2016, 13, 5), datetime.date(2024, 9, 10)),
        # Gregorian leap day
        ((2016, 6, 21), datetime.date(2024, 2, 29)),
        ((2012, 6, 21), datetime.date(2020, 2, 29)),
        # Century year that is not a Gregorian leap year
        ((1892, 6, 21), datetime.date(1900, 2, 28)),
        ((1892, 6, 22), datetime.date(1900, 3, 1)),
        # Century year that is a Gregorian leap year
        ((1992, 6, 21), datetime.date(2000, 2, 29)),
    ])
    def test_known_anchor_dates(self, eth, greg):
        assert toGC(*eth) == greg
        assert _eth(toEC(greg.year, greg.month, greg.day)) == eth

    @pytest.mark.parametrize('eth_year, greg', [
        (2011, datetime.date(2018, 9, 11)),
        (2012, datetime.date(2019, 9, 12)),
        (2013, datetime.date(2020, 9, 11)),
        (2014, datetime.date(2021, 9, 11)),
        (2015, datetime.date(2022, 9, 11)),
        (2016, datetime.date(2023, 9, 12)),
        (2017, datetime.date(2024, 9, 11)),
        (2018, datetime.date(2025, 9, 11)),
        (2019, datetime.date(2026, 9, 11)),
        (2020, datetime.date(2027, 9, 12)),
    ])
    def test_enkutatash_published_dates(self, eth_year, greg):
        assert toGC(eth_year, 1, 1) == greg

    def test_battle_of_adwa_before_supported_toec_range(self):
        # Yekatit 23, 1888 = 1 March 1896; toGC works outside 1900-2100.
        assert toGC(1888, 6, 23) == datetime.date(1896, 3, 1)

    def test_pagume_6_rejected_in_common_year(self):
        with pytest.raises(Exception):
            toGC(2016, 13, 6)


# --------------------------------------------------------------------------
# Bahire Hasab / movable feasts
# --------------------------------------------------------------------------

class TestEasterAndMovableFeasts:
    def test_fasika_matches_orthodox_computus_1901_2099(self):
        failures = []
        for greg_year in range(1901, 2100):
            fasika = get_holiday('fasika', greg_year - 8, 'english')['gregorian']
            if _as_date(fasika) != orthodox_easter(greg_year):
                failures.append((greg_year, fasika))
        assert failures == []

    @pytest.mark.parametrize('greg_year, fasika, siklet', [
        (2019, datetime.date(2019, 4, 28), datetime.date(2019, 4, 26)),
        (2020, datetime.date(2020, 4, 19), datetime.date(2020, 4, 17)),
        (2021, datetime.date(2021, 5, 2), datetime.date(2021, 4, 30)),
        (2022, datetime.date(2022, 4, 24), datetime.date(2022, 4, 22)),
        (2023, datetime.date(2023, 4, 16), datetime.date(2023, 4, 14)),
        (2024, datetime.date(2024, 5, 5), datetime.date(2024, 5, 3)),
        (2025, datetime.date(2025, 4, 20), datetime.date(2025, 4, 18)),
        (2026, datetime.date(2026, 4, 12), datetime.date(2026, 4, 10)),
        (2027, datetime.date(2027, 5, 2), datetime.date(2027, 4, 30)),
    ])
    def test_published_fasika_and_good_friday(self, greg_year, fasika, siklet):
        eth_year = greg_year - 8
        assert _as_date(get_holiday('fasika', eth_year)['gregorian']) == fasika
        assert _as_date(get_holiday('siklet', eth_year)['gregorian']) == siklet

    # Days from Easter in the Ethiopian Orthodox tradition.
    OFFSETS = {
        'nineveh': -69,       # Monday, 10 weeks before Easter
        'abiyTsome': -55,     # Monday, start of the 55-day Great Lent
        'debreZeit': -28,     # Mid-Lent Sunday
        'hosanna': -7,        # Palm Sunday
        'siklet': -2,         # Good Friday
        'rikbeKahnat': 24,    # Wednesday, 25th day of Easter
        'erget': 39,          # Ascension, Thursday (40th day counting Easter)
        'paraclete': 49,      # Pentecost, Sunday (50th day counting Easter)
        'tsomeHawaryat': 50,  # Monday after Pentecost
    }
    WEEKDAYS = {
        'nineveh': 'Monday', 'abiyTsome': 'Monday', 'debreZeit': 'Sunday', 'hosanna': 'Sunday',
        'siklet': 'Friday', 'fasika': 'Sunday', 'rikbeKahnat': 'Wednesday', 'erget': 'Thursday',
        'paraclete': 'Sunday', 'tsomeHawaryat': 'Monday',
    }

    @pytest.mark.parametrize('eth_year', range(1893, 2092, 7))
    def test_movable_feast_offsets_and_weekdays(self, eth_year):
        feasts = getBahireHasab(eth_year, 'english')['movableFeasts']
        fasika = _as_date(feasts['fasika']['gregorian'])
        for key, offset in self.OFFSETS.items():
            assert (_as_date(feasts[key]['gregorian']) - fasika).days == offset, key
        for key, weekday in self.WEEKDAYS.items():
            assert _as_date(feasts[key]['gregorian']).strftime('%A') == weekday, key

    def test_new_year_weekday_matches_calendar_every_year(self):
        for eth_year in range(1893, 2093):
            reported = getBahireHasab(eth_year, 'english')['newYear']['dayName']
            assert reported == toGC(eth_year, 1, 1).strftime('%A'), eth_year

    @pytest.mark.parametrize('eth_year, evangelist', [
        (2012, 'John'), (2013, 'Matthew'), (2014, 'Mark'), (2015, 'Luke'),
        (2016, 'John'), (2017, 'Matthew'), (2018, 'Mark'), (2019, 'Luke'),
    ])
    def test_evangelist_year_cycle(self, eth_year, evangelist):
        # The leap year is always the year of Luke (Zemene Luqas).
        bh = getBahireHasab(eth_year, 'english')
        assert bh['evangelist']['name'] == evangelist
        assert (evangelist == 'Luke') == (eth_year % 4 == 3)


# --------------------------------------------------------------------------
# Fixed public holidays: published Gregorian dates
# --------------------------------------------------------------------------

def _leap_shift(eth_year):
    """1 between Meskerem 1 and Feb 28 when the previous Ethiopian year was a leap year."""
    return 1 if (eth_year - 1) % 4 == 3 else 0


class TestFixedHolidaysPublishedDates:
    @pytest.mark.parametrize('eth_year', range(2011, 2031))
    def test_fixed_holidays(self, eth_year):
        shift = _leap_shift(eth_year)
        start = eth_year + 7
        expected = {
            'enkutatash': datetime.date(start, 9, 11 + shift),
            'meskel': datetime.date(start, 9, 27 + shift),
            # Genna is always 7 January (Julian 25 December)
            'gena': datetime.date(start + 1, 1, 7),
            # Timket is 19 January, 20 January in a Gregorian leap year
            'timket': datetime.date(start + 1, 1, 19 + shift),
            'adwa': datetime.date(start + 1, 3, 2),
            'labour': datetime.date(start + 1, 5, 1),
            'patriots': datetime.date(start + 1, 5, 5),
        }
        for key, greg in expected.items():
            holiday = get_holiday(key, eth_year, 'english')
            assert toGC(*_eth(holiday['ethiopian'])) == greg, key

    def test_genna_tahsas_28_after_leap_year(self):
        assert _eth(get_holiday('gena', 2016)['ethiopian']) == (2016, 4, 28)
        assert _eth(get_holiday('gena', 2017)['ethiopian']) == (2017, 4, 29)


# --------------------------------------------------------------------------
# Islamic holidays: observed dates in Ethiopia
# --------------------------------------------------------------------------

# The port uses the tabular Islamic calendar; the real dates depend on moon
# sighting, so a one-day difference is an accepted limitation.
OBSERVED_ISLAMIC_HOLIDAYS = [
    ('eidFitr', datetime.date(2023, 4, 21)),
    ('eidAdha', datetime.date(2023, 6, 28)),
    ('moulid', datetime.date(2023, 9, 27)),
    ('eidFitr', datetime.date(2024, 4, 10)),
    ('eidAdha', datetime.date(2024, 6, 16)),
    ('moulid', datetime.date(2024, 9, 15)),
    ('eidFitr', datetime.date(2025, 3, 30)),
    ('eidAdha', datetime.date(2025, 6, 6)),
    ('moulid', datetime.date(2025, 9, 4)),
]


class TestIslamicHolidaysObserved:
    @pytest.mark.parametrize('key, observed', OBSERVED_ISLAMIC_HOLIDAYS)
    def test_within_one_day_of_observed(self, key, observed):
        eth_year = toEC(observed.year, observed.month, observed.day)['year']
        candidates = [
            _as_date(h['gregorian'])
            for h in get_holidays_for_year(eth_year, 'english')
            if h['key'] == key
        ]
        assert candidates, f'{key} missing in {eth_year}'
        assert min(abs((c - observed).days) for c in candidates) <= 1

    def test_moulid_twice_in_2017(self):
        # Moulid fell on ~15 Sep 2024 and ~4 Sep 2025, both in Ethiopian year 2017.
        moulids = [h for h in get_holidays_for_year(2017, 'english') if h['key'] == 'moulid']
        assert len(moulids) == 2

    def test_ramadan_2025_length_and_eid_alignment(self):
        period = get_fasting_period(FastingKeys.RAMADAN, 2017)
        start = toGC(*_eth(period['start']))
        end = toGC(*_eth(period['end']))
        assert abs((start - datetime.date(2025, 3, 1)).days) <= 1
        assert (end - start).days + 1 in (29, 30)
        eid = _as_date(get_holiday('eidFitr', 2017)['gregorian'])
        assert eid == end + datetime.timedelta(days=1)


# --------------------------------------------------------------------------
# Fasting periods
# --------------------------------------------------------------------------

class TestFastingPeriods:
    @pytest.mark.parametrize('eth_year', [2012, 2015, 2016, 2017, 2018])
    def test_nineveh_is_monday_to_wednesday(self, eth_year):
        period = get_fasting_period(FastingKeys.NINEVEH, eth_year)
        start = toGC(*_eth(period['start']))
        end = toGC(*_eth(period['end']))
        assert start.strftime('%A') == 'Monday'
        assert end.strftime('%A') == 'Wednesday'

    def test_abiy_tsome_2024_starts_march_11(self):
        period = get_fasting_period(FastingKeys.ABIY_TSOME, 2016)
        assert toGC(*_eth(period['start'])) == datetime.date(2024, 3, 11)

    @pytest.mark.parametrize('eth_year', range(1893, 2093, 11))
    def test_abiy_tsome_is_55_days_ending_saturday_before_fasika(self, eth_year):
        period = get_fasting_period(FastingKeys.ABIY_TSOME, eth_year)
        assert diffInDays(period['end'], period['start']) + 1 == 55
        end = toGC(*_eth(period['end']))
        fasika = _as_date(get_holiday('fasika', eth_year)['gregorian'])
        assert end.strftime('%A') == 'Saturday'
        assert end + datetime.timedelta(days=1) == fasika

    def test_tsome_hawaryat_ends_hamle_4(self):
        period = get_fasting_period(FastingKeys.TSOME_HAWARYAT, 2017)
        assert _eth(period['end']) == (2017, 11, 4)
        assert toGC(*_eth(period['start'])).strftime('%A') == 'Monday'


# --------------------------------------------------------------------------
# Arithmetic, Ge'ez numerals and time
# --------------------------------------------------------------------------

class TestArithmeticProperties:
    def test_add_days_and_diff_match_gregorian(self):
        rng = random.Random(20261217)
        first, last = datetime.date(1901, 1, 1), datetime.date(2099, 12, 31)
        span = (last - first).days
        for _ in range(3000):
            g1 = first + datetime.timedelta(days=rng.randrange(span))
            n = rng.randrange(-2000, 2000)
            g2 = g1 + datetime.timedelta(days=n)
            if not first <= g2 <= last:
                continue
            e1 = toEC(g1.year, g1.month, g1.day)
            e2 = toEC(g2.year, g2.month, g2.day)
            assert addDays(e1, n) == e2
            assert diffInDays(e2, e1) == n


class TestGeezNumerals:
    def test_round_trip(self):
        for n in list(range(1, 20001)) + [99999, 100000, 123456, 1000000, 99999999, 100000000]:
            assert toArabic(toGeez(n)) == n

    @pytest.mark.parametrize('n, geez', [
        (1, '፩'), (10, '፲'), (19, '፲፱'), (100, '፻'), (101, '፻፩'), (200, '፪፻'),
        (1000, '፲፻'), (2018, '፳፻፲፰'), (9999, '፺፱፻፺፱'), (10000, '፼'),
        (10001, '፼፩'), (12345, '፼፳፫፻፵፭'), (100000, '፲፼'), (1000000, '፻፼'),
        (100000000, '፼፼'),
    ])
    def test_standard_forms(self, n, geez):
        assert toGeez(n) == geez
        assert toArabic(geez) == n

    def test_nested_myriads(self):
        # ፼ multiplies everything before it: ፼፼ is 10^8, not 20000.
        assert toArabic('፼፼') == 100000000
        assert toArabic(toGeez(123456789)) == 123456789
        assert toArabic(toGeez(10 ** 12)) == 10 ** 12


class TestEthiopianTime:
    @pytest.mark.parametrize('greg_hour, eth_hour, period', [
        (6, 12, 'day'),     # sunrise: 12 o'clock in the morning
        (7, 1, 'day'),
        (12, 6, 'day'),     # noon
        (17, 11, 'day'),
        (18, 12, 'night'),  # sunset
        (19, 1, 'night'),
        (0, 6, 'night'),    # midnight
        (5, 11, 'night'),
    ])
    def test_known_mappings(self, greg_hour, eth_hour, period):
        t = Time.from_gregorian(greg_hour, 0)
        assert (t.hour, t.period) == (eth_hour, period)

    def test_round_trip_every_minute(self):
        for minutes in range(24 * 60):
            g = Time.from_gregorian(minutes // 60, minutes % 60).to_gregorian()
            assert g['hour'] * 60 + g['minute'] == minutes

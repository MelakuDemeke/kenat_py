"""
Checks Kenat against tests/fixtures/reference-data.json, the expected values
shared by every Kenat port (see tools/generate_reference_data.py).
"""
import datetime
import json
import pathlib

import pytest

from kenat import toEC, toGC, toGeez, toArabic, Time, getBahireHasab, get_holiday, get_holidays_for_year
from kenat.constants import FastingKeys
from kenat.fasting import get_fasting_period

DATA = json.loads((pathlib.Path(__file__).parent / 'fixtures' / 'reference-data.json').read_text(encoding='utf-8'))


def _date(iso):
    return datetime.date.fromisoformat(iso)


def _eth(d):
    return [d['year'], d['month'], d['day']]


def test_conversions():
    for case in DATA['conversions']:
        g = _date(case['gregorian'])
        assert _eth(toEC(g.year, g.month, g.day)) == case['ethiopian'], case
        assert toGC(*case['ethiopian']) == g, case


def test_movable_feasts():
    for year, feasts in DATA['movableFeasts'].items():
        bh = getBahireHasab(int(year), 'english')['movableFeasts']
        for key, iso in feasts.items():
            assert bh[key]['gregorian'] == _date(iso), (year, key)


def test_fixed_holidays():
    for year, holidays in DATA['fixedHolidays'].items():
        for key, expected in holidays.items():
            holiday = get_holiday(key, int(year), 'english')
            assert holiday is not None, (year, key)
            assert _eth(holiday['ethiopian']) == expected['ethiopian'], (year, key)
            assert toGC(*expected['ethiopian']) == _date(expected['gregorian']), (year, key)


def test_public_and_memorial_tags():
    public = sorted(h['key'] for h in get_holidays_for_year(2018, filter_by='public'))
    assert public == DATA['publicHolidayKeys2018']
    memorial = sorted(h['key'] for h in get_holidays_for_year(2018, filter_by='memorial'))
    assert memorial == DATA['memorialHolidayKeys']


def test_confirmed_islamic_holidays():
    for key, dates in DATA['confirmedIslamicHolidays'].items():
        for iso in dates:
            g = _date(iso)
            year = toEC(g.year, g.month, g.day)['year']
            found = [h for h in get_holidays_for_year(year, 'english') if h['key'] == key]
            assert g in [datetime.date(**h['gregorian']) for h in found], (key, iso)


def test_fasts():
    for year, fasts in DATA['fasts'].items():
        y = int(year)
        abiy = get_fasting_period(FastingKeys.ABIY_TSOME, y)
        assert [toGC(*_eth(abiy['start'])), toGC(*_eth(abiy['end']))] == [_date(d) for d in fasts['abiyTsome']], year
        nineveh = get_fasting_period(FastingKeys.NINEVEH, y)
        assert [toGC(*_eth(nineveh['start'])), toGC(*_eth(nineveh['end']))] == [_date(d) for d in fasts['nineveh']], year
        nebiyat = get_fasting_period(FastingKeys.TSOME_NEBIYAT, y)
        assert [_eth(nebiyat['start']), _eth(nebiyat['end'])] == fasts['tsomeNebiyat'], year
        assert _eth(get_fasting_period(FastingKeys.TSOME_HAWARYAT, y)['end']) == fasts['tsomeHawaryatEnd'], year
        gahad = get_fasting_period(FastingKeys.GAHAD, y)
        assert (gahad and _eth(gahad['start'])) == (fasts['gahad'] or None), year


@pytest.mark.parametrize('n, geez', [tuple(x) for x in DATA['geez']])
def test_geez(n, geez):
    assert toGeez(n) == geez
    assert toArabic(geez) == n


@pytest.mark.parametrize('greg_hour, eth_hour, period', [tuple(x) for x in DATA['ethiopianTime']])
def test_ethiopian_time(greg_hour, eth_hour, period):
    t = Time.from_gregorian(greg_hour, 0)
    assert (t.hour, t.period) == (eth_hour, period)
    assert t.to_gregorian()['hour'] == greg_hour

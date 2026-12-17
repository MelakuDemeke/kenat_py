"""Tests for confirmed Islamic dates, year-limited holidays and fasting exceptions."""
import datetime

import pytest

import kenat
from kenat import toGC, get_holiday, get_holidays_for_year, HolidayTags, FastingKeys
from kenat.constants import CONFIRMED_ISLAMIC_HOLIDAYS
from kenat.fasting import get_fasting_period, get_fasting_days, is_tsome_dihnet_fast_day
from kenat.utils import get_weekday


def _greg(h):
    g = h['gregorian']
    return datetime.date(g['year'], g['month'], g['day'])


# --- Islamic holidays -------------------------------------------------------

@pytest.mark.parametrize('key', ['eidFitr', 'eidAdha', 'moulid'])
def test_every_confirmed_date_is_used_and_not_estimated(key):
    for y, m, d in CONFIRMED_ISLAMIC_HOLIDAYS[key]:
        eth_year = kenat.toEC(y, m, d)['year']
        matches = [h for h in get_holidays_for_year(eth_year, 'english') if h['key'] == key]
        assert datetime.date(y, m, d) in [_greg(h) for h in matches], (key, y, m, d)
        confirmed = [h for h in matches if _greg(h) == datetime.date(y, m, d)][0]
        assert HolidayTags.ESTIMATED not in confirmed['tags']


def test_unconfirmed_islamic_dates_are_tagged_estimated():
    # Ethiopian year 2022 (September 2029 - September 2030) is outside the confirmed table.
    islamic = [h for h in get_holidays_for_year(2022, 'english') if h['key'] in ('eidFitr', 'eidAdha', 'moulid')]
    assert islamic
    assert all(HolidayTags.ESTIMATED in h['tags'] for h in islamic)
    # Christian and state holidays are never estimated.
    others = [h for h in get_holidays_for_year(2022, 'english') if h['key'] not in ('eidFitr', 'eidAdha', 'moulid')]
    assert all(HolidayTags.ESTIMATED not in h['tags'] for h in others)


def test_estimated_filter_returns_only_islamic_holidays():
    keys = {h['key'] for h in get_holidays_for_year(2022, filter_by=HolidayTags.ESTIMATED)}
    assert keys <= {'eidFitr', 'eidAdha', 'moulid'}


def test_ramadan_2024_ends_the_day_before_confirmed_eid():
    period = get_fasting_period(FastingKeys.RAMADAN, 2016)
    end = toGC(period['end']['year'], period['end']['month'], period['end']['day'])
    assert end == datetime.date(2024, 4, 9)


# --- Downfall of the Derg ---------------------------------------------------

@pytest.mark.parametrize('eth_year, expected', [(1983, False), (1984, True), (2000, True), (2016, True), (2017, False)])
def test_derg_downfall_only_between_1992_and_2024(eth_year, expected):
    holiday = get_holiday('dergDownfall', eth_year, 'english')
    assert (holiday is not None) == expected
    if holiday:
        assert holiday['ethiopian'] == {'year': eth_year, 'month': 9, 'day': 20}
        g = toGC(eth_year, 9, 20)
        assert (g.month, g.day) == (5, 28)
        assert HolidayTags.PUBLIC in holiday['tags']


def test_derg_downfall_in_year_lists():
    assert 'dergDownfall' in [h['key'] for h in get_holidays_for_year(2010)]
    assert 'dergDownfall' not in [h['key'] for h in get_holidays_for_year(2018)]


# --- Fasting exceptions -----------------------------------------------------

def _years_where(month, day, weekdays, rng=range(1990, 2060)):
    return [y for y in rng if get_weekday({'year': y, 'month': month, 'day': day}) in weekdays]


def test_genna_on_wednesday_or_friday_is_not_a_weekly_fast_day():
    for year in _years_where(4, 29, (3, 5)):
        if year % 4 == 0:  # year after a leap year: Genna is on Tahsas 28
            continue
        assert not is_tsome_dihnet_fast_day({'year': year, 'month': 4, 'day': 29}), year
    # Genna 2018 (7 January 2026) was a Wednesday.
    assert toGC(2018, 4, 29).strftime('%A') == 'Wednesday'
    assert not is_tsome_dihnet_fast_day({'year': 2018, 'month': 4, 'day': 29})


def test_timket_on_wednesday_or_friday_moves_the_fast_to_gahad():
    years = _years_where(5, 11, (3, 5))
    assert years
    for year in years:
        assert not is_tsome_dihnet_fast_day({'year': year, 'month': 5, 'day': 11}), year
        period = get_fasting_period(FastingKeys.GAHAD, year)
        assert period == {'start': {'year': year, 'month': 5, 'day': 10}, 'end': {'year': year, 'month': 5, 'day': 10}}
        assert get_fasting_days(FastingKeys.GAHAD, year, 5) == [10]


def test_no_gahad_when_timket_is_not_on_wednesday_or_friday():
    for year in _years_where(5, 11, (0, 1, 2, 4, 6)):
        assert get_fasting_period(FastingKeys.GAHAD, year) is None
        assert get_fasting_days(FastingKeys.GAHAD, year, 5) == []


def test_other_wednesdays_and_fridays_are_still_fast_days():
    # Tir 2018: Timket (Tir 11) is a Monday, so every Wednesday and Friday is a fast day.
    days = get_fasting_days(FastingKeys.TSOME_DIHENET, 2018, 5)
    assert days
    for d in days:
        assert get_weekday({'year': 2018, 'month': 5, 'day': d}) in (3, 5)


def test_gahad_has_fasting_info():
    info = kenat.get_fasting_info(FastingKeys.GAHAD, _years_where(5, 11, (3, 5))[0], lang='english')
    assert info['name'].startswith('Gahad')


# --- Python naming ----------------------------------------------------------

def test_snake_case_aliases():
    assert kenat.to_ec is kenat.toEC
    assert kenat.to_gc is kenat.toGC
    assert kenat.to_geez(2018) == kenat.toGeez(2018)
    assert kenat.to_arabic('፳፻፲፰') == 2018
    assert kenat.get_bahire_hasab(2016)['ameteAlem'] == 7516
    assert kenat.get_movable_holiday('TINSAYE', 2016) == {'year': 2016, 'month': 8, 'day': 27}


# --- Distance to holidays that only existed in some years -------------------

def test_distance_to_a_holiday_outside_its_years(mocker):
    from kenat import Kenat
    from kenat.exceptions import KenatError, UnknownHolidayError
    # Pretend today is Tahsas 8, 2019 (17 December 2026): the last Downfall of
    # the Derg holiday was Ginbot 20, 2016 (28 May 2024), 933 days earlier.
    real_init = Kenat.__init__

    def fake_init(self, *args, **kwargs):
        if not args and not kwargs:
            return real_init(self, {'year': 2019, 'month': 4, 'day': 8})
        return real_init(self, *args, **kwargs)

    mocker.patch.object(Kenat, '__init__', fake_init)
    assert Kenat.distance_to_holiday('dergDownfall', direction='past', units=['days'])['totalDays'] == 933
    assert Kenat.distance_to_holiday('dergDownfall', units=['days'])['totalDays'] == 933
    with pytest.raises(KenatError):
        Kenat.distance_to_holiday('dergDownfall', direction='future')
    with pytest.raises(UnknownHolidayError):
        Kenat.distance_to_holiday('notAHoliday')

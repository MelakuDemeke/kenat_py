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


def test_timket_on_wednesday_or_friday_is_not_a_weekly_fast_day():
    years = _years_where(5, 11, (3, 5))
    assert years
    for year in years:
        assert not is_tsome_dihnet_fast_day({'year': year, 'month': 5, 'day': 11}), year


def test_meskel_on_wednesday_or_friday_is_not_a_weekly_fast_day():
    years = _years_where(1, 17, (3, 5))
    assert years
    for year in years:
        assert not is_tsome_dihnet_fast_day({'year': year, 'month': 1, 'day': 17}), year


def test_gahad_is_the_eve_of_timket_and_genna_every_year():
    for year in range(1990, 2060):
        assert get_fasting_period(FastingKeys.GAHAD, year) == {
            'start': {'year': year, 'month': 5, 'day': 10}, 'end': {'year': year, 'month': 5, 'day': 10}}
        assert get_fasting_days(FastingKeys.GAHAD, year, 5) == [10]
        genna_eve = 27 if year % 4 == 0 else 28
        assert get_fasting_period(FastingKeys.GAHAD_GENNA, year)['start'] == {'year': year, 'month': 4, 'day': genna_eve}


def test_other_wednesdays_and_fridays_are_still_fast_days():
    # Tir 2018: Timket (Tir 11) is a Monday, so every Wednesday and Friday is a fast day.
    days = get_fasting_days(FastingKeys.TSOME_DIHENET, 2018, 5)
    assert days
    for d in days:
        assert get_weekday({'year': 2018, 'month': 5, 'day': d}) in (3, 5)


def test_gahad_has_fasting_info():
    assert kenat.get_fasting_info(FastingKeys.GAHAD, 2018, lang='english')['name'].startswith('Gahad')
    assert kenat.get_fasting_info(FastingKeys.GAHAD_GENNA, 2018, lang='english')['name'].startswith('Gahad')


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


# --- Hijri calendar, observances and Muslim mode ----------------------------

def test_to_hijri_and_from_hijri():
    # 17 December 2026 = Tahsas 8, 2019 = 8 Rajab 1448 (Umm al-Qura).
    assert kenat.toHijri(2019, 4, 8) == {'year': 1448, 'month': 7, 'day': 8}
    assert kenat.fromHijri(1448, 7, 8) == {'year': 2019, 'month': 4, 'day': 8}
    assert kenat.to_hijri(2019, 4, 8, adjustment=-1) == {'year': 1448, 'month': 7, 'day': 7}
    assert kenat.from_hijri(1448, 7, 7, adjustment=-1) == {'year': 2019, 'month': 4, 'day': 8}
    assert kenat.format_hijri({'year': 1447, 'month': 9, 'day': 1}, 'english') == '1 Ramadan 1447 AH'
    assert kenat.format_hijri({'year': 1447, 'month': 9, 'day': 1}, 'amharic') == 'ረመዳን 1 1447'


@pytest.mark.parametrize('adjustment', [3, -3, 1.5, True, '1'])
def test_hijri_adjustment_is_validated(adjustment):
    from kenat.exceptions import KenatError
    with pytest.raises(KenatError):
        kenat.toHijri(2019, 4, 8, adjustment=adjustment)


def test_invalid_hijri_date():
    from kenat.exceptions import KenatError
    with pytest.raises(KenatError):
        kenat.hijri_to_gregorian(1447, 13, 1)
    with pytest.raises(KenatError):
        kenat.hijri_to_gregorian(1447, 9, 31)


def test_hijri_outside_umm_al_qura_range_round_trips():
    for year in (1200, 1320, 1600):
        for month in (1, 6, 12):
            g = kenat.hijri_to_gregorian(year, month, 1)
            assert kenat.gregorian_to_hijri(g) == {'year': year, 'month': month, 'day': 1}


def test_islamic_observances_2018():
    obs = {o['key']: o for o in kenat.get_islamic_observances(2018, lang='english') if o['kind'] != 'fast'}
    def g(key):
        return datetime.date(**obs[key]['gregorian'])
    assert g('ramadanStart') == datetime.date(2026, 2, 18)
    # Ramadan ends the day before Eid al-Fitr; Arafah is the day before Eid al-Adha.
    eid_fitr = _greg(get_holiday('eidFitr', 2018))
    eid_adha = _greg(get_holiday('eidAdha', 2018))
    assert g('ramadanEnd') == eid_fitr - datetime.timedelta(days=1)
    assert g('shawwalSixStart') == eid_fitr + datetime.timedelta(days=1)
    assert g('shawwalSixEnd') == eid_fitr + datetime.timedelta(days=6)
    assert g('arafah') == eid_adha - datetime.timedelta(days=1)
    assert g('dhulHijjahStart') == eid_adha - datetime.timedelta(days=9)
    assert g('dhulHijjahEnd') == eid_adha
    assert obs['laylatAlQadr']['hijri'][('month')] == 9 and obs['laylatAlQadr']['hijri']['day'] == 27
    assert obs['islamicNewYear']['hijri'] == {'year': 1448, 'month': 1, 'day': 1}


def test_sunnah_fasts_skip_ramadan_eid_and_tashriq():
    fasts = [o for o in kenat.get_islamic_observances(2018, lang='english') if o['key'] in ('ayyamAlBid', 'mondayThursdayFast')]
    assert fasts
    eid_fitr = _greg(get_holiday('eidFitr', 2018))
    eid_adha = _greg(get_holiday('eidAdha', 2018))
    blocked = {eid_fitr} | {eid_adha + datetime.timedelta(days=i) for i in range(4)}
    for o in fasts:
        assert o['hijri']['month'] != 9
        assert datetime.date(**o['gregorian']) not in blocked
        assert HolidayTags.SUNNAH_FAST in o['tags']


def test_muslim_mode_grid_shows_hijri_and_observances():
    grid = kenat.MonthGrid.create(2018, 7, mode='muslim', weekday_lang='english')
    assert [m['month'] for m in grid['hijri_months']] == [9, 10]
    days = [d for d in grid['flat_days'] if d]
    assert all('hijri' in d for d in days)
    by_day = {d['ethiopian']['day']: d for d in days}
    assert by_day[11]['hijri']['day'] == 1 and by_day[11]['hijri']['month_name'] == 'Shawwal'
    assert {'eidFitr', 'jummah'} <= {h['key'] for h in by_day[11]['holidays']}
    assert 'ramadanEnd' in [h['key'] for h in by_day[10]['holidays']]


def test_grid_hijri_adjustment_moves_labels_and_estimated_eid():
    base = kenat.MonthGrid.create(2018, 7, mode='muslim', weekday_lang='english')
    later = kenat.MonthGrid.create(2018, 7, mode='muslim', weekday_lang='english', hijri_adjustment=-1)
    def eid_day(grid):
        return [d['ethiopian']['day'] for d in grid['flat_days'] if d and 'eidFitr' in [h['key'] for h in d['holidays']]]
    assert eid_day(base) == [11]
    assert eid_day(later) == [12]  # estimated (2026) Eid moves one day later
    assert later['flat_days'][[i for i, d in enumerate(later['flat_days']) if d][0]]['hijri']['day'] == \
        base['flat_days'][[i for i, d in enumerate(base['flat_days']) if d][0]]['hijri']['day'] - 1


def test_other_modes_have_no_hijri_unless_asked():
    assert 'hijri_months' not in kenat.MonthGrid.create(2018, 7, mode='christian')
    grid = kenat.MonthGrid.create(2018, 7, show_hijri=True)
    assert 'hijri_months' in grid


def test_invalid_hijri_adjustment_in_grid():
    from kenat.exceptions import InvalidGridConfigError
    with pytest.raises(InvalidGridConfigError):
        kenat.MonthGrid.create(2018, 7, mode='muslim', hijri_adjustment=5)


# --- New Orthodox fasts -----------------------------------------------------

def test_lent_parts_cover_great_lent():
    lent = get_fasting_period(FastingKeys.ABIY_TSOME, 2018)
    hirkal = get_fasting_period(FastingKeys.TSOME_HIRKAL, 2018)
    arba = get_fasting_period(FastingKeys.TSOME_ARBA, 2018)
    himamat = get_fasting_period(FastingKeys.HIMAMAT, 2018)
    assert hirkal['start'] == lent['start'] and himamat['end'] == lent['end']
    from kenat.day_arithmetic import diffInDays, addDays
    assert [diffInDays(p['end'], p['start']) + 1 for p in (hirkal, arba, himamat)] == [8, 40, 7]
    assert addDays(hirkal['end'], 1) == arba['start'] and addDays(arba['end'], 1) == himamat['start']
    hosanna = kenat.getBahireHasab(2018)['movableFeasts']['hosanna']['ethiopian']
    assert himamat['start'] == hosanna


def test_filseta_and_tsome_tsige():
    assert get_fasting_period(FastingKeys.FILSETA, 2018)['end'] == {'year': 2018, 'month': 12, 'day': 15}
    tsige = get_fasting_period(FastingKeys.TSOME_TSIGE, 2018)
    assert tsige == {'start': {'year': 2018, 'month': 1, 'day': 26}, 'end': {'year': 2018, 'month': 3, 'day': 6}}
    assert get_fasting_days(FastingKeys.TSOME_TSIGE, 2018, 2) == list(range(1, 31))
    info = kenat.get_fasting_info(FastingKeys.TSOME_TSIGE, 2018, lang='english')
    assert HolidayTags.OPTIONAL in info['tags']

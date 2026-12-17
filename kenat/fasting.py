"""
Fasting period calculations (Great Lent, Nineveh, Ramadan, etc.), ported from
kenat/src/fasting.ts. Built on top of bahire_hasab.py and holidays.py's Hijri
range finder.
"""
from .bahire_hasab import getBahireHasab
from .holidays import find_hijri_month_ranges
from .day_arithmetic import addDays, diffInDays
import datetime

from .constants import FASTING_INFO, FastingKeys, CONFIRMED_ISLAMIC_HOLIDAYS
from .conversions import toGC, toEC
from .utils import get_weekday, get_ethiopian_days_in_month, is_ethiopian_leap_year, validate_numeric_inputs, validate_ethiopian_date_object


def get_fasting_period(fast_key, ethiopian_year):
    """
    Calculates the start and end dates of a specific fasting period for a given year.

    Args:
        fast_key (str): One of the FastingKeys values (e.g. FastingKeys.ABIY_TSOME).
        ethiopian_year (int): The Ethiopian year.

    Returns:
        dict | None: {'start': EthiopianDate, 'end': EthiopianDate}, or None if the
            fast key is unknown or the period cannot be computed.
    """
    bh = getBahireHasab(ethiopian_year)
    movable_feasts = bh['movableFeasts']

    if fast_key == FastingKeys.ABIY_TSOME:
        start = movable_feasts.get('abiyTsome', {}).get('ethiopian')
        fasika = movable_feasts.get('fasika', {}).get('ethiopian')
        if start and fasika:
            # The 55-day Lent runs through the Saturday before Fasika.
            return {'start': start, 'end': addDays(fasika, -1)}
        return None

    if fast_key == FastingKeys.TSOME_HAWARYAT:
        start = movable_feasts.get('tsomeHawaryat', {}).get('ethiopian')
        end = {'year': ethiopian_year, 'month': 11, 'day': 4}
        if start:
            return {'start': start, 'end': end}
        return None

    if fast_key == FastingKeys.NINEVEH:
        start = movable_feasts.get('nineveh', {}).get('ethiopian')
        if start:
            end = addDays(start, 2)
            return {'start': start, 'end': end}
        return None

    if fast_key == FastingKeys.TSOME_NEBIYAT:
        start = {'year': ethiopian_year, 'month': 3, 'day': 15}
        # Ends on the eve of Genna, which falls on Tahsas 28 (not 29) in the
        # year after a leap year, so the fast then ends on Tahsas 27.
        end_day = 27 if is_ethiopian_leap_year(ethiopian_year - 1) else 28
        end = {'year': ethiopian_year, 'month': 4, 'day': end_day}
        return {'start': start, 'end': end}

    if fast_key == FastingKeys.FILSETA:
        # Nehase 1 to Nehase 15; the Feast of the Assumption is Nehase 16.
        start = {'year': ethiopian_year, 'month': 12, 'day': 1}
        end = {'year': ethiopian_year, 'month': 12, 'day': 15}
        return {'start': start, 'end': end}

    if fast_key in (FastingKeys.TSOME_HIRKAL, FastingKeys.TSOME_ARBA, FastingKeys.HIMAMAT):
        # Great Lent's 55 days: Tsome Hirkal (8), Tsome Arba (40), Himamat (7).
        fasika = movable_feasts.get('fasika', {}).get('ethiopian')
        if not fasika:
            return None
        first, last = {
            FastingKeys.TSOME_HIRKAL: (-55, -48),
            FastingKeys.TSOME_ARBA: (-47, -8),
            FastingKeys.HIMAMAT: (-7, -1),
        }[fast_key]
        return {'start': addDays(fasika, first), 'end': addDays(fasika, last)}

    if fast_key == FastingKeys.TSOME_TSIGE:
        # Optional fast, Meskerem 26 to Hidar 6.
        return {'start': {'year': ethiopian_year, 'month': 1, 'day': 26},
                'end': {'year': ethiopian_year, 'month': 3, 'day': 6}}

    if fast_key == FastingKeys.RAMADAN:
        ranges = find_hijri_month_ranges(ethiopian_year, 9)
        if not ranges:
            return None
        return _align_ramadan_end_with_confirmed_eid(ranges[0])

    if fast_key == FastingKeys.GAHAD:
        # The eve of Timket (Tir 11), kept as a fast day every year.
        eve = {'year': ethiopian_year, 'month': 5, 'day': 10}
        return {'start': eve, 'end': eve}

    if fast_key == FastingKeys.GAHAD_GENNA:
        # The eve of Genna, every year (also the last day of Tsome Nebiyat).
        eve = {'year': ethiopian_year, 'month': 4, 'day': _genna_day(ethiopian_year) - 1}
        return {'start': eve, 'end': eve}

    return None


def _align_ramadan_end_with_confirmed_eid(period):
    """Ramadan ends the day before Eid al-Fitr. If Ethiopia's observed Eid date
    is known (and close to the calculated one), end the fast the day before it."""
    end_gc = toGC(period['end']['year'], period['end']['month'], period['end']['day'])
    calculated_eid = end_gc + datetime.timedelta(days=1)
    for y, m, d in CONFIRMED_ISLAMIC_HOLIDAYS.get('eidFitr', []):
        eid = datetime.date(y, m, d)
        if abs((eid - calculated_eid).days) <= 3:
            last = eid - datetime.timedelta(days=1)
            return {'start': period['start'], 'end': toEC(last.year, last.month, last.day)}
    return period


def _genna_day(year):
    # Genna is Tahsas 29, or Tahsas 28 in the year after a leap year.
    return 28 if is_ethiopian_leap_year(year - 1) else 29


def _is_feast_that_cancels_weekly_fast(et_date):
    """Genna, Timket and Meskel are feasts: when they fall on a Wednesday or
    Friday, the weekly fast is not kept that day."""
    year, month, day = et_date['year'], et_date['month'], et_date['day']
    return ((month == 4 and day == _genna_day(year))
            or (month == 5 and day == 11)
            or (month == 1 and day == 17))


def get_fasting_info(fast_key, ethiopian_year, lang='amharic'):
    """
    Returns fasting information (names, descriptions, period) for a given fast and year.

    Returns:
        dict | None: {'key', 'name', 'description', 'tags', 'period'}, or None if
            the fast key is unrecognized.
    """
    validate_numeric_inputs('getFastingInfo', ethiopianYear=ethiopian_year)
    info = FASTING_INFO.get(fast_key)
    if not info:
        return None

    name = info.get('name', {}).get(lang) or info.get('name', {}).get('english')
    description = info.get('description', {}).get(lang) or info.get('description', {}).get('english')

    # TSOME_DIHENET is a weekly fast (Wed/Fri) with an exception; it doesn't have a
    # single contiguous period.
    if fast_key == FastingKeys.TSOME_DIHENET:
        return {
            'key': fast_key,
            'name': name,
            'description': description,
            'tags': info.get('tags', []),
            'period': None,
        }

    period = get_fasting_period(fast_key, ethiopian_year)
    if not period:
        return None

    return {
        'key': fast_key,
        'name': name,
        'description': description,
        'tags': info.get('tags', []),
        'period': period,
    }


def is_tsome_dihnet_fast_day(et_date):
    """
    Checks if a given Ethiopian date is an Orthodox weekly fasting day (Tsome Dihnet).

    Rules:
    - Fasting occurs every Wednesday and Friday.
    - Exception: for the 50 days after Easter (Fasika) up to and including Pentecost
      (Paraclete), Wednesdays and Fridays are NOT considered fasting days.
    - Exception: Genna, Timket and Meskel are not fasting days when they fall on a
      Wednesday or Friday.

    Args:
        et_date (dict): Ethiopian date {'year', 'month', 'day'}.

    Returns:
        bool: True if it's a fasting day, False otherwise.
    """
    validate_ethiopian_date_object(et_date, 'isTsomeDihnetFastDay', 'etDate')

    weekday = get_weekday(et_date)  # 0=Sun ... 6=Sat
    is_wed_or_fri = weekday in (3, 5)
    if not is_wed_or_fri:
        return False

    # Genna, Timket and Meskel are feasts: when they fall on a Wednesday or
    # Friday the weekly fast is not kept that day.
    if _is_feast_that_cancels_weekly_fast(et_date):
        return False

    # Get Easter (Fasika) for the year and apply the 50-day exception window.
    bh = getBahireHasab(et_date['year'])
    fasika = bh.get('movableFeasts', {}).get('fasika', {}).get('ethiopian')
    paraclete = bh.get('movableFeasts', {}).get('paraclete', {}).get('ethiopian')
    if not fasika or not paraclete:
        # If for some reason we cannot compute the window, default to standard Wed/Fri fasting.
        return True

    days_from_easter = diffInDays(et_date, fasika)
    in_pentecost_season = days_from_easter >= 1 and diffInDays(et_date, paraclete) <= 0
    return not in_pentecost_season


def get_fasting_days(fast_key, year, month):
    """
    Returns an array of day numbers in the given Ethiopian month that belong to a
    fasting period.

    For TSOME_DIHENET, returns all Wednesdays and Fridays excluding the 50-day
    period after Easter (through Pentecost). For fixed/range fasts, returns the
    days intersecting the fast period.

    Args:
        fast_key (str): One of FastingKeys.
        year (int): Ethiopian year.
        month (int): Ethiopian month (1-13).

    Returns:
        list[int]
    """
    validate_numeric_inputs('getFastingDays', year=year, month=month)
    days_in_month = get_ethiopian_days_in_month(year, month)

    if fast_key == FastingKeys.TSOME_DIHENET:
        out = []
        for d in range(1, days_in_month + 1):
            if is_tsome_dihnet_fast_day({'year': year, 'month': month, 'day': d}):
                out.append(d)
        return out

    # For other fasts: compute period and intersect with the month.
    period = get_fasting_period(fast_key, year)
    if not period:
        return []

    start_y, start_m = period['start']['year'], period['start']['month']
    end_y, end_m = period['end']['year'], period['end']['month']

    before = (year < start_y) or (year == start_y and month < start_m)
    after = (year > end_y) or (year == end_y and month > end_m)
    if before or after:
        return []

    start_day = period['start']['day'] if (year == start_y and month == start_m) else 1
    end_day = period['end']['day'] if (year == end_y and month == end_m) else days_in_month
    return list(range(start_day, end_day + 1))

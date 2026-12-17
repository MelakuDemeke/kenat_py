"""
Islamic observances for Muslim mode: notable days and nights, Ramadan's start
and end, the first ten days of Dhul Hijjah, and Sunnah (voluntary) fast days.

Hijri dates come from the Umm al-Qura calendar (kenat/hijri.py), shifted by
the optional ``hijri_adjustment`` (-2..2). Days tied to an Eid (end of Ramadan,
six days of Shawwal, Day of Arafah, first ten of Dhul Hijjah) follow the Eid
date Kenat reports, so they use Ethiopia's observed Eid when it is known.
"""
import datetime

from . import conversions, hijri, holidays
from .constants import ISLAMIC_OBSERVANCE_INFO, HolidayTags
from .utils import get_ethiopian_days_in_month, validate_numeric_inputs

_OBSERVANCE = [HolidayTags.MUSLIM, HolidayTags.RELIGIOUS, HolidayTags.OBSERVANCE]
_SUNNAH = [HolidayTags.MUSLIM, HolidayTags.RELIGIOUS, HolidayTags.SUNNAH_FAST]
_BOTH = [HolidayTags.MUSLIM, HolidayTags.RELIGIOUS, HolidayTags.OBSERVANCE, HolidayTags.SUNNAH_FAST]

# (hijri month, hijri day) -> (key, kind, tags)
_BY_HIJRI_DATE = {
    (1, 1): ('islamicNewYear', 'day', _OBSERVANCE),
    (1, 9): ('tasua', 'fast', _SUNNAH),
    (1, 10): ('ashura', 'day', _BOTH),
    (7, 27): ('israMiraj', 'night', _OBSERVANCE),
    (8, 15): ('midShaban', 'night', _OBSERVANCE),
    (9, 1): ('ramadanStart', 'start', _OBSERVANCE),
    (9, 27): ('laylatAlQadr', 'night', _OBSERVANCE),
}


def _eid_dates(key, first_year, last_year, adjustment):
    """Gregorian dates of an Eid for Ethiopian years first_year..last_year. A
    calculated (unconfirmed) date moves with the Hijri adjustment."""
    dates = []
    for year in range(first_year, last_year + 1):
        for occurrence in holidays._find_all_islamic_occurrences(year, key):
            g = datetime.date(**occurrence['gregorian'])
            if not occurrence['confirmed']:
                g -= datetime.timedelta(days=adjustment)
            dates.append(g)
    return sorted(set(dates))


def _entry(key, kind, tags, date, lang, adjustment):
    info = ISLAMIC_OBSERVANCE_INFO[key]
    return {
        'key': key,
        'kind': kind,
        'name': info['name'].get(lang) or info['name']['english'],
        'description': info['description'].get(lang) or info['description']['english'],
        'tags': list(tags),
        'ethiopian': conversions.toEC(date.year, date.month, date.day),
        'gregorian': {'year': date.year, 'month': date.month, 'day': date.day},
        'hijri': hijri.gregorian_to_hijri(date, adjustment),
    }


def get_islamic_observances(eth_year, eth_month=None, lang='amharic', hijri_adjustment=0):
    """
    Islamic observances in an Ethiopian year, or in one month of it.

    Args:
        eth_year (int): Ethiopian year.
        eth_month (int, optional): Ethiopian month (1-13). All months if omitted.
        lang (str): 'amharic' or 'english' for names and descriptions.
        hijri_adjustment (int): Hijri day adjustment, -2..2 (see kenat.hijri).

    Returns:
        list[dict]: Sorted by date. Each has 'key', 'kind' ('day', 'night', 'fast',
            'start' or 'end'), 'name', 'description', 'tags', 'ethiopian',
            'gregorian' and 'hijri'. Sunnah fast days carry the 'sunnah-fast' tag;
            notable days, nights and period markers carry 'observance'.
    """
    validate_numeric_inputs('get_islamic_observances', eth_year=eth_year)
    if eth_month is None:
        start = conversions.toGC(eth_year, 1, 1)
        end = conversions.toGC(eth_year + 1, 1, 1) - datetime.timedelta(days=1)
    else:
        validate_numeric_inputs('get_islamic_observances', eth_month=eth_month)
        start = conversions.toGC(eth_year, eth_month, 1)
        end = start + datetime.timedelta(days=get_ethiopian_days_in_month(eth_year, eth_month) - 1)
    hijri._validate_adjustment(hijri_adjustment)

    found = {}  # (date, key) -> entry

    def add(key, kind, tags, date):
        if start <= date <= end:
            found[(date, key)] = _entry(key, kind, tags, date, lang, hijri_adjustment)

    # Days that depend on an Eid follow Kenat's Eid dates.
    no_sunnah_fast = set()
    for eid in _eid_dates('eidFitr', eth_year - 1, eth_year + 1, hijri_adjustment):
        add('ramadanEnd', 'end', _OBSERVANCE, eid - datetime.timedelta(days=1))
        add('shawwalSixStart', 'start', _SUNNAH, eid + datetime.timedelta(days=1))
        add('shawwalSixEnd', 'end', _SUNNAH, eid + datetime.timedelta(days=6))
        no_sunnah_fast.add(eid)
    for eid in _eid_dates('eidAdha', eth_year - 1, eth_year + 1, hijri_adjustment):
        add('dhulHijjahStart', 'start', _OBSERVANCE, eid - datetime.timedelta(days=9))
        add('arafah', 'day', _BOTH, eid - datetime.timedelta(days=1))
        add('dhulHijjahEnd', 'end', _OBSERVANCE, eid)
        # Eid al-Adha and the three days of Tashriq are not fast days.
        no_sunnah_fast.update(eid + datetime.timedelta(days=i) for i in range(4))

    day = start
    while day <= end:
        h = hijri.gregorian_to_hijri(day, hijri_adjustment)
        fixed = _BY_HIJRI_DATE.get((h['month'], h['day']))
        if fixed:
            add(fixed[0], fixed[1], fixed[2], day)
        # Ramadan is an obligatory fast, so Sunnah fasts are not marked in it.
        if h['month'] != 9 and day not in no_sunnah_fast:
            if h['day'] in (13, 14, 15):
                add('ayyamAlBid', 'fast', _SUNNAH, day)
            if day.weekday() in (0, 3):  # Monday, Thursday
                add('mondayThursdayFast', 'fast', _SUNNAH, day)
        day += datetime.timedelta(days=1)

    return [found[k] for k in sorted(found, key=lambda k: (k[0], k[1]))]

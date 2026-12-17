"""
Hijri (Islamic) calendar support based on the Umm al-Qura calendar.

The same month table is embedded in every Kenat port, so all of them show the
same Hijri date for a given day. It covers 1 Muharram 1343 AH (1 August 1924)
to the end of 1500 AH (October 2077). Outside that range the tabular
(arithmetic) Islamic calendar is used.

The real start of a Hijri month depends on moon sighting and can differ from
Umm al-Qura by a day or two locally. Every function takes an optional
``adjustment`` (-2..2): the number of days to shift the Hijri calendar by. With
``adjustment=-1`` the Hijri date shown for a day is the previous day's Umm
al-Qura date (the month starts one day later).
"""
import datetime

from .exceptions import InvalidInputTypeError, KenatError

UMM_AL_QURA_FIRST_YEAR = 1343
UMM_AL_QURA_LAST_YEAR = 1500
# Gregorian date of 1 Muharram 1343.
UMM_AL_QURA_FIRST_DAY = datetime.date(1924, 8, 1)
# One digit per month from Muharram 1343 to Dhu al-Hijjah 1500: month length - 28
# (so 1 = 29 days, 2 = 30 days; a few early months are 28 or 31 days long).
UMM_AL_QURA_MONTH_LENGTHS = (
    '212212220222112121212121212131202212112212211221112212212211212121221130212121222032121211212212'
    '212121112212212121212121212212122112121212212121212121212212112121221121212121212122221211211221'
    '222121121121212121212122212121212121212121212121212121212122212121202221212121212122212121212121'
    '212121212121212121212122212121221221212121212121212112121222121212112122121212121212212121221122'
    '212121211221121122212121211212122122212121212121121212121212212121212121212212112121212212211212'
    '121221212121212121212121212211212221221121212122112121212122122121212121212121212122212121221211'
    '212121212122112121212122212111212122212121211221212212112121212221211212121221212121212121221212'
    '121212121221221211212122121212112121222121211212122212121121122122212112112212212121212121212212'
    '121212121212212121211212212212121121212221212112121221221211211221222121121122122122112112122212'
    '121211212212212121211212212122121211212122212121121212212212121121222212112111222212211211122212'
    '212121121212212212112121212212122121121212212212112121221221211211222122121121122122122112121212'
    '122121212112122212121211212212212121121212212211212121212212121212121212212211212112212221121121'
    '212221212112121222121211212122122121121212122121212121212122121221121212122212112112122212211211'
    '212221212121121221221212112121221221212112121221221211212121222121121212122211212121122212121212'
    '112212122121211212122212121121122122212112112212221211211221221212121122121221212121212121212212'
    '121121221221212112121222121211211222212121121212212212112121212212121212112212212211211221212221'
    '121121221221212121121221212212112121221221211212121222121121121222122112112122122211211212212212'
    '121121212212122112121212122122121121212212212112112212221211211221221221121122121222112121212122'
    '121212112122122121211212122212121121212212212112121212212122112121212212211212112212221121121212'
    '221212112121222121211212122122112121212122121212121212121221221121121222'
)

HIJRI_MONTH_NAMES = {
    'english': [
        'Muharram', 'Safar', "Rabi' al-Awwal", "Rabi' al-Thani", 'Jumada al-Ula', 'Jumada al-Akhirah',
        'Rajab', "Sha'ban", 'Ramadan', 'Shawwal', "Dhu al-Qa'dah", 'Dhu al-Hijjah',
    ],
    'amharic': [
        'ሙሐረም', 'ሰፈር', 'ረቢዑል አወል', 'ረቢዑል አኺር', 'ጁማደል ኡላ', 'ጁማደል አኺራ',
        'ረጀብ', 'ሻዕባን', 'ረመዳን', 'ሸዋል', 'ዙልቂዕዳ', 'ዙልሒጃ',
    ],
    'arabic': [
        'محرم', 'صفر', 'ربيع الأول', 'ربيع الآخر', 'جمادى الأولى', 'جمادى الآخرة',
        'رجب', 'شعبان', 'رمضان', 'شوال', 'ذو القعدة', 'ذو الحجة',
    ],
}

_MONTH_STARTS = []  # ordinal of the first day of each Umm al-Qura month, plus the day after the last
_ordinal = UMM_AL_QURA_FIRST_DAY.toordinal()
for _digit in UMM_AL_QURA_MONTH_LENGTHS:
    _MONTH_STARTS.append(_ordinal)
    _ordinal += 28 + int(_digit)
_MONTH_STARTS.append(_ordinal)
_FIRST_ORDINAL = _MONTH_STARTS[0]
_END_ORDINAL = _MONTH_STARTS[-1]  # exclusive

# Tabular (civil) Islamic calendar, used outside the Umm al-Qura range.
_TABULAR_EPOCH = 1948440  # JDN of 1 Muharram 1 AH (16 July 622, Julian)


def _ordinal_to_jdn(ordinal):
    return ordinal + 1721425


def _tabular_to_jdn(year, month, day):
    return day + (59 * (month - 1) + 1) // 2 + 354 * (year - 1) + (3 + 11 * year) // 30 + _TABULAR_EPOCH - 1


def _tabular_from_jdn(jdn):
    year = (30 * (jdn - _TABULAR_EPOCH) + 10646) // 10631
    month = min(12, -(-(jdn - 29 - _tabular_to_jdn(year, 1, 1)) * 2 // 59) + 1)
    month = max(1, month)
    day = jdn - _tabular_to_jdn(year, month, 1) + 1
    return year, month, day


def _validate_adjustment(adjustment):
    if not isinstance(adjustment, int) or isinstance(adjustment, bool) or not -2 <= adjustment <= 2:
        raise InvalidInputTypeError('hijri', 'adjustment', 'integer from -2 to 2', adjustment)


def hijri_month_length(year, month):
    """Number of days (29 or 30) in a Hijri month."""
    if UMM_AL_QURA_FIRST_YEAR <= year <= UMM_AL_QURA_LAST_YEAR:
        return 28 + int(UMM_AL_QURA_MONTH_LENGTHS[(year - UMM_AL_QURA_FIRST_YEAR) * 12 + month - 1])
    next_year, next_month = (year + 1, 1) if month == 12 else (year, month + 1)
    return _tabular_to_jdn(next_year, next_month, 1) - _tabular_to_jdn(year, month, 1)


def _hijri_from_ordinal(ordinal):
    if _FIRST_ORDINAL <= ordinal < _END_ORDINAL:
        lo, hi = 0, len(_MONTH_STARTS) - 2
        while lo < hi:  # last month start <= ordinal
            mid = (lo + hi + 1) // 2
            if _MONTH_STARTS[mid] <= ordinal:
                lo = mid
            else:
                hi = mid - 1
        return UMM_AL_QURA_FIRST_YEAR + lo // 12, lo % 12 + 1, ordinal - _MONTH_STARTS[lo] + 1
    return _tabular_from_jdn(_ordinal_to_jdn(ordinal))


def _ordinal_from_hijri(year, month, day):
    if UMM_AL_QURA_FIRST_YEAR <= year <= UMM_AL_QURA_LAST_YEAR:
        return _MONTH_STARTS[(year - UMM_AL_QURA_FIRST_YEAR) * 12 + month - 1] + day - 1
    return _tabular_to_jdn(year, month, day) - 1721425


def gregorian_to_hijri(date, adjustment=0):
    """
    Hijri date of a Gregorian date.

    Returns:
        dict: {'year', 'month', 'day'}
    """
    _validate_adjustment(adjustment)
    year, month, day = _hijri_from_ordinal(date.toordinal() + adjustment)
    return {'year': year, 'month': month, 'day': day}


def hijri_to_gregorian(year, month, day, adjustment=0):
    """Gregorian date (datetime.date) of a Hijri date."""
    _validate_adjustment(adjustment)
    for name, value in (('year', year), ('month', month), ('day', day)):
        if not isinstance(value, int) or isinstance(value, bool):
            raise InvalidInputTypeError('hijri_to_gregorian', name, 'integer', value)
    if year < 1 or not 1 <= month <= 12 or not 1 <= day <= hijri_month_length(year, month):
        raise KenatError(f'Invalid Hijri date: {year}/{month}/{day}')
    return datetime.date.fromordinal(_ordinal_from_hijri(year, month, day) - adjustment)


def toHijri(eth_year, eth_month, eth_day, adjustment=0):
    """Hijri date of an Ethiopian date: {'year', 'month', 'day'}."""
    from .conversions import toGC
    return gregorian_to_hijri(toGC(eth_year, eth_month, eth_day), adjustment)


def fromHijri(h_year, h_month, h_day, adjustment=0):
    """Ethiopian date of a Hijri date: {'year', 'month', 'day'}."""
    from .conversions import toEC
    g = hijri_to_gregorian(h_year, h_month, h_day, adjustment)
    return toEC(g.year, g.month, g.day)


def hijri_month_name(month, lang='english'):
    names = HIJRI_MONTH_NAMES.get(lang, HIJRI_MONTH_NAMES['english'])
    return names[month - 1]


def format_hijri(hijri, lang='english'):
    """Formats a Hijri date, e.g. '1 Ramadan 1447 AH' or 'ረመዳን 1 1447'."""
    name = hijri_month_name(hijri['month'], lang)
    if lang == 'amharic':
        return f"{name} {hijri['day']} {hijri['year']}"
    if lang == 'arabic':
        return f"{hijri['day']} {name} {hijri['year']} هـ"
    return f"{hijri['day']} {name} {hijri['year']} AH"


# snake_case names
to_hijri = toHijri
from_hijri = fromHijri

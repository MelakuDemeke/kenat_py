from .exceptions import GeezConverterError

# A dictionary holding the Ethiopic numeral symbols
SYMBOLS = {
    'ones': ['', '፩', '፪', '፫', '፬', '፭', '፮', '፯', '፰', '፱'],
    'tens': ['', '፲', '፳', '፴', '፵', '፶', '፷', '፸', '፹', '፺'],
    'hundred': '፻',
    'ten_thousand': '፼'
}

def toGeez(input_num):
    """
    Converts a natural number to an Ethiopic numeral string.
    
    Args:
        input_num (int or str): The positive integer to convert.

    Returns:
        str: The Ethiopic numeral string.
        
    Raises:
        GeezConverterError: If the input is not a valid non-negative integer.
    """
    if not isinstance(input_num, (int, float, str)) or isinstance(input_num, bool):
        raise GeezConverterError("Input must be a number or a string.")

    try:
        as_number = float(input_num) if isinstance(input_num, str) else input_num
    except (ValueError, TypeError):
        raise GeezConverterError("Input must be a non-negative integer.")

    # Mirrors JS's Number.isInteger: reject non-integer-valued floats (e.g. 3.7),
    # but accept integer-valued floats (e.g. 3.0) same as an int.
    if isinstance(as_number, float) and not as_number.is_integer():
        raise GeezConverterError("Input must be a non-negative integer.")

    num = int(as_number)
    if num < 0:
        raise GeezConverterError("Input must be a non-negative integer.")

    if num == 0:
        return '0'  # Ge'ez doesn't traditionally have a zero, but useful for modern contexts.

    # Helper for numbers 1-99
    def convert_below_100(n):
        if n <= 0:
            return ''
        tens_digit = n // 10
        ones_digit = n % 10
        return SYMBOLS['tens'][tens_digit] + SYMBOLS['ones'][ones_digit]

    if num < 100:
        return convert_below_100(num)

    if num == 100:
        return SYMBOLS['hundred']

    if num < 10000:
        hundreds = num // 100
        remainder = num % 100
        # For 101, it's ፻፩. If the hundred part is 1, don't add a prefix.
        hundred_part = (convert_below_100(hundreds) if hundreds > 1 else '') + SYMBOLS['hundred']
        return hundred_part + convert_below_100(remainder)

    # For numbers >= 10000, use recursion
    ten_thousand_part = num // 10000
    remainder = num % 10000
    
    # If the ten-thousand part is 1, no prefix is needed (e.g., ፼, not ፩፼)
    ten_thousand_geez = (toGeez(ten_thousand_part) if ten_thousand_part > 1 else '') + SYMBOLS['ten_thousand']
    
    return ten_thousand_geez + (toGeez(remainder) if remainder > 0 else '')

def toArabic(geez_str):
    """
    Converts a Ge'ez numeral string to its Arabic numeral equivalent.

    Args:
        geez_str (str): The Ge'ez numeral string.

    Returns:
        int: The Arabic numeral.

    Raises:
        GeezConverterError: If the input is not a valid Ge'ez numeral string.
    """
    if not isinstance(geez_str, str):
        raise GeezConverterError('Input must be a non-empty string.')
    if not geez_str.strip():
        return 0

    reverse_map = {char: i for i, char in enumerate(SYMBOLS['ones']) if char}
    reverse_map.update({char: i * 10 for i, char in enumerate(SYMBOLS['tens']) if char})
    reverse_map[SYMBOLS['hundred']] = 100

    for char in geez_str:
        if char not in reverse_map and char != SYMBOLS['ten_thousand']:
            raise GeezConverterError(f"Unknown Ge'ez numeral: {char}")

    def parse_below_10000(segment):
        current_number = 0
        processed_orders = set()
        for char in segment:
            value = reverse_map[char]
            if value == 100:
                # A standalone ፻ means one hundred.
                current_number = (current_number or 1) * value
                processed_orders = set()
            else:
                order = 10 if value % 10 == 0 else 1
                if order in processed_orders:
                    raise GeezConverterError(f"Invalid Ge'ez numeral sequence near {char} in {geez_str}")
                processed_orders.add(order)
                current_number += value
        return current_number

    def parse(segment):
        # ፼ multiplies everything before it by 10000, so ፼፼ is 10^8. Split at the
        # last ፼: the part after it is below 10000; the part before it (empty
        # means 1) is parsed the same way and multiplied.
        split = segment.rfind(SYMBOLS['ten_thousand'])
        if split == -1:
            return parse_below_10000(segment)
        head = segment[:split]
        return (parse(head) if head else 1) * 10000 + parse_below_10000(segment[split + 1:])

    return parse(geez_str)
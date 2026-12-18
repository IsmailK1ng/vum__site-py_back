"""
Расчёт лизинга — одна формула для бота (handlers/leasing.py) и мини-аппа.

Ставки, взносы и сроки меняются только здесь: мини-апп получает их
с сервера, поэтому цифры в чате и в приложении не разойдутся.
"""

RATES        = {24: 0.22, 36: 0.23, 48: 0.26, 60: 0.265}
DOWN_OPTIONS = [0, 30, 40, 50, 60]
TERM_OPTIONS = [12, 18, 24, 36, 48, 60]
EXTRA_SHARE  = 0.005  # разовая надбавка к сумме финансирования


def get_rate(term: int) -> float:
    for months in sorted(RATES):
        if term <= months:
            return RATES[months]
    return RATES[60]


def calculate(price: int, down_pct: int, term: int) -> dict:
    annual_rate  = get_rate(term)
    down_payment = round(price * down_pct / 100)
    financing    = price - down_payment
    extra        = round(financing * EXTRA_SHARE)
    total        = financing + extra

    if total == 0:
        return {
            'price': price, 'down_payment': 0, 'down_pct': 0,
            'financing': 0, 'monthly_payment': 0, 'total_payment': 0,
            'annual_rate': annual_rate, 'term': term,
        }

    mr      = annual_rate / 12
    k       = (mr * (1 + mr) ** term) / ((1 + mr) ** term - 1)
    monthly = round(total * k)

    return {
        'price':           price,
        'down_payment':    down_payment,
        'down_pct':        down_pct,
        'financing':       total,
        'monthly_payment': monthly,
        'total_payment':   monthly * term,
        'annual_rate':     annual_rate,
        'term':            term,
    }

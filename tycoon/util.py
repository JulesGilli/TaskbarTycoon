import math

SUFFIXES = ["", "K", "M", "B", "T", "Qa", "Qi", "Sx", "Sp", "Oc", "No", "Dc"]


def fmt(n):
    if n < 0:
        return "-" + fmt(-n)
    if n < 10:
        return f"{n:.1f}".rstrip("0").rstrip(".") if n != int(n) else str(int(n))
    if n < 1000:
        return str(int(n))
    e = int(math.log10(n) // 3)
    if e >= len(SUFFIXES):
        return f"{n:.2e}"
    v = n / 10 ** (3 * e)
    s = f"{v:.2f}" if v < 10 else f"{v:.1f}" if v < 100 else f"{v:.0f}"
    return s + SUFFIXES[e]


def fmt_mult(m):
    return f"x{m:.2f}" if m < 1000 else "x" + fmt(m)


def fmt_time(t):
    t = int(t)
    h, m = divmod(t // 60, 60)
    return f"{h} h {m:02d}" if h else f"{m} min"

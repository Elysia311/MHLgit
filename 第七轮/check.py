"""Small synthetic checks for record linkage decisions and paired increments."""
from collections import Counter
from decimal import Decimal as D


def classify(ref, action, selected=None):
    if action not in ("recommend", "absent", "hold"):
        raise ValueError("invalid action")
    if (action == "recommend") != bool(selected):
        raise ValueError("inconsistent decision")
    if ref == "UNKNOWN":
        return "U"
    if action == "recommend":
        if ref is None:
            return "C3"
        return "C1" if selected == ref else "C2"
    if action == "absent":
        return "C5" if ref is None else "C4"
    return "C7" if ref is None else "C6"


def ratio(n, d):
    return n / d if d else None


def increment(current, previous):
    return None if previous is None else current - previous


if __name__ == "__main__":
    rows = [("a", "recommend", "a"), ("b", "recommend", "c"),
            (None, "recommend", "d"), ("e", "absent"), (None, "absent"),
            ("f", "hold"), (None, "hold"), ("UNKNOWN", "hold")]
    c = Counter(classify(*r) for r in rows)
    assert c == Counter("C1 C2 C3 C4 C5 C6 C7 U".split())
    assert ratio(0, 0) is None
    assert ratio(c["C2"] + c["C3"], c["C1"] + c["C2"] + c["C3"]) == 2 / 3
    assert ratio(c["C3"], c["C3"] + c["C5"] + c["C7"]) == 1 / 3
    assert increment(D("12"), None) is None
    now = [D("15.0"), D("15.2")]
    old = [D("14.8"), D("14.2")]
    a = [increment(y, x) for y, x in zip(now, old)]
    b = [increment(y, x) for y, x in zip(now, reversed(old))]
    assert sum(a) == sum(b) and a[0] < a[1] and b[0] > b[1]
    assert [v - u for u, v in zip(a, b)] == [D("0.6"), D("-0.6")]
    print("Synthetic checks passed")

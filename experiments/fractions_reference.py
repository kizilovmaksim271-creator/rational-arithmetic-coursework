from fractions import Fraction as F
from timeit import timeit

def root():                                   # метод Ньютона (1.9), eps = 10^-30
    r, eps, x = F(2), F(1, 10**30), F(2)
    while True:
        y = (x + r / x) / 2
        if abs(y - x) < eps:
            return y
        x = y

CASES = {
    "0,1 + 0,2":        (lambda: F(1, 10) + F(1, 5), 2000),
    "сумма 0,1 x 1000": (lambda: sum([F(1, 10)] * 1000, F(0)), 20),
    "(1 + 10^-16) - 1": (lambda: F(10**16 + 1, 10**16) - 1, 2000),
    "корень из 2":      (root, 50),
    "сумма 1/i":        (lambda: sum(F(1, i) for i in range(1, 201)), 20),
}
for name, (func, count) in CASES.items():
    print(name, round(timeit(func, number=count) / count * 1e6, 2), "мкс")

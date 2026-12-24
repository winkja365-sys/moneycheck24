#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
돈체크24 — 2027 월급 실수령액·4대보험 비교기 검증 스크립트

1) salary.js 계산 엔진을 QuickJS 로 실행해 독립 구현(Python)과 대조
   - 공식 수치(요율·최저임금·기준소득월액 상·하한) 확인
   - 근로소득 간이세액표(별표 2, 개정 2026.2.27.) 무결성 + 공식 앵커 + 독립 산식 대조
   - 핵심 연봉(최저임금, 3,000만, 5,000만, 8,000만, 1억)과 경계값(0/음수/NaN) 검증
   - 무작위 300건 JS ↔ Python 완전 일치
2) index.html 정적 검증(태그·SEO·JSON-LD·AdSense 슬롯·링크) + 가짜 DOM 렌더링 점검

실행: python3 tests/verify_salary.py
필요: pip install quickjs
"""
import json
import math
import os
import random
import re
import sys
from html.parser import HTMLParser

try:
    import quickjs
except ImportError:
    print("quickjs 패키지가 필요합니다: pip install quickjs")
    sys.exit(2)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SALARY_JS = os.path.join(ROOT, "salary.js")
INDEX_HTML = os.path.join(ROOT, "index.html")
FIXTURE = os.path.join(HERE, "fixtures", "withholding_table_2026.json")

PASS = 0
FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  [PASS] %s" % name)
    else:
        FAIL += 1
        print("  [FAIL] %s %s" % (name, str(detail)[:300]))


# ===========================================================================
# QuickJS 로 salary.js 로드
# ===========================================================================
with open(SALARY_JS, "r", encoding="utf-8") as f:
    js_src = f.read()
with open(FIXTURE, "r", encoding="utf-8") as f:
    FIX = json.load(f)

ctx = quickjs.Context()
ctx.eval(js_src)
ctx.eval("var S = (typeof module === 'object' && module.exports) ? module.exports : SalaryCalc2027;")


def js_call(fn, *args):
    payload = json.dumps(list(args), ensure_ascii=False)
    out = ctx.eval("JSON.stringify(S.%s.apply(null, %s))" % (fn, payload))
    return json.loads(out)


def js_calc(inp):
    return json.loads(ctx.eval("JSON.stringify(S.calculate(%s))" % json.dumps(inp, ensure_ascii=False)))


# ===========================================================================
# 독립 Python 참조 구현 (salary.js 와 별도로 작성)
# ===========================================================================
RATES = {
    2026: dict(nps=0.0475, nps_min=410000, nps_max=6590000, health=0.03595, ltc=0.009448,
               emp=0.009, emp_raised=0.009, hourly=10320, monthly=2156880),
    2027: dict(nps=0.0500, nps_min=410000, nps_max=6590000, health=0.03595, ltc=0.009994,
               emp=0.009, emp_raised=0.010, hourly=10700, monthly=2236300),
}
MEAL_LIMIT = 200000
AT10000 = FIX["at10000"]
ROWS = FIX["rows"]
STARTS = [r[0] * 1000 for r in ROWS]


def py_floor_won(x):
    return math.floor(x + 1e-6)


def py_floor10(x):
    return math.floor((x + 1e-6) / 10) * 10


def py_special_deduction_approx(g, family):
    """별표 2 비고 1의 '특별소득공제 및 특별세액공제 중 일부' 산식 (독립 대조용)"""
    if family == 1:
        if g <= 30_000_000:
            return 3_100_000 + g * 0.04
        if g <= 45_000_000:
            return 3_100_000 + g * 0.04 - (g - 30_000_000) * 0.05
        if g <= 70_000_000:
            return 3_100_000 + g * 0.015
        if g <= 120_000_000:
            return 3_100_000 + g * 0.005
    elif family == 2:
        if g <= 30_000_000:
            return 3_600_000 + g * 0.04
        if g <= 45_000_000:
            return 3_600_000 + g * 0.04 - (g - 30_000_000) * 0.05
        if g <= 70_000_000:
            return 3_600_000 + g * 0.02
        if g <= 120_000_000:
            return 3_600_000 + g * 0.01
    else:
        if g <= 30_000_000:
            return 5_000_000 + g * 0.07
        if g <= 45_000_000:
            return 5_000_000 + g * 0.07 - (g - 30_000_000) * 0.05
        if g <= 70_000_000:
            return 5_000_000 + g * 0.05
        if g <= 120_000_000:
            return 5_000_000 + g * 0.03
    return 0


def py_earned_deduction(g):
    if g <= 5_000_000:
        d = g * 0.70
    elif g <= 15_000_000:
        d = 3_500_000 + (g - 5_000_000) * 0.40
    elif g <= 45_000_000:
        d = 7_500_000 + (g - 15_000_000) * 0.15
    elif g <= 100_000_000:
        d = 12_000_000 + (g - 45_000_000) * 0.05
    else:
        d = 14_750_000 + (g - 100_000_000) * 0.02
    return min(d, 20_000_000, g)


def py_calc_tax(base):
    brackets = [
        (14_000_000, 0, 0.06, 0),
        (50_000_000, 840_000, 0.15, 14_000_000),
        (88_000_000, 6_240_000, 0.24, 50_000_000),
        (150_000_000, 15_360_000, 0.35, 88_000_000),
        (300_000_000, 37_060_000, 0.38, 150_000_000),
        (500_000_000, 94_060_000, 0.40, 300_000_000),
        (1_000_000_000, 174_060_000, 0.42, 500_000_000),
        (float("inf"), 384_060_000, 0.45, 1_000_000_000),
    ]
    for up, b, r, o in brackets:
        if base <= up:
            return b + max(0, base - o) * r
    return 0


def py_earned_tax_credit(x, g):
    c = 0.55 * x if x <= 1_300_000 else 715_000 + 0.30 * (x - 1_300_000)
    if g <= 33_000_000:
        lim = 740_000
    elif g <= 70_000_000:
        lim = max(660_000, 740_000 - (g - 33_000_000) * 0.008)
    elif g <= 120_000_000:
        lim = max(500_000, 660_000 - (g - 70_000_000) * 0.5)
    else:
        lim = max(200_000, 500_000 - (g - 120_000_000) * 0.5)
    return min(c, lim)


def py_approx_table_tax(monthly_wage, family):
    """간이세액표 산식을 독립 구현한 근사치(정확한 표와 오차 확인용)"""
    g = ((monthly_wage + 500) // 1000) * 1000 * 12  # 구간 중간값(천원) × 12 근사
    base = g - py_earned_deduction(g) - 1_500_000 * family - py_special_deduction_approx(g, family) - g * 0.0475
    x = py_calc_tax(max(0, base))
    t = max(0, x - py_earned_tax_credit(x, g))
    return t / 12


def py_table_tax(x, family):
    """공식 별표 2 데이터(테스트 픽스처)를 독립적으로 조회"""
    if x < 770000:
        return 0
    f = max(1, min(11, int(family)))
    if x >= 10_000_000:
        ex = x - 10_000_000
        base = AT10000[f - 1]
        if ex <= 4_000_000:
            add = 25_000 + ex * 0.98 * 0.35
        elif ex <= 18_000_000:
            add = 1_397_000 + (ex - 4_000_000) * 0.98 * 0.38
        elif ex <= 20_000_000:
            add = 6_610_600 + (ex - 18_000_000) * 0.98 * 0.40
        elif ex <= 35_000_000:
            add = 7_394_600 + (ex - 20_000_000) * 0.40
        elif ex <= 77_000_000:
            add = 13_394_600 + (ex - 35_000_000) * 0.42
        else:
            add = 31_034_600 + (ex - 77_000_000) * 0.45
        return py_floor_won(base + add)
    lo, hi = 0, len(STARTS) - 1
    found = 0
    while lo <= hi:
        mid = (lo + hi) // 2
        if STARTS[mid] <= x:
            found = mid
            lo = mid + 1
        else:
            hi = mid - 1
    return ROWS[found][2][f - 1]


def py_child_deduction(children):
    c = int(max(0, children))
    if c <= 0:
        return 0
    if c == 1:
        return 20830
    if c == 2:
        return 45830
    return 45830 + (c - 2) * 33330


def py_withholding(x, family, children, ratio_pct):
    base = py_table_tax(x, family)
    child = min(base, py_child_deduction(children))
    adjusted = base - child
    ratio = 0.8 if ratio_pct == 80 else (1.2 if ratio_pct == 120 else 1.0)
    tax = py_floor10(adjusted * ratio)
    local = py_floor_won(tax * 0.10)
    return dict(tableTax=base, childDeduction=child, adjustedTax=adjusted, incomeTax=tax, localTax=local)


def py_insurance(x, year, emp_raise=False):
    r = RATES[year]
    if x <= 0:
        return dict(npsBase=0, nps=0, health=0, ltc=0, employment=0, total=0)
    base = (int(x) // 1000) * 1000
    base = max(r["nps_min"], min(r["nps_max"], base))
    nps = py_floor_won(base * r["nps"])
    health = py_floor_won(x * r["health"])
    ltc = py_floor_won(x * r["ltc"] / 2)
    emp_rate = r["emp_raised"] if (year == 2027 and emp_raise) else r["emp"]
    emp = py_floor_won(x * emp_rate)
    return dict(npsBase=base, nps=nps, health=health, ltc=ltc, employment=emp,
                total=nps + health + ltc + emp)


def py_calc(mode, amount, meal, family, children, ratio_pct, emp_raise=False):
    amount = max(0, amount if isinstance(amount, (int, float)) else 0)
    monthly = int(math.floor(amount / 12 + 0.5)) if mode == "annual" else int(math.floor(amount + 0.5))
    non_tax = min(max(0, meal), MEAL_LIMIT)
    if monthly <= 0:
        non_tax = 0
    taxable = max(0, monthly - non_tax)
    family = max(1, min(11, int(family)))
    children = max(0, int(children))
    out = {"monthlyGross": monthly, "nonTaxable": non_tax, "taxable": taxable}
    for year in (2026, 2027):
        ins = py_insurance(taxable, year, emp_raise)
        wh = py_withholding(taxable, family, children, ratio_pct)
        total = ins["total"] + wh["incomeTax"] + wh["localTax"]
        out[year] = dict(ins, **wh, totalDeduction=total, net=monthly - total, annualNet=(monthly - total) * 12)
    return out


# ===========================================================================
print("### 1. 공식 수치(RULES) 확인 — 확인일 2026-12-24")
# ===========================================================================
rules = js_call("RULES" if False else "_getRows")  # placeholder to keep call style
rules = json.loads(ctx.eval("JSON.stringify(S.RULES)"))
y26, y27 = rules["years"]["2026"], rules["years"]["2027"]
check("국민연금 2026년 4.75% → 2027년 5.0%", abs(y26["npsRate"] - 0.0475) < 1e-9 and abs(y27["npsRate"] - 0.0500) < 1e-9)
check("건강보험 2026·2027년 3.595% 동결", abs(y26["healthRate"] - 0.03595) < 1e-9 and abs(y27["healthRate"] - 0.03595) < 1e-9)
check("장기요양 0.9448% → 0.9994%", abs(y26["ltcRate"] - 0.009448) < 1e-9 and abs(y27["ltcRate"] - 0.009994) < 1e-9)
check("고용보험 0.9% 유지(인상안 1.0%는 옵션)", abs(y26["employmentRate"] - 0.009) < 1e-9 and abs(y27["employmentRate"] - 0.009) < 1e-9 and abs(y27["employmentRaisedRate"] - 0.010) < 1e-9)
check("기준소득월액 41만~659만원", y26["npsMinBase"] == 410000 and y26["npsMaxBase"] == 6590000 and y27["npsMinBase"] == 410000 and y27["npsMaxBase"] == 6590000)
check("최저임금 2026년 10,320원/2,156,880원", y26["minWageHourly"] == 10320 and y26["minWageMonthly"] == 2156880 and y26["minWageHourly"] * 209 == y26["minWageMonthly"])
check("최저임금 2027년 10,700원/2,236,300원", y27["minWageHourly"] == 10700 and y27["minWageMonthly"] == 2236300 and y27["minWageHourly"] * 209 == y27["minWageMonthly"])
check("비과세 식대 한도 20만원·지방소득세 10%", rules["nonTaxableMealLimit"] == 200000 and abs(rules["localIncomeTaxRate"] - 0.10) < 1e-9)
check("기준 확인일 2026-12-24", rules["verifiedOn"] == "2026-12-24")

# ===========================================================================
print("\n### 2. 근로소득 간이세액표(별표 2, 개정 2026.2.27.) 무결성")
# ===========================================================================
rows_js = json.loads(ctx.eval("JSON.stringify(S._getRows())"))
check("표 행 수 646개", len(rows_js) == 646 and len(ROWS) == 646, "%d / %d" % (len(rows_js), len(ROWS)))
check("구간 770천원~10,000천원 연속", rows_js[0]["start"] == 770 and ROWS[-1][1] == 10000 and all(rows_js[i]["start"] == ROWS[i][0] for i in range(len(ROWS))))
contiguous = all(ROWS[i][0] == ROWS[i - 1][1] for i in range(1, len(ROWS)))
check("구간 경계 빈틈 없음", contiguous)
vals_match = all(rows_js[i]["vals"] == ROWS[i][2] for i in range(len(ROWS)))
check("JS 표 데이터 = 공식 별표 2 픽스처", vals_match)
mono = all(ROWS[i][2][j] <= ROWS[i][2][j - 1] for i in range(len(ROWS)) for j in range(1, 11))
check("가족 수가 늘수록 세액 비증가", mono)

anchors = [
    (4000, 1, 195960), (4000, 4, 91670), (3500, 4, 49340), (3000, 1, 74350),
    (5000, 1, 335470), (6000, 1, 505900), (8000, 1, 959500),
]
ok_anchor = True
for start_thousand, fam, expected in anchors:
    wage = start_thousand * 1000
    got = js_call("tableTax", wage, fam)
    if got != expected:
        ok_anchor = False
        print("    anchor mismatch", start_thousand, fam, got, expected)
check("공식 앵커 7건 일치(4,000천원 1명 195,960원·4명 91,670원 등)", ok_anchor)
check("10,000천원 1명 = 1,507,400원", js_call("tableTax", 10000000, 1) == 1507400)
check("770,000원 미만 = 0원", js_call("tableTax", 769999, 1) == 0 and js_call("tableTax", 770000, 1) == 0)

# 모든 행 시작·끝 경계 + 무작위 1,200건 JS ↔ Python 조회 일치
mismatch = []
for r in ROWS:
    for x in (r[0] * 1000, r[1] * 1000 - 1):
        for fam in (1, 3, 6, 11):
            a = js_call("tableTax", x, fam)
            b = py_table_tax(x, fam)
            if a != b:
                mismatch.append((x, fam, a, b))
rnd = random.Random(20261224)
for _ in range(1200):
    x = rnd.randint(0, 120_000_000)
    fam = rnd.randint(1, 11)
    if js_call("tableTax", x, fam) != py_table_tax(x, fam):
        mismatch.append((x, fam))
check("전 구간 경계·무작위 1,200건 표 조회 JS = Python", not mismatch, str(mismatch[:3]))

# 공식 산식 근사와의 오차 (표가 산식을 반영하는지 sanity)
worst = 0.0
worst_case = None
for a, b, v in ROWS:
    if a < 1000:
        continue
    mid = (a + b) / 2 * 1000
    for fam in (1, 2, 3, 4, 6, 11):
        off = v[fam - 1]
        if off <= 0:
            continue
        ap = py_approx_table_tax(mid, fam)
        rel = abs(ap - off) / off
        if rel > worst:
            worst, worst_case = rel, (a, fam, off, round(ap))
check("공식 산식 근사가 표와 같은 자릿수(±30% 이내)", worst <= 0.30, "worst=%.3f%% %s" % (worst * 100, worst_case))

# 고소득 구간(월 1,000만원 초과) 계산식 연속성
hi_checks = [
    (10_000_000, AT10000[0]),
    (14_000_000, AT10000[0] + 1_397_000),
    (28_000_000, AT10000[0] + 6_610_600),
    (30_000_000, AT10000[0] + 7_394_600),
    (45_000_000, AT10000[0] + 13_394_600),
    (87_000_000, AT10000[0] + 31_034_600),
    (90_000_000, AT10000[0] + 31_034_600 + 3_000_000 * 0.45),
]
ok_hi = True
for wage, expected in hi_checks:
    got = js_call("tableTax", wage, 1)
    exp = py_floor_won(expected)
    if got != exp:
        ok_hi = False
        print("    high mismatch", wage, got, exp)
check("월 1,000만원 초과 구간식·경계 연속성", ok_hi)

# 자녀 공제·원천징수 비율
w = js_call("withholdingTax", 49340 * 0 + 3500000, 4, 2, 100)
check("3,500천원·4명·자녀 2명 → 49,340−45,830=3,510원", w["tableTax"] == 49340 and w["childDeduction"] == 45830 and w["incomeTax"] == 3510)
w1 = js_call("withholdingTax", 3500000, 4, 1, 80)
check("자녀 1명(20,830)·80% → 28,510×0.8=22,800원(10원 절사)", w1["incomeTax"] == 22800 and w1["localTax"] == 2280)
w2 = js_call("withholdingTax", 3500000, 4, 1, 120)
check("자녀 1명·120% → 28,510×1.2=34,210원", w2["incomeTax"] == 34210)
w3 = js_call("withholdingTax", 5000000, 4, 3, 100)
check("자녀 3명 → 45,830+33,330=79,160원 공제", w3["childDeduction"] == 79160 and w3["incomeTax"] == 219100 - 79160)
w4 = js_call("withholdingTax", 1200000, 1, 2, 100)
check("세액보다 자녀 공제가 크면 0원(음수 방지)", w4["incomeTax"] == 0)

# ===========================================================================
print("\n### 3. 4대보험료(근로자 부담) — 독립 Python 대조")
# ===========================================================================
ins_cases = [0, 100000, 300000, 409999, 410000, 500000, 1000000, 2300000, 3000000,
             5000000, 6589999, 6590000, 6590001, 7000000, 8133333, 10000000, 20000000]
ins_bad = []
for x in ins_cases:
    for year in (2026, 2027):
        for emp_raise in (False, True):
            if year == 2026 and emp_raise:
                continue
            got = js_call("insuranceFor", x, year, {"employmentRaise2027": emp_raise})
            exp = py_insurance(x, year, emp_raise)
            for k in ("npsBase", "nps", "health", "ltc", "employment", "total"):
                if got[k] != exp[k]:
                    ins_bad.append((x, year, emp_raise, k, got[k], exp[k]))
check("보험료 17개 경계×연도 JS = Python", not ins_bad, str(ins_bad[:3]))
for _ in range(500):
    x = rnd.randint(1, 30_000_000)
    year = rnd.choice([2026, 2027])
    g = js_call("insuranceFor", x, year, {})
    e = py_insurance(x, year, False)
    if any(g[k] != e[k] for k in ("npsBase", "nps", "health", "ltc", "employment", "total")):
        ins_bad.append((x, year, g, e))
check("보험료 무작위 500건 JS = Python", not ins_bad, str(ins_bad[:2]))
check("국민연금 상한: 과세 700만원 → 659만원×4.75%=313,025 / 5.0%=329,500",
      js_call("insuranceFor", 7000000, 2026, {})["nps"] == 313025 and js_call("insuranceFor", 7000000, 2027, {})["nps"] == 329500)
check("국민연금 하한: 과세 30만원 → 41만원×4.75%=19,475", js_call("insuranceFor", 300000, 2026, {})["nps"] == 19475)
check("장기요양 300만원: 14,172원 → 14,991원",
      js_call("insuranceFor", 3000000, 2026, {})["ltc"] == 14172 and js_call("insuranceFor", 3000000, 2027, {})["ltc"] == 14991)
check("건강보험 300만원: 107,850원(양년 동일)", js_call("insuranceFor", 3000000, 2026, {})["health"] == 107850 and js_call("insuranceFor", 3000000, 2027, {})["health"] == 107850)
check("고용보험 300만원: 27,000원 → 인상안 30,000원",
      js_call("insuranceFor", 3000000, 2027, {})["employment"] == 27000 and js_call("insuranceFor", 3000000, 2027, {"employmentRaise2027": True})["employment"] == 30000)

# ===========================================================================
print("\n### 4. 핵심 연봉·경계값 — calculate() JS ↔ 독립 Python 완전 일치")
# ===========================================================================
key_cases = [
    ("2027 최저임금 월급", dict(mode="monthly", amount=2236300, nonTaxableMonthly=200000, familyCount=1, children=0, ratioPct=100)),
    ("2026 최저임금 월급", dict(mode="monthly", amount=2156880, nonTaxableMonthly=200000, familyCount=1, children=0, ratioPct=100)),
    ("연봉 3,000만", dict(mode="annual", amount=30000000, nonTaxableMonthly=200000, familyCount=1, children=0, ratioPct=100)),
    ("연봉 5,000만", dict(mode="annual", amount=50000000, nonTaxableMonthly=200000, familyCount=1, children=0, ratioPct=100)),
    ("연봉 8,000만", dict(mode="annual", amount=80000000, nonTaxableMonthly=200000, familyCount=1, children=0, ratioPct=100)),
    ("연봉 1억", dict(mode="annual", amount=100000000, nonTaxableMonthly=200000, familyCount=1, children=0, ratioPct=100)),
    ("연봉 3,000만·식대 0", dict(mode="annual", amount=30000000, nonTaxableMonthly=0, familyCount=1, children=0, ratioPct=100)),
    ("연봉 3,000만·식대 30만(한도 20만)", dict(mode="annual", amount=30000000, nonTaxableMonthly=300000, familyCount=1, children=0, ratioPct=100)),
    ("연봉 5,000만·4명·자녀2·80%", dict(mode="annual", amount=50000000, nonTaxableMonthly=200000, familyCount=4, children=2, ratioPct=80)),
    ("연봉 5,000만·4명·자녀2·120%", dict(mode="annual", amount=50000000, nonTaxableMonthly=200000, familyCount=4, children=2, ratioPct=120)),
    ("연봉 7,000만·2명·고용보험 인상안", dict(mode="annual", amount=70000000, nonTaxableMonthly=200000, familyCount=2, children=0, ratioPct=100, employmentRaise2027=True)),
    ("월급 300만·본인1명", dict(mode="monthly", amount=3000000, nonTaxableMonthly=0, familyCount=1, children=0, ratioPct=100)),
]
keys = ("npsBase", "nps", "health", "ltc", "employment", "incomeTax", "localTax", "totalDeduction", "net", "annualNet")
bad = []
for name, inp in key_cases:
    r = js_calc(inp)
    p = py_calc(inp.get("mode"), inp.get("amount"), inp.get("nonTaxableMonthly", 200000),
                inp.get("familyCount", 1), inp.get("children", 0), inp.get("ratioPct", 100),
                inp.get("employmentRaise2027", False))
    if (r["inputs"]["monthlyGross"], r["inputs"]["nonTaxable"], r["inputs"]["taxable"]) != (p["monthlyGross"], p["nonTaxable"], p["taxable"]):
        bad.append((name, "inputs", r["inputs"], p))
    for i, year in enumerate((2026, 2027)):
        yj = r["y%d" % year]
        for k in keys:
            if yj[k] != p[year][k]:
                bad.append((name, year, k, yj[k], p[year][k]))
    for k in ("nps", "health", "ltc", "employment", "incomeTax", "localTax", "totalDeduction", "net", "annualNet"):
        if r["diff"][k] != r["y2027"][k] - r["y2026"][k]:
            bad.append((name, "diff", k))
check("핵심 12개 케이스 × 2개년 전체 필드 일치", not bad, str(bad[:3]))

r30 = js_calc(key_cases[2][1])
check("연봉 3,000만: 2026년 2,244,424원 → 2027년 2,238,046원 (월 −6,378원, 연 −76,536원)",
      (r30["y2026"]["net"], r30["y2027"]["net"], r30["diff"]["net"], r30["diff"]["annualNet"]) == (2244424, 2238046, -6378, -76536))
r50 = js_calc(key_cases[3][1])
check("연봉 5,000만: 2026년 3,571,561원 → 2027년 3,560,563원 (월 −10,998원)",
      (r50["y2026"]["net"], r50["y2027"]["net"], r50["diff"]["net"]) == (3571561, 3560563, -10998))
r80 = js_calc(key_cases[4][1])
check("연봉 8,000만: 2026년 5,367,055원 → 2027년 5,349,125원 (월 −17,930원)",
      (r80["y2026"]["net"], r80["y2027"]["net"], r80["diff"]["net"]) == (5367055, 5349125, -17930))
r100 = js_calc(key_cases[5][1])
check("연봉 1억: 2026년 6,530,903원 → 2027년 6,512,207원 (월 −18,696원, 연 −224,352원)",
      (r100["y2026"]["net"], r100["y2027"]["net"], r100["diff"]["net"], r100["diff"]["annualNet"]) == (6530903, 6512207, -18696, -224352))
check("연봉 1억: 국민연금 상한 적용(313,025원 → 329,500원)", r100["y2026"]["nps"] == 313025 and r100["y2027"]["nps"] == 329500)

# 경계값: 0 / 음수 / NaN / 숫자 아닌 문자열
edge_bad = []
for inp in (
    dict(mode="annual", amount=0),
    dict(mode="annual", amount=-5000000),
    dict(mode="annual", amount="abc"),
    dict(mode="annual", amount=None),
    dict(mode="monthly", amount=0),
    dict(),
):
    r = js_calc(inp)
    vals = [r["y2026"][k] for k in keys] + [r["y2027"][k] for k in keys] + [r["diff"][k] for k in ("net", "annualNet")]
    if r["valid"] is not False or any((not isinstance(v, (int, float))) or v != 0 for v in vals):
        edge_bad.append((inp, r["valid"], vals[:4]))
check("경계값 0·음수·NaN은 모두 0으로 처리(유효하지 않음)", not edge_bad, str(edge_bad[:2]))
rneg = js_calc(dict(mode="annual", amount=0))
check("amount 0 result.valid=false", rneg["valid"] is False)

# 무작위 300건
bad = []
for _ in range(300):
    mode = rnd.choice(["annual", "monthly"])
    if mode == "annual":
        amount = rnd.randint(0, 200_000_000)
    else:
        amount = rnd.randint(0, 15_000_000)
    meal = rnd.choice([0, 100000, 200000, 250000, rnd.randint(0, 300000)])
    fam = rnd.randint(1, 11)
    ch = rnd.randint(0, 5)
    ratio = rnd.choice([80, 100, 120])
    raise_ = rnd.choice([True, False])
    inp = dict(mode=mode, amount=amount, nonTaxableMonthly=meal, familyCount=fam, children=ch,
               ratioPct=ratio, employmentRaise2027=raise_)
    r = js_calc(inp)
    p = py_calc(mode, amount, meal, fam, ch, ratio, raise_)
    for year in (2026, 2027):
        for k in keys:
            if r["y%d" % year][k] != p[year][k]:
                bad.append((inp, year, k, r["y%d" % year][k], p[year][k]))
                break
check("무작위 300건 JS = Python (전 필드)", not bad, str(bad[:2]))

# ===========================================================================
print("\n### 5. 요약표·최저임금 비교")
# ===========================================================================
summary = js_call("summaryTable")
check("요약표 12행", len(summary) == 12, str(len(summary)))
shorts = [x["short"] for x in summary]
check("요약표 구성: 최저임금·2,500만~1억(500만 단위)", shorts == ["최저임금", "2,500만", "3,000만", "3,500만", "4,000만", "4,500만", "5,000만", "6,000만", "7,000만", "8,000만", "9,000만", "1억"], str(shorts))
check("요약표 모든 행 2027년 < 2026년, 차액 = 두 값의 차", all(x["net2027"] < x["net2026"] and x["diffMonthly"] == x["net2027"] - x["net2026"] and x["diffAnnual"] == x["diffMonthly"] * 12 for x in summary))
s3 = [x for x in summary if x["short"] == "3,000만"][0]
check("요약표 3,000만 행 = 2,244,424 / 2,238,046", s3["net2026"] == 2244424 and s3["net2027"] == 2238046)
mw = js_call("minWageComparison")
check("최저임금 비교: 2026 1,946,735원 / 2027 2,010,256원 / 차이 +63,521원",
      mw["y2026"]["net"] == 1946735 and mw["y2027"]["net"] == 2010256 and mw["diffNet"] == 63521, json.dumps(mw))
check("최저임금 월 환산 인상: +79,420원(+3.68%)", mw["diffMonthly"] == 79420 and round(mw["monthlyIncreasePct"] * 100, 2) == 3.68)

# ===========================================================================
print("\n### 6. index.html 정적 검증")
# ===========================================================================
with open(INDEX_HTML, "r", encoding="utf-8") as f:
    html = f.read()

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}


class Analyzer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.ids = {}
        self.labels = []
        self.scripts = []
        self.jsonld = []
        self.comments = []
        self.inputs = {}
        self._in_script = False
        self._script_type = None
        self._script_src = ""
        self._buf = []
        self.tag_errors = []
        self._current_select = None

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if "id" in d:
            self.ids[d["id"]] = self.ids.get(d["id"], 0) + 1
        if tag == "label" and "for" in d:
            self.labels.append(d["for"])
        if tag == "input":
            self.inputs[d.get("id", "")] = {"value": d.get("value", ""), "checked": "checked" in d, "type": d.get("type", "text")}
        if tag == "select":
            self.inputs[d.get("id", "")] = {"value": "", "checked": False, "type": "select"}
            self._current_select = d.get("id", "")
        if tag == "option" and self._current_select:
            cur = self.inputs[self._current_select]
            if "selected" in d or cur["value"] == "":
                cur["value"] = d.get("value", "")
        if tag == "script":
            self._in_script = True
            self._script_type = d.get("type", "")
            self._script_src = d.get("src", "")
            self._buf = []
        if tag not in VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag == "script":
            self._in_script = False
            content = "".join(self._buf)
            if self._script_type == "application/ld+json":
                self.jsonld.append(content)
            elif self._script_type == "" and not self._script_src:
                self.scripts.append(content)
            self._buf = []
        if tag == "select":
            self._current_select = None
        if tag in VOID:
            return
        if not self.stack:
            self.tag_errors.append("unexpected </%s>" % tag)
            return
        if self.stack[-1] == tag:
            self.stack.pop()
        else:
            self.tag_errors.append("mismatched </%s> (open %s)" % (tag, self.stack[-1]))
            if tag in self.stack:
                while self.stack and self.stack[-1] != tag:
                    self.stack.pop()
                if self.stack:
                    self.stack.pop()

    def handle_data(self, data):
        if self._in_script:
            self._buf.append(data)

    def handle_comment(self, data):
        self.comments.append(data)


an = Analyzer()
an.feed(html)
an.close()

check("HTML 태그 균형", not an.tag_errors and not an.stack, str(an.tag_errors[:3] + an.stack[:3]))
check("id 중복 없음", all(v == 1 for v in an.ids.values()), str([k for k, v in an.ids.items() if v > 1]))
missing = [l for l in an.labels if l not in an.ids]
check("label for가 모두 실제 id를 가리킴", not missing, str(missing))
check("<title>에 2027 월급 실수령액 계산기", "<title>" in html and "2027 월급 실수령액 계산기" in html)
check("meta description 120자 이상", 'name="description"' in html and len(re.search(r'name="description" content="([^"]*)"', html).group(1)) >= 120)
check("canonical이 병합 경로를 가리킴", 'rel="canonical" href="https://doncheck24.kr/salary-2027/"' in html)
check("OG·트위터 메타", all(k in html for k in ['property="og:title"', 'property="og:description"', 'property="og:url"', 'name="twitter:card"']))
check("홈 링크 ../ (돈체크24 홈)", html.count('href="../"') >= 2 and "돈체크24 홈" in html)
_ADSENSE = '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-2464019380900586" crossorigin="anonymous"></script>'
check("script src salary.js", '<script src="salary.js"></script>' in html)
check("AdSense 공식 스크립트 <head>에 1회 삽입", html.count(_ADSENSE) == 1 and _ADSENSE in html.split('</head>')[0])
check("외부 CDN·폰트 의존 없음(AdSense 공식 스크립트 제외)", not re.search(r'(src|href)="https?://(?!doncheck24\.kr)', html.replace(_ADSENSE, '')))

faq = None
webapp = None
jsonld_ok = True
for j in an.jsonld:
    try:
        obj = json.loads(j)
    except Exception as e:
        jsonld_ok = False
        print("    JSON-LD 파싱 오류:", e)
        continue
    if obj.get("@type") == "FAQPage":
        faq = obj
    if obj.get("@type") == "WebApplication":
        webapp = obj
check("JSON-LD 2개 파싱(FAQPage·WebApplication)", jsonld_ok and faq is not None and webapp is not None)
check("FAQPage 6문항", faq is not None and len(faq.get("mainEntity", [])) == 6, str(len(faq.get("mainEntity", [])) if faq else 0))
qa_ok = True
if faq:
    for q in faq["mainEntity"]:
        qt = q.get("name", "")
        # JSON-LD 질문이 본문 <summary> 에도 있는지
        if qt.replace('"', "&quot;") not in html:
            qa_ok = False
            print("    FAQ 질문 본문 누락:", qt[:40])
check("JSON-LD FAQ 질문 = 본문 FAQ 질문", qa_ok)
check("WebApplication 이름·무료 표시", webapp is not None and "2027 월급 실수령액" in webapp.get("name", "") and webapp.get("offers", {}).get("price") == "0")
ad_slots = [c for c in an.comments if "AdSense Slot" in c]
check("AdSense Slot 주석 4개", len(ad_slots) == 4, str(len(ad_slots)))
stripped = re.sub(r"<!--[\s\S]*?-->", "", html)
_ads_rem = stripped.replace(_ADSENSE, '')
check("실제 광고 코드 없음(주석 자리만)", "adsbygoogle" not in _ads_rem and "googlesyndication" not in _ads_rem)
check("FAQ <details> 6개", html.count('<details class="faq"') == 6, str(html.count('<details class="faq"')))
check("프라이버시 문구", "입력값은 서버로 전송되지 않고 브라우저에서만 계산됩니다." in html)
check("면책 고지", "참고용 모의계산 도구이며" in html and "실제 금액은 급여명세서와 국세청·4대사회보험 기준으로 확정됩니다." in html)
check("브랜드 돈체크24·문의 이메일", "돈체크24" in html and "winkja365@gmail.com" in html)
check("2026년·2027년 요율 문구(4.75%→5.0%, 0.9994%)", "4.75%" in html and "5.0%" in html and "0.9994%" in html)
check("최저임금 10,700원·2,236,300원 표기", "10,700원" in html and "2,236,300원" in html)
check("2027년 간이세액표 미공표 안내", "공표 전" in html)

# ===========================================================================
print("\n### 7. 인라인 JS 문법 + 가짜 DOM 렌더링")
# ===========================================================================
check("인라인 script 1개", len(an.scripts) == 1, str(len(an.scripts)))
inline = "\n".join(an.scripts)

ctx2 = quickjs.Context()
try:
    ctx2.eval("new Function(" + json.dumps(inline, ensure_ascii=False) + ");")
    check("인라인 JS 문법", True)
except Exception as e:
    check("인라인 JS 문법", False, str(e))

seed = {}
for iid, v in an.inputs.items():
    if iid:
        seed[iid] = {"value": v["value"], "checked": bool(v["checked"])}
# select 기본값 보정(첫 option selected)
seed.setdefault("family-count", {"value": "1", "checked": False})
seed.setdefault("children", {"value": "0", "checked": False})
seed["amount"] = {"value": "3000", "checked": False}
seed["non-taxable"] = {"value": "20", "checked": False}

harness = r"""
var __seed = %s;
var __els = {};
function __mk(id) {
  var e = {
    id: id || '',
    value: __seed[id] ? String(__seed[id].value == null ? '' : __seed[id].value) : '',
    checked: __seed[id] ? !!__seed[id].checked : false,
    textContent: '', innerHTML: '', hidden: false, tabIndex: 0,
    _handlers: {}, _attrs: {},
    classList: { toggle: function () {}, add: function () {}, remove: function () {} },
    addEventListener: function (t, fn) { (this._handlers[t] = this._handlers[t] || []).push(fn); },
    getAttribute: function (k) { return this._attrs[k] || null; },
    setAttribute: function (k, v) { this._attrs[k] = String(v); },
    focus: function () {},
    reset: function () {}
  };
  return e;
}
function __get(id) { if (!__els[id]) __els[id] = __mk(id); return __els[id]; }
function __btn(id, attrs) { var b = __get(id); for (var k in attrs) b._attrs[k] = attrs[k]; return b; }
var __modeBtns = [ __btn('mode-annual', {'data-mode': 'annual'}), __btn('mode-monthly', {'data-mode': 'monthly'}) ];
var __ratioBtns = [ __btn('ratio-80', {'data-ratio': '80'}), __btn('ratio-100', {'data-ratio': '100'}), __btn('ratio-120', {'data-ratio': '120'}) ];
var __presets = [
  __btn('preset-3000', {'data-annual': '3000'}), __btn('preset-4000', {'data-annual': '4000'}),
  __btn('preset-5000', {'data-annual': '5000'}), __btn('preset-7000', {'data-annual': '7000'}),
  __btn('preset-10000', {'data-annual': '10000'}), __btn('preset-minwage', {'data-minwage': '2027'})
];
var document = {
  getElementById: function (id) { return __get(id); },
  querySelectorAll: function (sel) {
    if (sel === '.mode-btn') return __modeBtns;
    if (sel === '.ratio-btn') return __ratioBtns;
    if (sel === '.preset') return __presets;
    return [];
  }
};
var window = globalThis;
function setTimeout(fn) { fn(); return 1; }
function clearTimeout() {}
var __errors = [];
var console = { log: function () {}, error: function (e) { __errors.push(String(e && e.stack || e)); } };
function __click(id) { var h = __get(id)._handlers['click']; if (h && h.length) h[0](); }
function __fire(id, type) { var h = __get(id)._handlers[type]; if (h && h.length) h[0](); }
""" % json.dumps(seed, ensure_ascii=False)

try:
    ctx2.eval(harness)
    ctx2.eval(js_src)
    ctx2.eval("S = (typeof module === 'object' && module.exports) ? module.exports : SalaryCalc2027;")
    ctx2.eval("var SalaryCalc2027 = S;")
    ctx2.eval(inline)
    errors = ctx2.eval("JSON.stringify(__errors)")
    check("초기 렌더링 오류 없음", errors == "[]", errors)

    res = ctx2.eval("__get('result').innerHTML")
    check("기본값(연봉 3,000만) 2027년 2,238,046원·2026년 2,244,424원 렌더링", "2,238,046원" in res and "2,244,424원" in res)
    check("월 차액 −6,378원·연 차액 −76,536원 표시", "−6,378원" in res and "−76,536원" in res)
    check("항목별 공제 차액(국민연금 +5,750원, 장기요양 +628원)", "+5,750원" in res and "+628원" in res)
    check("결과에 NaN·undefined 없음", "NaN" not in res and "undefined" not in res)
    check("파생 안내: 월 세전 2,500,000원·과세 2,300,000원", "2,500,000원" in ctx2.eval("__get('derived-info').innerHTML") and "2,300,000원" in ctx2.eval("__get('derived-info').innerHTML"))

    summ = ctx2.eval("__get('summary-body').innerHTML")
    check("요약표 12행 렌더링", summ.count("<tr") == 12, str(summ.count("<tr")))
    check("요약표에 최저임금·3,000만·1억원 포함", "최저임금" in summ and "3,000만원" in summ and "1억원" in summ)
    check("요약표 3,000만 행 값 2,244,424원 / 2,238,046원", "2,244,424원" in summ and "2,238,046원" in summ)
    mw = ctx2.eval("__get('minwage-box').innerHTML")
    check("최저임금 카드: 2026 1,946,735원·2027 2,010,256원", "1,946,735원" in mw and "2,010,256원" in mw)
    check("최저임금 안내 +63,521원", "+63,521원" in ctx2.eval("__get('minwage-note').innerHTML"))

    # 프리셋 5,000만
    ctx2.eval("__click('preset-5000')")
    res = ctx2.eval("__get('result').innerHTML")
    check("프리셋 5,000만: 3,571,561원 / 3,560,563원 / −10,998원", "3,571,561원" in res and "3,560,563원" in res and "−10,998원" in res)

    # 3,000만으로 돌아가 원천징수 80%·120%
    ctx2.eval("__click('preset-3000')")
    ctx2.eval("__click('ratio-80')")
    res = ctx2.eval("__get('result').innerHTML")
    check("원천징수 80%: 소득세 23,320원·지방소득세 2,332원·실수령 2,250,848원", "23,320원" in res and "2,332원" in res and "2,250,848원" in res)
    ctx2.eval("__click('ratio-120')")
    res = ctx2.eval("__get('result').innerHTML")
    check("원천징수 120%: 소득세 34,990원", "34,990원" in res)
    ctx2.eval("__click('ratio-100')")

    # 가족 4명 + 자녀 2명
    ctx2.eval("__get('family-count').value = '4'; __get('children').value = '2'; __fire('salary-form', 'change');")
    res = ctx2.eval("__get('result').innerHTML")
    _exp_child = min(py_table_tax(2300000, 4), 45830)
    check("가족 4명·자녀 2명: 자녀 공제 반영(세액 한도 내)", ("자녀 공제(" + format(_exp_child, ",") + "원)") in res and "NaN" not in res, "expected child=%d" % _exp_child)
    ctx2.eval("__get('family-count').value = '1'; __get('children').value = '0'; __fire('salary-form', 'change');")

    # 고용보험 인상안 체크
    ctx2.eval("__get('emp-raise').checked = true; __fire('salary-form', 'change');")
    res = ctx2.eval("__get('result').innerHTML")
    check("고용보험 인상안 체크: 2027년 1.0% → +2,300원 차액 표시", "+2,300원" in res and "1.0%" in res)
    ctx2.eval("__get('emp-raise').checked = false; __fire('salary-form', 'change');")

    # 월급 모드 + 2027 최저임금 프리셋
    ctx2.eval("__click('mode-monthly'); __click('preset-minwage');")
    res = ctx2.eval("__get('result').innerHTML")
    check("월급 모드 전환·최저임금 프리셋: 2027년 2,010,256원 렌더링", "2,010,256원" in res and "2027년 예상 월 실수령액" in res)
    check("최저임금 프리셋: 파생 안내 과세 월급여 2,036,300원", "2,036,300원" in ctx2.eval("__get('derived-info').innerHTML"))
    check("최저임금 프리셋: 2026년 동일 급여 2,015,902원 표시", "2,015,902원" in res)
    check("월급 모드 라벨 변경", ctx2.eval("__get('amount-label').textContent") == "세전 월급 (비과세 포함)")

    # 입력 0 → 빈 상태
    ctx2.eval("__get('amount').value = '0'; __fire('salary-form', 'input');")
    res = ctx2.eval("__get('result').innerHTML")
    check("금액 0 입력 시 안내 문구", "세전 연봉 또는 월급을 입력하면" in res)

    # 초기화
    ctx2.eval("__click('reset-btn')")
    res = ctx2.eval("__get('result').innerHTML")
    check("초기화 후 기본값(연봉 3,000만) 복원", "2,238,046원" in res and ctx2.eval("__get('amount').value") == "3000")
    errors = ctx2.eval("JSON.stringify(__errors)")
    check("전체 시나리오 오류 없음", errors == "[]", errors)
except Exception as e:
    check("가짜 DOM 실행", False, repr(e))

print("\n==================================================")
print("결과: PASS=%d, FAIL=%d" % (PASS, FAIL))
print("==================================================")
sys.exit(1 if FAIL else 0)

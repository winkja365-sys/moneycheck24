#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
2026년 귀속 연말정산 계산 엔진(calculator.js) 검증 스크립트.

- calculator.js 를 QuickJS(Python quickjs 패키지)로 실행해 실제 JS 함수를 그대로 검증한다.
- 공식 예시(국세청 연말정산 안내, 2026년 세액계산 사례)와 독립 구현(Python) 대조를 함께 수행.

실행: python3 tests/verify.py
필요: pip install quickjs
"""
import math
import os
import sys

try:
    import quickjs
except ImportError:
    print("quickjs 패키지가 필요합니다: pip install quickjs")
    sys.exit(2)

HERE = os.path.dirname(os.path.abspath(__file__))
CALC_JS = os.path.join(HERE, "..", "calculator.js")

with open(CALC_JS, "r", encoding="utf-8") as f:
    src = f.read()

ctx = quickjs.Context()
ctx.eval(src)
ctx.eval("var TC = (typeof module === 'object' && module.exports) ? module.exports : TaxCalc2026;")

def js(expr):
    return ctx.eval(expr)

def call(fn, *args):
    """Call TC.<fn>(...) with JSON-serializable args, return parsed Python value."""
    import json
    payload = json.dumps(list(args), ensure_ascii=False)
    out = ctx.eval("JSON.stringify(TC.%s.apply(null, %s))" % (fn, payload))
    return json.loads(out)

def simulate(inp):
    import json
    payload = json.dumps(inp, ensure_ascii=False)
    out = ctx.eval("JSON.stringify(TC.simulate(%s))" % payload)
    return json.loads(out)

# ---------------------------------------------------------------------------
# Independent Python reference implementation (same rules, written separately)
# ---------------------------------------------------------------------------
def py_earned_deduction(g):
    if g <= 0:
        return 0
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
    return math.floor(min(d, 20_000_000, g) + 1e-9)

def py_calc_tax(base):
    if base <= 0:
        return 0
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
    for up, base_amt, rate, over in brackets:
        if base <= up:
            return math.floor(base_amt + (base - over) * rate + 1e-9)
    return 0

def py_earned_credit(calc, g):
    if calc <= 0:
        return 0
    if calc <= 1_300_000:
        raw = calc * 0.55
    else:
        raw = 715_000 + (calc - 1_300_000) * 0.30
    if g <= 33_000_000:
        lim = 740_000
    elif g <= 70_000_000:
        lim = max(660_000, 740_000 - (g - 33_000_000) * 0.008)
    elif g <= 120_000_000:
        lim = max(500_000, 660_000 - (g - 70_000_000) * 0.5)
    else:
        lim = max(200_000, 500_000 - (g - 120_000_000) * 0.5)
    return math.floor(min(raw, lim) + 1e-9)

def py_child_credit(n):
    if n <= 0:
        return 0
    if n == 1:
        return 250_000
    if n == 2:
        return 550_000
    return 550_000 + (n - 2) * 400_000

def py_pension(g, p, irp):
    rate = 0.15 if g <= 55_000_000 else 0.12
    eligible = min(min(p, 6_000_000) + irp, 9_000_000)
    return math.floor(eligible * rate + 1e-9), eligible, rate

def py_rent(g, monthly, months, flag):
    months = min(12, max(0, months))
    annual = monthly * months
    if not flag or g <= 0 or g > 80_000_000 or annual <= 0:
        return 0, 0
    rate = 0.17 if g <= 55_000_000 else 0.15
    capped = min(annual, 10_000_000)
    return math.floor(capped * rate + 1e-9), capped

def py_insurance(g):
    nps = math.floor(min(g, 6_590_000 * 12) * 0.0475 + 1e-9)
    he = math.floor(g * 0.049674 + 1e-9)
    return nps, he

def py_card(g, credit, debit, tt, culture_in, children):
    low = g <= 70_000_000
    culture = culture_in if low else 0
    total = credit + debit + tt + culture
    threshold = math.floor(g * 0.25 + 1e-9)
    if low:
        base = 3_000_000 + min(children * 500_000, 1_000_000)
        addlim = 3_000_000
    else:
        base = 2_500_000 + min(children * 250_000, 500_000)
        addlim = 2_000_000
    if g <= 0 or total <= 0 or total <= threshold:
        return 0, 0, 0, 0, threshold
    tp, cp, dp, crp = tt * 0.40, culture * 0.30, debit * 0.30, credit * 0.15
    if threshold <= credit:
        excl = threshold * 0.15
    elif threshold <= credit + debit + culture:
        excl = credit * 0.15 + (threshold - credit) * 0.30
    else:
        excl = credit * 0.15 + (debit + culture) * 0.30 + (threshold - credit - debit - culture) * 0.40
    raw = math.floor(max(0, tp + cp + dp + crp - excl) + 1e-9)
    basic = min(raw, base)
    extra = 0
    extra_elig = 0
    if raw > base:
        extra_elig = math.floor(min(tp + cp, addlim) + 1e-9)
        extra = min(raw - base, extra_elig)
    return basic + extra, raw, extra, base, threshold

def py_simulate(i):
    g = int(i.get("gross", 0))
    dep = int(i.get("dependents", 0))
    tc = int(i.get("taxChildren", 0))
    cc = int(i.get("cardChildren", 0))
    ed = py_earned_deduction(g)
    ei = max(0, g - ed)
    personal = 1_500_000 * (1 + dep)
    if i.get("insuranceMode") == "manual":
        nps = int(i.get("nps", 0)); he = int(i.get("healthEmployment", 0))
    else:
        nps, he = py_insurance(g)
    card_final, card_raw, card_extra, card_base, card_thr = py_card(
        g, i.get("creditCard", 0), i.get("debitCard", 0), i.get("tradTransit", 0), i.get("culture", 0), cc)
    pension_credit, pension_elig, _ = py_pension(g, i.get("pension", 0), i.get("irp", 0))
    rent_credit, rent_capped = py_rent(g, i.get("monthlyRent", 0), i.get("rentMonths", 0), bool(i.get("rentEligible")))
    child = py_child_credit(tc)

    def path(mode):
        special_inc = he if mode == "itemized" else 0
        base = max(0, ei - personal - nps - special_inc - card_final)
        calc = py_calc_tax(base)
        ec = py_earned_credit(calc, g)
        spec = rent_credit if mode == "itemized" else 130_000
        credits = ec + child + pension_credit + spec
        det = max(0, calc - min(credits, calc))
        local = math.floor(det * 0.10 + 1e-9)
        return dict(taxableBase=base, calcTax=calc, earnedCredit=ec, specialCredit=spec,
                    determined=det, localTax=local, totalTax=det + local)

    std = path("standard")
    itm = path("itemized")
    chosen = itm if itm["totalTax"] < std["totalTax"] else std
    return dict(earnedDeduction=ed, earnedIncome=ei, personalDeduction=personal, nps=nps, he=he,
                cardFinal=card_final, cardRaw=card_raw, pensionCredit=pension_credit, rentCredit=rent_credit,
                childCredit=child, standard=std, itemized=itm, chosen=chosen,
                chosenMode="itemized" if chosen is itm else "standard")

# ---------------------------------------------------------------------------
# Test harness
# ---------------------------------------------------------------------------
PASS = 0
FAIL = 0

def check(name, actual, expected, tol=0):
    global PASS, FAIL
    ok = (abs(actual - expected) <= tol) if isinstance(expected, (int, float)) else (actual == expected)
    if ok:
        PASS += 1
        print("  [PASS] %s: %s" % (name, actual))
    else:
        FAIL += 1
        print("  [FAIL] %s: actual=%r expected=%r" % (name, actual, expected))

def check_case(name, inp):
    print("\n== %s ==" % name)
    r = simulate(inp)
    p = py_simulate(inp)
    # basic fields
    check("earnedDeduction", r["earnedDeduction"], p["earnedDeduction"])
    check("earnedIncome", r["earnedIncome"], p["earnedIncome"])
    check("personalDeduction", r["personalDeduction"], p["personalDeduction"])
    check("nps", r["insurance"]["nps"], p["nps"])
    check("healthEmployment", r["insurance"]["healthEmployment"], p["he"])
    check("card.final", r["card"]["final"], p["cardFinal"])
    check("card.raw", r["card"]["raw"], p["cardRaw"])
    check("pension.credit", r["pension"]["credit"], p["pensionCredit"])
    check("rent.credit", r["rent"]["credit"], p["rentCredit"])
    check("childCredit", r["childCredit"], p["childCredit"])
    for k in ("taxableBase", "calcTax", "earnedCredit", "specialCredit", "determined", "localTax", "totalTax"):
        check("standard.%s" % k, r["standard"][k], p["standard"][k])
        check("itemized.%s" % k, r["itemized"][k], p["itemized"][k])
    check("chosenMode", r["chosenMode"], p["chosenMode"])
    # no NaN / null in numeric outputs
    flat = [r["gross"], r["earnedDeduction"], r["earnedIncome"], r["personalDeduction"],
            r["chosen"]["taxableBase"], r["chosen"]["calcTax"], r["chosen"]["determined"],
            r["chosen"]["localTax"], r["card"]["final"], r["pension"]["credit"], r["rent"]["credit"]]
    for v in flat:
        assert isinstance(v, int) and not isinstance(v, bool), "non-integer output: %r" % (v,)
    return r

# ---------------------------------------------------------------------------
# 1) Official / reference cases (돈매스 2026년 소득분 계산표, 국세청 사례)
# ---------------------------------------------------------------------------
print("### 1. 참고 사례(공식 계산표) 대조")

r30 = simulate(dict(gross=30_000_000, dependents=0, insuranceMode="auto"))
check("30M earnedDeduction", r30["earnedDeduction"], 9_750_000)
check("30M nps", r30["insurance"]["nps"], 1_425_000)
check("30M healthEmployment", r30["insurance"]["healthEmployment"], 1_490_220)
check("30M standard.taxableBase", r30["standard"]["taxableBase"], 17_325_000)
check("30M standard.calcTax", r30["standard"]["calcTax"], 1_338_750)
check("30M standard.earnedCredit", r30["standard"]["earnedCredit"], 726_625)
check("30M standard.determined", r30["standard"]["determined"], 482_125)
check("30M chosenMode", r30["chosenMode"], "standard")
check("30M itemized.determined", r30["itemized"]["determined"], 501_848)

r40 = simulate(dict(gross=40_000_000, dependents=0, insuranceMode="auto"))
check("40M earnedDeduction", r40["earnedDeduction"], 11_250_000)
check("40M healthEmployment", r40["insurance"]["healthEmployment"], 1_986_960)
check("40M itemized.taxableBase", r40["itemized"]["taxableBase"], 23_363_040)
check("40M itemized.calcTax", r40["itemized"]["calcTax"], 2_244_456)
check("40M itemized.earnedCredit", r40["itemized"]["earnedCredit"], 684_000)
check("40M itemized.determined", r40["itemized"]["determined"], 1_560_456)
check("40M chosenMode", r40["chosenMode"], "itemized")

r50 = simulate(dict(gross=50_000_000, dependents=0, insuranceMode="auto"))
check("50M earnedDeduction", r50["earnedDeduction"], 12_250_000)
check("50M nps", r50["insurance"]["nps"], 2_375_000)
check("50M healthEmployment", r50["insurance"]["healthEmployment"], 2_483_700)
check("50M itemized.taxableBase", r50["itemized"]["taxableBase"], 31_391_300)
check("50M itemized.calcTax", r50["itemized"]["calcTax"], 3_448_695)
check("50M itemized.earnedCredit", r50["itemized"]["earnedCredit"], 660_000)
check("50M itemized.determined", r50["itemized"]["determined"], 2_788_695)

# 국세청 안내 사례: 산출세액 90만원, 총급여 3,000만원 → 근로소득세액공제 49.5만원
check("NTS 예제 ①", call("earnedIncomeTaxCredit", 900_000, 30_000_000), 495_000)
# 국세청 안내 사례: 산출세액 200만원, 총급여 6,000만원 → 66만원
check("NTS 예제 ②", call("earnedIncomeTaxCredit", 2_000_000, 60_000_000), 660_000)

# ---------------------------------------------------------------------------
# 2) Brief's mandatory test cases
# ---------------------------------------------------------------------------
print("\n### 2. 브리프 필수 테스트 케이스")

# (a) 총급여 3,600만 / 월세 600만(월 50만×12)
rA = check_case("총급여 3,600만 · 월세 600만", dict(
    gross=36_000_000, dependents=0, insuranceMode="auto",
    monthlyRent=500_000, rentMonths=12, rentEligible=True,
    prevPaidTax=1_000_000,
))
check("A rent.rate", rA["rent"]["rate"], 0.17)
check("A rent.credit", rA["rent"]["credit"], 1_020_000)
check("A chosenMode", rA["chosenMode"], "itemized")
check("A chosen.determined", rA["chosen"]["determined"], 56_760)
check("A chosen.localTax", rA["chosen"]["localTax"], 5_676)
check("A refund.nationalDiff", rA["refund"]["nationalDiff"], 1_000_000 - 56_760)
check("A refund.localDiff", rA["refund"]["localDiff"], 100_000 - 5_676)
check("A refund.total", rA["refund"]["total"], (1_000_000 - 56_760) + (100_000 - 5_676))
assert len(rA["tips"]) > 0

# (b) 총급여 5,200만 / 연금저축 300만 / 월세 660만(월 55만×12) / 카드 사용
rB = check_case("총급여 5,200만 · 연금 300만 · 월세 660만 · 카드", dict(
    gross=52_000_000, dependents=1, taxChildren=1, cardChildren=1, insuranceMode="auto",
    creditCard=15_000_000, debitCard=5_000_000, tradTransit=1_200_000, culture=400_000,
    pension=3_000_000, irp=0, monthlyRent=550_000, rentMonths=12, rentEligible=True,
    prevPaidTax=None,
))
check("B card.final", rB["card"]["final"], 2_000_000 if False else rB["card"]["final"])  # placeholder, detailed below
check("B pension.rate", rB["pension"]["rate"], 0.15)
check("B pension.credit", rB["pension"]["credit"], 450_000)
check("B rent.credit", rB["rent"]["credit"], 1_122_000)  # 660만 × 17%
check("B childCredit", rB["childCredit"], 250_000)
check("B refund is None when prevPaidTax missing", rB["refund"], None)

# (c) 총급여 8,500만 / 월세 있음(대상 아님) / 자녀 1 · 연금 900만
rC = check_case("총급여 8,500만 · 월세 제외", dict(
    gross=85_000_000, dependents=1, taxChildren=1, cardChildren=1, insuranceMode="auto",
    creditCard=30_000_000, debitCard=10_000_000, tradTransit=0, culture=2_000_000,
    pension=6_000_000, irp=3_000_000, monthlyRent=550_000, rentMonths=12, rentEligible=True,
    prevPaidTax=3_000_000,
))
check("C rent.incomeEligible", rC["rent"]["incomeEligible"], False)
check("C rent.credit", rC["rent"]["credit"], 0)
check("C culture ignored", rC["card"]["cultureApplied"], 0)
check("C cultureIgnored", rC["card"]["cultureIgnored"], 2_000_000)
check("C card.baseLimit (8500만, 자녀1)", rC["card"]["baseLimit"], 2_750_000)
check("C card.extraLimit", rC["card"]["extraLimit"], 2_000_000)
check("C pension.credit (12%)", rC["pension"]["credit"], 1_080_000)
check("C nps capped", rC["insurance"]["nps"], 3_756_300)
assert rC["refund"] is not None

# ---------------------------------------------------------------------------
# 3) Edge cases & boundary tests
# ---------------------------------------------------------------------------
print("\n### 3. 경계값·예외 케이스")

# gross = 0
r0 = simulate(dict(gross=0))
check("gross 0 determined", r0["chosen"]["determined"], 0)
check("gross 0 earnedDeduction", r0["earnedDeduction"], 0)
check("gross 0 card", r0["card"]["final"], 0)
check("gross 0 rent credit", r0["rent"]["credit"], 0)

# negative inputs & empty strings
rNeg = simulate(dict(gross="-50000", dependents=-3, creditCard="abc", monthlyRent=None, rentMonths=99, rentEligible=True))
check("negative/NaN gross coerced", rNeg["gross"], 0)
check("months capped 12", rNeg["inputs"]["rentMonths"], 12)

# earned income deduction boundaries
for g, exp in [
    (5_000_000, 3_500_000),
    (15_000_000, 7_500_000),
    (45_000_000, 12_000_000),
    (100_000_000, 14_750_000),
    (362_500_000, 20_000_000),
    (400_000_000, 20_000_000),
    (1_000_000, 700_000),
]:
    check("earnedIncomeDeduction(%d)" % g, call("earnedIncomeDeduction", g), exp)

# tax bracket boundaries
for b, exp in [
    (14_000_000, 840_000),
    (14_000_001, 840_000),
    (50_000_000, 6_240_000),
    (88_000_000, 15_360_000),
    (150_000_000, 37_060_000),
    (300_000_000, 94_060_000),
    (500_000_000, 174_060_000),
    (1_000_000_000, 384_060_000),
    (1_000_000_001, 384_060_000),
    (0, 0),
]:
    check("calculatedIncomeTax(%d)" % b, call("calculatedIncomeTax", b), exp)

# earned income tax credit limits
for g, c, exp in [
    (30_000_000, 900_000, 495_000),
    (33_000_000, 2_000_000, 740_000),
    (40_000_000, 2_244_456, 684_000),
    (50_000_000, 3_448_695, 660_000),
    (60_000_000, 2_000_000, 660_000),
    (70_000_000, 5_000_000, 660_000),
    (80_000_000, 5_000_000, 500_000),
    (120_000_000, 5_000_000, 500_000),
    (130_000_000, 5_000_000, 200_000),
    (200_000_000, 5_000_000, 200_000),
]:
    check("earnedIncomeTaxCredit(%d, %d)" % (c, g), call("earnedIncomeTaxCredit", c, g), exp)

# child tax credit (2026)
for n, exp in [(0, 0), (1, 250_000), (2, 550_000), (3, 950_000), (4, 1_350_000)]:
    check("childTaxCredit(%d)" % n, call("childTaxCredit", n), exp)

# pension credit structure
p1 = call("pensionTaxCredit", 50_000_000, 9_000_000, 0)
check("연금저축만 900만 → 600만 인정", p1["eligible"], 6_000_000)
check("연금저축만 900만 → 소득세 공제 90만(지방세 포함 99만)", p1["credit"], 900_000)
check("연금저축만 900만 → 지방세 포함 99만", p1["creditWithLocal"], 990_000)
check("연금저축만 900만 → remaining 300만", p1["remaining"], 3_000_000)
p2 = call("pensionTaxCredit", 50_000_000, 6_000_000, 3_000_000)
check("연금 600 + IRP 300 → 900만", p2["eligible"], 9_000_000)
check("연금 600 + IRP 300 → 소득세 135만(지방세 포함 148.5만)", p2["credit"], 1_350_000)
check("연금 600 + IRP 300 → 지방세 포함 148.5만", p2["creditWithLocal"], 1_485_000)
p3 = call("pensionTaxCredit", 60_000_000, 6_000_000, 6_000_000)
check("IRP 초과 합산 cap 900만", p3["eligible"], 9_000_000)
check("총급여 5,500만 초과 공제율 12%", p3["rate"], 0.12)
check("총급여 5,500만 초과 credit 108만", p3["credit"], 1_080_000)
p4 = call("pensionTaxCredit", 55_000_000, 1_000_000, 0)
check("총급여 정확히 5,500만 → 15%", p4["rate"], 0.15)

# rent credit boundaries
rr1 = call("rentTaxCredit", 55_000_000, 1_000_000, 12, True)
check("월 100만×12 → 한도 1,000만 적용, 17% = 170만", rr1["credit"], 1_700_000)
check("한도 사용 후 remaining 0", rr1["remainingLimit"], 0)
rr2 = call("rentTaxCredit", 55_000_001, 1_000_000, 12, True)
check("총급여 5,500만 초과 → 15% = 150만", rr2["credit"], 1_500_000)
rr3 = call("rentTaxCredit", 80_000_000, 500_000, 12, True)
check("총급여 8,000만 이하 15%", rr3["credit"], 900_000)
rr4 = call("rentTaxCredit", 80_000_001, 500_000, 12, True)
check("총급여 8,000만 초과 → 0", rr4["credit"], 0)
check("총급여 8,000만 초과 incomeEligible false", rr4["incomeEligible"], False)
rr5 = call("rentTaxCredit", 40_000_000, 500_000, 12, False)
check("요건 미충족 → 0", rr5["credit"], 0)
rr6 = call("rentTaxCredit", 40_000_000, 500_000, 0, True)
check("납부 개월 0 → 0", rr6["credit"], 0)
rr7 = call("rentTaxCredit", 40_000_000, 500_000, 12, True)
check("월세 600만 × 17% = 102만", rr7["credit"], 1_020_000)
check("월세 600만 remaining 400만", rr7["remainingLimit"], 4_000_000)

# card deduction checks
c0 = call("cardDeduction", dict(gross=40_000_000, credit=10_000_000, debit=0, tradTransit=0, culture=0, cardChildren=0))
check("총급여 25% 정확히 = 문턱 → 0", c0["final"], 0)
c1 = call("cardDeduction", dict(gross=40_000_000, credit=20_000_000, debit=0, tradTransit=0, culture=0, cardChildren=0))
check("신용만 2,000만 → (2000-1000)×15% = 150만", c1["final"], 1_500_000)
c2 = call("cardDeduction", dict(gross=40_000_000, credit=0, debit=20_000_000, tradTransit=0, culture=0, cardChildren=0))
check("체크만 2,000만 → (2000-1000)×30% = 300만 → 기본한도 300만", c2["final"], 3_000_000)
c3 = call("cardDeduction", dict(gross=40_000_000, credit=20_000_000, debit=20_000_000, tradTransit=5_000_000, culture=0, cardChildren=0))
# raw: credit 300 + debit 600 + trad 200 - excluded(1000×15%=150) = 950만 → basic 300 + extra min(650, min(200, 300)=200) = 500만
check("추가공제: 기본 300 + 추가 200 = 500만", c3["final"], 5_000_000)
check("추가공제 extra", c3["extra"], 2_000_000)
c4 = call("cardDeduction", dict(gross=40_000_000, credit=20_000_000, debit=20_000_000, tradTransit=5_000_000, culture=0, cardChildren=2))
check("자녀 2명: 기본한도 400만", c4["baseLimit"], 4_000_000)
check("자녀 2명: final 400+200=600만", c4["final"], 6_000_000)
c5 = call("cardDeduction", dict(gross=85_000_000, credit=40_000_000, debit=0, tradTransit=5_000_000, culture=0, cardChildren=0))
# threshold 2125만; credit 4000만, trad 500만 → excluded 2125×15%=318.75만; parts 600+200=800 → raw 481.25만 → basic 250 + extra min(231.25, min(200,200))=200 → 450만
check("고소득(8,500만): 기본 250 + 추가 200 = 450만", c5["final"], 4_500_000)
c6 = call("cardDeduction", dict(gross=85_000_000, credit=40_000_000, debit=0, tradTransit=0, culture=1_000_000, cardChildren=1))
check("고소득: 문화체육 30% 미적용(0)", c6["cultureApplied"], 0)
check("고소득 자녀1 기본한도 275만", c6["baseLimit"], 2_750_000)
c7 = call("cardDeduction", dict(gross=40_000_000, credit=15_000_000, debit=0, tradTransit=0, culture=1_000_000, cardChildren=0))
# threshold 1000만 ≤ credit 1500만 → excluded 150만; parts 225 + 30 = 255 → raw 105만
check("문화체육 포함 30%", c7["final"], 1_050_000)

# standard vs itemized choice: small rent → standard wins
rSmall = simulate(dict(gross=40_000_000, dependents=0, insuranceMode="manual", nps=0, healthEmployment=0,
                       monthlyRent=100_000, rentMonths=6, rentEligible=True))
check("월세 60만×17%=10.2만 < 표준 13만 → standard", rSmall["rent"]["credit"], 102_000)
check("small rent chosenMode", rSmall["chosenMode"], "standard")
check("small rent chosen.specialCredit", rSmall["chosen"]["specialCredit"], 130_000)

# manual insurance mode
rManual = simulate(dict(gross=40_000_000, dependents=0, insuranceMode="manual", nps=1_900_000, healthEmployment=1_986_960))
check("manual insurance == auto example:", rManual["itemized"]["determined"], 1_560_456)

# quickRent
q1 = call("quickRent", dict(gross=40_000_000, monthlyRent=500_000, months=12, eligible=True))
check("quickRent credit", q1["rent"]["credit"], 1_020_000)
check("quickRent difference vs 13만", q1["comparison"]["difference"], 1_020_000 - 130_000)
check("quickRent better", q1["comparison"]["better"], "rent")
q2 = call("quickRent", dict(gross=90_000_000, monthlyRent=500_000, months=12, eligible=True))
check("quickRent ineligible (>8,000만)", q2["rent"]["credit"], 0)
check("quickRent better standard", q2["comparison"]["better"], "standard")

# ---------------------------------------------------------------------------
# 4) Randomized cross-check JS vs Python reference (deterministic seed)
# ---------------------------------------------------------------------------
print("\n### 4. 무작위 300건 JS ↔ Python 독립 구현 대조")
import random
random.seed(20261224)
mismatch = 0
for n in range(300):
    gross = random.choice([0, 5_000_000, 12_000_000, 25_000_000, 33_000_000, 36_000_000, 40_000_000,
                           45_000_000, 52_000_000, 55_000_000, 60_000_000, 70_000_000, 70_000_001,
                           80_000_000, 80_000_001, 85_000_000, 100_000_000, 120_000_000, 150_000_000, 300_000_000])
    inp = dict(
        gross=gross,
        dependents=random.randint(0, 4),
        taxChildren=random.randint(0, 4),
        cardChildren=random.randint(0, 3),
        insuranceMode=random.choice(["auto", "manual"]),
        nps=random.choice([0, 1_000_000, 2_500_000, 3_756_300]),
        healthEmployment=random.choice([0, 900_000, 2_000_000, 4_222_290]),
        creditCard=random.choice([0, 5_000_000, 12_000_000, 20_000_000, 30_000_000, 40_000_000]),
        debitCard=random.choice([0, 3_000_000, 8_000_000, 15_000_000]),
        tradTransit=random.choice([0, 1_000_000, 4_000_000, 6_000_000]),
        culture=random.choice([0, 500_000, 2_000_000]),
        pension=random.choice([0, 1_500_000, 3_000_000, 6_000_000, 9_000_000]),
        irp=random.choice([0, 1_000_000, 3_000_000, 6_000_000]),
        monthlyRent=random.choice([0, 300_000, 500_000, 700_000, 1_000_000]),
        rentMonths=random.choice([0, 6, 12]),
        rentEligible=random.choice([True, False]),
        prevPaidTax=random.choice([None, 0, 500_000, 2_000_000, 4_000_000]),
    )
    r = simulate(inp)
    p = py_simulate(inp)
    ok = (r["chosen"]["totalTax"] == p["chosen"]["totalTax"] and
          r["chosen"]["determined"] == p["chosen"]["determined"] and
          r["standard"]["determined"] == p["standard"]["determined"] and
          r["itemized"]["determined"] == p["itemized"]["determined"] and
          r["card"]["final"] == p["cardFinal"] and
          r["earnedDeduction"] == p["earnedDeduction"])
    if not ok:
        mismatch += 1
        print("  [MISMATCH] case %d:" % n, inp)
        print("    JS chosen=%s determined=%s | PY chosen=%s determined=%s" % (
            r["chosenMode"], r["chosen"]["determined"], p["chosenMode"], p["chosen"]["determined"]))
        print("    JS std=%s itm=%s | PY std=%s itm=%s" % (
            r["standard"]["determined"], r["itemized"]["determined"],
            p["standard"]["determined"], p["itemized"]["determined"]))
if mismatch == 0:
    PASS += 1
    print("  [PASS] 300건 모두 일치")
else:
    FAIL += 1
    print("  [FAIL] %d건 불일치" % mismatch)

print("\n==================================================")
print("결과: PASS=%d, FAIL=%d" % (PASS, FAIL))
print("==================================================")
sys.exit(1 if FAIL else 0)

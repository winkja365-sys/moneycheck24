#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
2027 기준중위소득·정부지원금 진단기 엔진(welfare.js) 검증 스크립트.

- welfare.js 를 QuickJS(Python quickjs 패키지)로 실행해 실제 JS 함수를 그대로 검증한다.
- 공식 고시·법령 표(보건복지부 고시 제2025-135호·제2026-157호, 조세특례제한법 제100조의3·5·28·29)와
  독립 구현(Python) 대조를 함께 수행한다.
- 경계값(선정기준과 같은 금액/1원 초과), 0·음수·NaN·문자열 입력, 가구원 수 보정을 점검한다.

실행: python3 tests/verify_welfare.py
필요: pip install quickjs
"""
import json
import math
import os
import sys

try:
    import quickjs
except ImportError:
    print("quickjs 패키지가 필요합니다: pip install quickjs")
    sys.exit(2)

HERE = os.path.dirname(os.path.abspath(__file__))
JS_PATH = os.path.join(HERE, "..", "welfare.js")

with open(JS_PATH, "r", encoding="utf-8") as f:
    src = f.read()

ctx = quickjs.Context()
ctx.eval(src)
ctx.eval("var W = (typeof module === 'object' && module.exports) ? module.exports : WelfareCalc2027;")

PASS = 0
FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  [PASS] %s" % name)
    else:
        FAIL += 1
        print("  [FAIL] %s %s" % (name, detail))


def call(fn, *args):
    payload = json.dumps(list(args), ensure_ascii=False)
    out = ctx.eval("JSON.stringify(W.%s.apply(null, %s))" % (fn, payload))
    return json.loads(out)


def call_raw(expr):
    return json.loads(ctx.eval("JSON.stringify(%s)" % expr))


# ---------------------------------------------------------------------------
# 공식 표 (원)
# ---------------------------------------------------------------------------
OFFICIAL_MEDIAN = {
    2026: {1: 2564238, 2: 4199292, 3: 5359036, 4: 6494738, 5: 7556719, 6: 8555952, 7: 9515150},
    2027: {1: 2736042, 2: 4480645, 3: 5718091, 4: 6929885, 5: 8063019, 6: 9129201, 7: 10152665},
}
# 보건복지부 수급자선정기준 표(2026) / 보건복지부 고시 제2026-157호·보도자료(2027)
OFFICIAL_BENEFIT = {
    2026: {
        "생계": [820556, 1343773, 1714892, 2078316, 2418150, 2737905],
        "의료": [1025695, 1679717, 2143614, 2597895, 3022688, 3422381],
        "주거": [1230834, 2015660, 2572337, 3117474, 3627225, 4106857],
        "교육": [1282119, 2099646, 2679518, 3247369, 3778360, 4277976],
    },
    2027: {
        "생계": [875533, 1433806, 1829789, 2217563, 2580166, 2921344],
        "의료": [1094417, 1792258, 2287236, 2771954, 3225208, 3651680],
        "주거": [1313300, 2150710, 2744684, 3326345, 3870249, 4382016],
        "교육": [1368021, 2240323, 2859046, 3464943, 4031510, 4564601],
    },
}
RATIO = {"생계": 32, "의료": 40, "주거": 48, "교육": 50}

# ---------------------------------------------------------------------------
# 독립 Python 구현
# ---------------------------------------------------------------------------
def py_round_half_up_div(num, den):
    """정수 나눗셈의 사사오입(0.5 이상 올림). 음수는 다루지 않는다."""
    return (num * 2 + den) // (2 * den)


def py_threshold(median, pct):
    return py_round_half_up_div(median * pct, 100)


def py_median(year, n):
    if n <= 7:
        return OFFICIAL_MEDIAN[year][n]
    step = OFFICIAL_MEDIAN[year][7] - OFFICIAL_MEDIAN[year][6]
    return OFFICIAL_MEDIAN[year][7] + step * (n - 7)


def py_eitc(x, typ, year):
    P = {
        2026: {"단독": (22000000, 1650000, 4000000, 9000000),
               "홑벌이": (32000000, 2850000, 7000000, 14000000),
               "맞벌이": (44000000, 3300000, 8000000, 17000000)},
        2027: {"단독": (26000000, 1800000, 4000000, 9000000),
               "홑벌이": (37000000, 3100000, 7000000, 14000000),
               "맞벌이": (52000000, 3600000, 8000000, 18000000)},
    }[year][typ]
    limit, mx, lo, hi = P
    if x <= 0 or x >= limit:
        return 0
    if x < lo:
        amt = mx * x / lo
    elif x <= hi:
        amt = float(mx)
    else:
        amt = mx - (x - hi) * mx / (limit - hi)
    amt = max(0.0, amt)
    return int(math.floor(amt / 10.0) * 10)


def py_ctc(x, kids, typ):
    if typ == "단독" or kids < 1 or x <= 0 or x >= 70000000:
        return 0, 0
    if typ == "맞벌이" and x < 6000000:
        return 0, 0
    if typ == "홑벌이":
        per = 1000000.0 if x < 21000000 else 1000000.0 - (x - 21000000) * 50.0 / 4900.0
    else:
        per = 1000000.0 if x < 25000000 else 1000000.0 - (x - 25000000) * 50.0 / 4500.0
    per = max(0.0, per)
    per = int(math.ceil(per / 1000.0) * 1000)
    return per, per * kids


# ---------------------------------------------------------------------------
print("1) 기준중위소득 표 (공식 고시 대조)")
for year in (2026, 2027):
    for n in range(1, 8):
        got = call("medianIncome", year, n)
        check("%d년 %d인 기준중위소득 = %d" % (year, n, OFFICIAL_MEDIAN[year][n]),
              got == OFFICIAL_MEDIAN[year][n], "got=%s" % got)
# 8인 이상 공식: 7인 + (7인-6인)
check("2027년 8인 = 11,176,129원(7인+1,023,464)", call("medianIncome", 2027, 8) == 11176129,
      str(call("medianIncome", 2027, 8)))
check("2026년 8인 = 10,474,348원(7인+959,198)", call("medianIncome", 2026, 8) == 10474348,
      str(call("medianIncome", 2026, 8)))

print("2) 급여별 선정기준 (공식 표 대조, 1~6인)")
for year in (2026, 2027):
    for kind, ratio in RATIO.items():
        for n in range(1, 7):
            exp = OFFICIAL_BENEFIT[year][kind][n - 1]
            got = call("benefitThreshold", year, n, kind)
            check("%d년 %s(%d%%) %d인 = %s" % (year, kind, ratio, n, format(exp, ",")),
                  got == exp, "got=%s" % got)
            py = py_threshold(OFFICIAL_MEDIAN[year][n], ratio)
            check("  독립계산 일치 %d년 %s %d인" % (year, kind, n), py == exp, "py=%s" % py)

print("3) 기준중위소득 % 계산")
check("4인 2027 / 2,000,000원 → 28.9%", call("percentOfMedian", 2027, 4, 2000000) == 28.9,
      str(call("percentOfMedian", 2027, 4, 2000000)))
check("4인 2026 / 2,000,000원 → 30.8%", call("percentOfMedian", 2026, 4, 2000000) == 30.8,
      str(call("percentOfMedian", 2026, 4, 2000000)))
check("1인 2027 / 2,736,042원 → 100.0%", call("percentOfMedian", 2027, 1, 2736042) == 100.0)
check("소득 0 → 0%", call("percentOfMedian", 2027, 4, 0) == 0)
check("음수 소득 → 0% (0으로 처리)", call("percentOfMedian", 2027, 4, -500) == 0)

print("4) 기초생활보장 급여 판정 — 경계값")
for year in (2026, 2027):
    for kind in RATIO:
        th = call("benefitThreshold", year, 4, kind)
        at = call("basicLivelihood", th, 4, year)["items"][kind]
        over = call("basicLivelihood", th + 1, 4, year)["items"][kind]
        below = call("basicLivelihood", th - 1, 4, year)["items"][kind]
        check("%d년 %s 4인: 기준액 %s → 통과" % (year, kind, format(th, ",")), at["eligible"] is True)
        check("%d년 %s 4인: 기준액+1원 → 불통과" % (year, kind), over["eligible"] is False)
        check("%d년 %s 4인: 기준액-1원 → 통과·차액 1원" % (year, kind),
              below["eligible"] is True and below["gap"] == 1)
        check("%d년 %s 4인: 기준액 초과 시 over=1" % (year, kind), over["over"] == 1)

print("5) 생계급여 예상액 = 선정기준 − 소득인정액")
r = call("basicLivelihood", 2000000, 4, 2027)
check("4인 200만원: 생계급여 월 217,563원", r["estimatedLivingBenefit"] == 2217563 - 2000000,
      str(r["estimatedLivingBenefit"]))
check("4인 200만원: 생계·의료·주거·교육 모두 통과",
      all(r["items"][k]["eligible"] for k in RATIO))
r = call("basicLivelihood", 3400000, 4, 2027)
check("4인 340만원: 주거(3,326,345) 초과 → 교육(3,464,943)만 통과",
      (not r["items"]["주거"]["eligible"]) and r["items"]["교육"]["eligible"] and (not r["items"]["의료"]["eligible"]))
check("4인 340만원: 생계급여 예상액 0원", r["estimatedLivingBenefit"] == 0)

print("6) 0·음수·NaN·문자열·가구원 수 보정")
r0 = call("basicLivelihood", 0, 4, 2027)
check("소득 0 → 생계급여 = 선정기준 전액(2,217,563)", r0["estimatedLivingBenefit"] == 2217563)
check("소득 0 → pct 0", r0["pct"] == 0)
rneg = call("basicLivelihood", -100, 4, 2027)
check("음수 소득 → 0으로 처리", rneg["income"] == 0 and rneg["estimatedLivingBenefit"] == 2217563)
nan_val = call_raw("(() => { var r = W.basicLivelihood(NaN, 4, 2027); return {income: r.income, pct: r.pct, gap: r.estimatedLivingBenefit}; })()")
check("NaN 소득 → 0으로 처리", nan_val["income"] == 0 and nan_val["pct"] == 0 and nan_val["gap"] == 2217563,
      str(nan_val))
inf_val = call_raw("(() => { var r = W.basicLivelihood(Infinity, 4, 2027); return {income: r.income}; })()")
check("Infinity 소득 → 0으로 처리", inf_val["income"] == 0, str(inf_val))
rstr = call("basicLivelihood", "2000000", "4", "2027")
check("문자열 숫자 입력 허용", rstr["income"] == 2000000 and rstr["householdSize"] == 4 and rstr["year"] == 2027)
check("가구원 수 0 → 1인으로 보정", call("medianIncome", 2027, 0) == 2736042)
check("가구원 수 음수 → 1인으로 보정", call("medianIncome", 2027, -3) == 2736042)
check("가구원 수 NaN → 1인으로 보정", call_raw("W.medianIncome(2027, NaN)") == 2736042)
check("가구원 수 99 → 8인 이상 산식(7인 + 1,023,464×92)", call("medianIncome", 2027, 99) == 10152665 + 1023464 * 92,
      str(call("medianIncome", 2027, 99)))
check("잘못된 급여 종류 → 0", call("benefitThreshold", 2027, 4, "없는급여") == 0)
check("모르는 연도 → 2027로 처리", call("medianIncome", 2030, 1) == 2736042)

print("7) 근로장려금 — 공식 기준 & 산식 대조")
# 2026년 소득분(종전 기준)
cases = [
    (0, "단독", 2026, 0), (3999999, "단독", 2026, None), (4000000, "단독", 2026, 1650000),
    (9000000, "단독", 2026, 1650000), (22000000, "단독", 2026, 0),
    (21000000, "단독", 2026, None),
    (7000000, "홑벌이", 2026, 2850000), (14000000, "홑벌이", 2026, 2850000),
    (32000000, "홑벌이", 2026, 0), (10000000, "맞벌이", 2026, 3300000),
    (17000000, "맞벌이", 2026, 3300000), (44000000, "맞벌이", 2026, 0),
    # 2027년 소득분(개정 기준, 법률 제22152호)
    (26000000, "단독", 2027, 0), (9000000, "단독", 2027, 1800000),
    (37000000, "홑벌이", 2027, 0), (14000000, "홑벌이", 2027, 3100000),
    (18000000, "맞벌이", 2027, 3600000), (52000000, "맞벌이", 2027, 0),
    (17999999, "맞벌이", 2026, None),
]
for x, typ, year, exp in cases:
    got = call("earnedIncomeCredit", x, typ, year)
    py = py_eitc(x, typ, year)
    if exp is None:
        check("EITC %d년 %s %s원 → 산식 대조(%s)" % (year, typ, format(x, ","), format(py, ",")),
              got["amount"] == py and got["amount"] > 0, "got=%s py=%s" % (got["amount"], py))
    else:
        check("EITC %d년 %s %s원 = %s원" % (year, typ, format(x, ","), format(exp, ",")),
              got["amount"] == exp, "got=%s" % got["amount"])
        check("  독립계산 일치", py == exp, "py=%s" % py)

# 점감구간 임의값 10개 대조
for x in (1000000, 5000000, 12000000, 15000000, 18000000, 21000000, 25000000, 30000000, 34000000, 43000000):
    for typ in ("단독", "홑벌이", "맞벌이"):
        for year in (2026, 2027):
            got = call("earnedIncomeCredit", x, typ, year)
            py = py_eitc(x, typ, year)
            check("EITC 대조 %d %s %s → %s" % (year, typ, format(x, ","), format(py, ",")),
                  got["amount"] == py, "got=%s py=%s" % (got["amount"], py))

check("EITC 음수 → 0", call("earnedIncomeCredit", -100, "단독", 2027)["amount"] == 0)
check("EITC NaN → 0", call_raw("W.earnedIncomeCredit(NaN, '단독', 2027).amount") == 0)
check("EITC 잘못된 가구유형 → 단독 처리", call("earnedIncomeCredit", 9000000, "이상한유형", 2027)["householdType"] == "단독")

print("8) 자녀장려금 — 시행령 산정표 대조")
ctc_cases = [
    # (총급여, 자녀수, 유형, 기대 1인당, 기대 총액)
    (15000000, 1, "홑벌이", 1000000, 1000000),
    (25000000, 1, "홑벌이", 960000, 960000),
    (30000000, 1, "홑벌이", 909000, 909000),
    (40000000, 1, "홑벌이", 807000, 807000),
    (40000000, 2, "홑벌이", 807000, 1614000),
    (50000000, 1, "홑벌이", 705000, 705000),
    (60000000, 1, "홑벌이", 603000, 603000),
    (69000000, 1, "홑벌이", 511000, 511000),
    (15000000, 1, "맞벌이", 1000000, 1000000),
    (30000000, 1, "맞벌이", 945000, 945000),
    (40000000, 1, "맞벌이", 834000, 834000),
    (50000000, 1, "맞벌이", 723000, 723000),
    (60000000, 1, "맞벌이", 612000, 612000),
    (69000000, 1, "맞벌이", 512000, 512000),
    (69999999, 1, "홑벌이", 501000, 501000),
]
for x, kids, typ, per, total in ctc_cases:
    got = call("childCredit", x, kids, typ)
    exp_per, exp_total = py_ctc(x, kids, typ)
    check("CTC %s %s %s자녀 → 1인당 %s·총 %s" % (typ, format(x, ","), kids, format(per, ","), format(total, ",")),
          got["perChild"] == per and got["amount"] == total and got["eligible"] is True,
          "got per=%s total=%s" % (got["perChild"], got["amount"]))
    check("  독립계산 일치", exp_per == per and exp_total == total, "py per=%s total=%s" % (exp_per, exp_total))

check("CTC 7,000만원 → 0", call("childCredit", 70000000, 1, "홑벌이")["amount"] == 0)
check("CTC 단독가구 → 0", call("childCredit", 15000000, 1, "단독")["amount"] == 0)
check("CTC 자녀 0명 → 0", call("childCredit", 15000000, 0, "홑벌이")["amount"] == 0)
check("CTC 맞벌이 500만원 → 0", call("childCredit", 5000000, 1, "맞벌이")["amount"] == 0)
check("CTC 음수 소득 → 0", call("childCredit", -100, 1, "홑벌이")["amount"] == 0)
check("CTC NaN 소득 → 0", call_raw("W.childCredit(NaN, 1, '홑벌이').amount") == 0)
check("CTC 소득 0원(소득 없음) → 0", call("childCredit", 0, 1, "홑벌이")["amount"] == 0)

print("9) 부모급여 / 아이맞이지원금")
check("0세 → 부모급여 월 100만원", call("parentBenefit", "age0")["existingMonthly"] == 1000000)
check("1세 → 부모급여 월 50만원", call("parentBenefit", "age1")["existingMonthly"] == 500000)
check("해당 없음 → applicable false", call("parentBenefit", "none")["applicable"] is False)
check("잘못된 값 → applicable false", call("parentBenefit", "abc")["applicable"] is False)
pb = call("parentBenefit", "age0")
check("아이맞이지원금 첫째 1,000만·둘째 1,200만·셋째 1,500만",
      pb["reformedWelcome"]["1"] == 10000000 and pb["reformedWelcome"]["2"] == 12000000 and pb["reformedWelcome"]["3"] == 15000000)
check("아동기본수당 월 20만원·가정양육 가산 월 30만원",
      pb["reformedBasicMonthly"] == 200000 and pb["reformedHomeCareAddMonthly"] == 300000)

print("10) 청년월세 지원")
yr = call("youthRent", {"youth": True, "housing": "월세", "income": 1500000, "householdSize": 1})
check("2026 1인 60% 기준 = 1,538,543원", yr["threshold2026"] == 1538543, str(yr["threshold2026"]))
check("2027 1인 100% 기준 = 2,736,042원", yr["threshold2027Plan"] == 2736042, str(yr["threshold2027Plan"]))
check("월 150만원 → 2026 기준·2027 예정 기준 모두 충족", yr["eligible2026"] and yr["eligible2027Plan"])
yr = call("youthRent", {"youth": True, "housing": "월세", "income": 1600000, "householdSize": 1})
check("월 160만원 → 2026 기준 미달, 2027 예정 기준 충족", (not yr["eligible2026"]) and yr["eligible2027Plan"])
yr = call("youthRent", {"youth": True, "housing": "월세", "income": 2736042, "householdSize": 1})
check("월 2,736,042원(경계) → 2027 예정 기준 충족", yr["eligible2027Plan"] is True)
yr = call("youthRent", {"youth": True, "housing": "월세", "income": 2736043, "householdSize": 1})
check("월 2,736,043원(1원 초과) → 2027 예정 기준 미달", yr["eligible2027Plan"] is False)
yr = call("youthRent", {"youth": True, "housing": "전세", "income": 1000000, "householdSize": 1})
check("월세 아님 → applicable false", yr["applicable"] is False)
yr = call("youthRent", {"youth": False, "housing": "월세", "income": 1000000, "householdSize": 1})
check("청년 아님 → applicable false", yr["applicable"] is False)
yr = call("youthRent", {"youth": True, "housing": "월세", "income": -5, "householdSize": 1})
check("음수 소득 → 0 처리 후 충족", yr["eligible2027Plan"] is True)

print("11) 국민취업지원제도·문화누리카드")
emp = call("employmentSupport", {"jobSeeking": True, "income": 1641625, "householdSize": 1})
check("1인 1,641,625원 구직 중 → I유형 충족(경계)", emp["eligibleType1"] is True)
emp = call("employmentSupport", {"jobSeeking": True, "income": 1641626, "householdSize": 1})
check("1인 1,641,626원 → I유형 미달, II유형 충족", (not emp["eligibleType1"]) and emp["eligibleType2"])
emp = call("employmentSupport", {"jobSeeking": False, "income": 1000000, "householdSize": 1})
check("구직 중 아님 → applicable false·미충족", emp["applicable"] is False and emp["eligibleType1"] is False)
cul = call("cultureCard", 1368021, 1, 2027)
check("1인 1,368,021원(50% 경계) → 문화누리 대상", cul["eligible"] is True and cul["threshold"] == 1368021)
cul = call("cultureCard", 1368022, 1, 2027)
check("1인 1,368,022원 → 문화누리 미대상", cul["eligible"] is False)

print("12) 통합 진단 diagnose() 시나리오")
# 시나리오 A: 4인 홑벌이, 월 200만원, 자녀 2명(0세 포함), 직장인
inp_a = {"householdSize": 4, "monthlyIncome": 2000000, "householdType": "홑벌이",
         "ageBand": "adult", "housing": "전세", "children": 2, "infant": "age0",
         "jobSeeking": False, "hasIncome": True}
a = call("diagnose", inp_a)
check("A: 2027 4인 중위소득 6,929,885원", a["median2027"] == 6929885)
check("A: 2027 28.9% / 2026 30.8%", a["pct2027"] == 28.9 and a["pct2026"] == 30.8,
      "%s / %s" % (a["pct2027"], a["pct2026"]))
a_ids = [c["id"] for c in a["cards"]]
check("A: 생계·의료·주거·교육 카드 포함",
      all(("bl-" + k) in a_ids for k in ("생계", "의료", "주거", "교육")), str(a_ids))
check("A: 생계급여 예상 월 217,563원", a["basic2027"]["estimatedLivingBenefit"] == 217563)
check("A: 근로장려금(연 2,400만원) 2026·2027 모두 대상", a["eitc2026"]["eligible"] and a["eitc2027"]["eligible"])
check("A: 근로장려금 2026년 소득분 = 홑벌이 점감구간",
      a["eitc2026"]["amount"] == py_eitc(24000000, "홑벌이", 2026))
check("A: 자녀장려금 2명 = 2 × 1인당", a["childCredit"]["amount"] == 2 * py_ctc(24000000, 1, "홑벌이")[0])
check("A: 부모급여 카드 포함", "parent" in a_ids)
check("A: 문화누리 카드 포함(29% ≤ 50%)", "culture" in a_ids)
check("A: 청년월세 카드 없음(청년 아님)", "youth-rent" not in a_ids)
check("A: 국민취업 카드 없음(구직 아님)", "employment" not in a_ids)

# 시나리오 B: 1인 청년 월세, 월 160만원, 구직 중
inp_b = {"householdSize": 1, "monthlyIncome": 1600000, "householdType": "단독",
         "ageBand": "youth", "housing": "월세", "children": 0, "infant": "none",
         "jobSeeking": True, "hasIncome": True}
b = call("diagnose", inp_b)
b_ids = [c["id"] for c in b["cards"]]
check("B: 2027 58.5% (1,600,000 / 2,736,042)", b["pct2027"] == 58.5, str(b["pct2027"]))
check("B: 생계·의료·주거·교육 모두 불통과(58.5% > 50%)",
      all(not b["basic2027"]["items"][k]["eligible"] for k in RATIO))
check("B: 청년월세 카드 포함", "youth-rent" in b_ids, str(b_ids))
check("B: 국민취업 I유형 카드 포함", "employment" in b_ids)
check("B: 문화누리 카드 없음(58.5% > 50%)", "culture" not in b_ids)
check("B: 근로장려금 카드 포함(연 1,920만원)", "eitc" in b_ids)
check("B: 부모급여·자녀장려금 카드 없음", "parent" not in b_ids and "ctc" not in b_ids)

# 시나리오 C: 5인, 월 1,000만원 → 대상 없음
inp_c = {"householdSize": 5, "monthlyIncome": 10000000, "householdType": "맞벌이",
         "ageBand": "adult", "housing": "자가", "children": 0, "infant": "none",
         "jobSeeking": False, "hasIncome": True}
c = call("diagnose", inp_c)
check("C: 2027 124.0% (10,000,000 / 8,063,019)", c["pct2027"] == 124.0, str(c["pct2027"]))
check("C: 카드 0개", len(c["cards"]) == 0, str([x["id"] for x in c["cards"]]))
check("C: 근로장려금·자녀장려금 모두 해당 없음", (not c["eitc2027"]["eligible"]) and (not c["childCredit"]["eligible"]))

# 시나리오 D: 4인, 3,300,000원 → 교육급여만 통과
inp_d = {"householdSize": 4, "monthlyIncome": 3400000, "householdType": "홑벌이",
         "ageBand": "adult", "housing": "월세", "children": 1, "infant": "none",
         "jobSeeking": False, "hasIncome": True}
d = call("diagnose", inp_d)
d_ids = [x["id"] for x in d["cards"]]
check("D: 49.1% (3,400,000 / 6,929,885)", d["pct2027"] == 49.1, str(d["pct2027"]))
check("D: 교육급여 카드만 기초생활 카드로 포함", "bl-교육" in d_ids and "bl-주거" not in d_ids and "bl-생계" not in d_ids)
check("D: 문화누리 카드 포함(49.1% ≤ 50%)", "culture" in d_ids)

# 시나리오 E: 잘못된 입력(NaN·음수·문자)에도 예외 없이 안전 반환
e = call_raw("""(() => {
  var r = W.diagnose({householdSize: 'abc', monthlyIncome: NaN, householdType: 'x',
    ageBand: 'x', housing: 'x', children: -5, infant: 'x', jobSeeking: false, hasIncome: false});
  return {n: r.householdSize, income: r.income, pct: r.pct2027, cardCount: r.cards.length};
})()""")
check("E: 잘못된 입력 → 가구원 1인·소득 0·카드 안전 처리",
      e["n"] == 1 and e["income"] == 0 and e["pct"] == 0 and e["cardCount"] >= 4, str(e))
check("E: diagnose(null) 안전", call_raw("W.diagnose(null).householdSize") == 1)

print("13) 메타 정보")
rules = call_raw("W.RULES")
check("검증 기준일 2026-12-24", rules["verifiedOn"] == "2026-12-24")
check("2027년 4인 기준중위소득 6,929,885원", rules["median"]["2027"][4] == 6929885)
assump = call_raw("W.diagnose({householdSize:4, monthlyIncome:2000000}).assumptions")
check("단순화 가정 transparency 배열 존재", isinstance(assump, list) and len(assump) >= 5, str(len(assump)))

print("\n================ 결과: %d PASS / %d FAIL ================" % (PASS, FAIL))
sys.exit(0 if FAIL == 0 else 1)

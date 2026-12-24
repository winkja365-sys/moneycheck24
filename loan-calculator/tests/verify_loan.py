#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
대출 이자·월 상환액 계산기(loan-calculator) 검증 스크립트.

1) loan.js 상환 엔진을 QuickJS로 실행해 원리금균등·원금균등·만기일시 3가지 공식을
   독립 구현(Python)과 대조한다. (0% 무이자, 거치기간, 경계값, 무작위 120건 포함)
2) loan-calculator/index.html 정적 검증(태그 균형·JSON-LD·AdSense·내부 링크)
   + 가짜 DOM으로 인라인 UI 스크립트 실행 결과 점검.

실행: python3 loan-calculator/tests/verify_loan.py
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
CALC_DIR = os.path.abspath(os.path.join(HERE, ".."))
ROOT = os.path.abspath(os.path.join(CALC_DIR, ".."))
LOAN_JS = os.path.join(CALC_DIR, "loan.js")
INDEX = os.path.join(CALC_DIR, "index.html")

ADSENSE_SNIPPET = '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-2464019380900586" crossorigin="anonymous"></script>'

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


def jsround(x):
    return int(math.floor(x + 0.5 + 1e-9))


# ---------------------------------------------------------------------------
# 1. JS 엔진 로드
# ---------------------------------------------------------------------------
with open(LOAN_JS, "r", encoding="utf-8") as f:
    js_src = f.read()

ctx = quickjs.Context()
ctx.eval(js_src)
ctx.eval("var LC = (typeof module === 'object' && module.exports) ? module.exports : LoanCalc;")


def js(expr):
    return ctx.eval(expr)


def js_compare(inp):
    return json.loads(ctx.eval("JSON.stringify(LC.compareAll(%s))" % json.dumps(inp)))


def js_level(principal, annual_rate, months):
    return json.loads(ctx.eval("JSON.stringify(LC.levelPayment(%s, %s, %s))" % (
        json.dumps(principal), json.dumps(annual_rate / 100.0 / 12.0), json.dumps(months))))


# ---------------------------------------------------------------------------
# 2. 독립 Python 참조 구현 (같은 공식을 따로 작성)
# ---------------------------------------------------------------------------
def ref_schedule(kind, P, rate_pct, n, g):
    i = rate_pct / 100.0 / 12.0
    m = n - g
    rows = []
    if P <= 0 or n <= 0:
        return rows
    bal = float(P)
    if kind == "equalPI":
        if i == 0:
            A = P / float(m)
        else:
            A = P * i * (1 + i) ** m / ((1 + i) ** m - 1)
    else:
        A = None
    eq_prin = P / float(m)
    for k in range(1, n + 1):
        interest = bal * i
        if kind == "equalPI":
            if k <= g:
                prin = 0.0
                pay = interest
            else:
                prin = bal if k == n else A - interest
                if prin < 0:
                    prin = 0.0
                if prin > bal:
                    prin = bal
                pay = prin + interest
        elif kind == "equalPrincipal":
            if k <= g:
                prin = 0.0
                pay = interest
            else:
                prin = bal if k == n else eq_prin
                if prin > bal:
                    prin = bal
                pay = prin + interest
        else:  # bullet
            if k == n:
                prin = bal
                pay = prin + interest
            else:
                prin = 0.0
                pay = interest
        bal -= prin
        if k == n:
            bal = 0.0
        rows.append((pay, prin, interest, bal))
    return rows


def ref_summary(kind, P, rate_pct, n, g):
    rows = ref_schedule(kind, P, rate_pct, n, g)
    if not rows:
        return dict(first=0, last=0, min=0, max=0, totalInterest=0, totalPayment=0)
    return dict(
        first=jsround(rows[0][0]),
        last=jsround(rows[-1][0]),
        min=jsround(min(r[0] for r in rows)),
        max=jsround(max(r[0] for r in rows)),
        totalInterest=jsround(sum(r[2] for r in rows)),
        totalPayment=jsround(sum(r[0] for r in rows)),
    )


# ---------------------------------------------------------------------------
# 3. 공식별 고정 케이스
# ---------------------------------------------------------------------------
print("### 1. 원리금균등상환 공식")
r = js_compare(dict(principal=300000000, annualRate=4.0, months=360, graceMonths=0))
pi = r["byId"]["equalPI"]
check("3억·4%·30년 월 납부액 1,432,246원", pi["firstPayment"] == 1432246 and pi["lastPayment"] == 1432246, str(pi["firstPayment"]))
check("3억·4%·30년 총 이자 215,608,519원", pi["totalInterest"] == 215608519, str(pi["totalInterest"]))
check("3억·4%·30년 총 상환액 515,608,519원", pi["totalPayment"] == 515608519, str(pi["totalPayment"]))
check("첫 달 원금 432,246원·이자 1,000,000원",
      pi["schedule"][0]["principal"] == 432246 and pi["schedule"][0]["interest"] == 1000000,
      str(pi["schedule"][0]))
check("마지막 달 잔여 원금 0원", pi["schedule"][-1]["balance"] == 0, str(pi["schedule"][-1]))
check("월 납부액 고정", pi["minPayment"] == pi["maxPayment"] == 1432246)

# levelPayment 공식 직접 대조
A = js_level(300000000, 4.0, 360)
ref_A = 300000000 * (4.0 / 1200.0) * (1 + 4.0 / 1200.0) ** 360 / ((1 + 4.0 / 1200.0) ** 360 - 1)
check("levelPayment 공식 일치", abs(A - ref_A) < 1e-6, "%r vs %r" % (A, ref_A))

print("\n### 2. 원금균등상환 공식")
ep = r["byId"]["equalPrincipal"]
check("3억·4%·30년 첫 달 1,833,333원", ep["firstPayment"] == 1833333, str(ep["firstPayment"]))
check("3억·4%·30년 마지막 달 836,111원", ep["lastPayment"] == 836111, str(ep["lastPayment"]))
check("3억·4%·30년 총 이자 180,500,000원", ep["totalInterest"] == 180500000, str(ep["totalInterest"]))
check("총 상환액 480,500,000원", ep["totalPayment"] == 480500000, str(ep["totalPayment"]))
check("매월 원금 833,333원 전후로 균등",
      abs(ep["schedule"][0]["principal"] - 833333) <= 1 and abs(ep["schedule"][1]["principal"] - 833333) <= 1,
      str(ep["schedule"][:2]))
check("월 납부액 매월 감소", ep["firstPayment"] > ep["lastPayment"])

print("\n### 3. 만기일시상환 공식")
bu = r["byId"]["bullet"]
check("3억·4%·30년 첫 달 이자 1,000,000원", bu["firstPayment"] == 1000000, str(bu["firstPayment"]))
check("마지막 달 301,000,000원 (원금+이자)", bu["lastPayment"] == 301000000, str(bu["lastPayment"]))
check("총 이자 360,000,000원", bu["totalInterest"] == 360000000, str(bu["totalInterest"]))
check("총 상환액 660,000,000원", bu["totalPayment"] == 660000000, str(bu["totalPayment"]))
check("만기 전 잔액 3억 유지", bu["schedule"][0]["balance"] == 300000000 and bu["schedule"][-2]["balance"] == 300000000)

print("\n### 4. 0% 무이자 엣지 케이스")
z = js_compare(dict(principal=300000000, annualRate=0, months=360, graceMonths=0))
zpi, zep, zbu = z["byId"]["equalPI"], z["byId"]["equalPrincipal"], z["byId"]["bullet"]
check("0% 원리금균등 월 833,333원·총 이자 0원",
      zpi["firstPayment"] == 833333 and zpi["lastPayment"] == 833333 and zpi["totalInterest"] == 0,
      str((zpi["firstPayment"], zpi["lastPayment"], zpi["totalInterest"])))
check("0% 원금균등 월 833,333원·총 이자 0원",
      zep["firstPayment"] == 833333 and zep["lastPayment"] == 833333 and zep["totalInterest"] == 0)
check("0% 만기일시 월 0원·마지막 3억·총 이자 0원",
      zbu["firstPayment"] == 0 and zbu["lastPayment"] == 300000000 and zbu["totalInterest"] == 0,
      str((zbu["firstPayment"], zbu["lastPayment"], zbu["totalInterest"])))
check("0% 총 상환액 = 원금 (3방식 모두)",
      zpi["totalPayment"] == zep["totalPayment"] == zbu["totalPayment"] == 300000000)
check("0% NaN 없음", all(not math.isnan(x["totalInterest"]) for x in z["results"]))

# 0% + 거치기간
z0g = js_compare(dict(principal=12000000, annualRate=0, months=24, graceMonths=6))
check("0%·거치 6개월 원리금균등: 거치 중 0원, 거치 후 666,667원",
      z0g["byId"]["equalPI"]["firstPayment"] == 0 and z0g["byId"]["equalPI"]["regularPayment"] == 666667,
      str((z0g["byId"]["equalPI"]["firstPayment"], z0g["byId"]["equalPI"]["regularPayment"])))
check("0%·거치 6개월 총 이자 0원", z0g["byId"]["equalPI"]["totalInterest"] == 0)

print("\n### 5. 거치기간 케이스")
g12 = js_compare(dict(principal=300000000, annualRate=4.0, months=360, graceMonths=12))
g_pi, g_ep, g_bu = g12["byId"]["equalPI"], g12["byId"]["equalPrincipal"], g12["byId"]["bullet"]
check("거치 12개월 원리금균등: 첫 달 1,000,000원(이자만)",
      g_pi["firstPayment"] == 1000000, str(g_pi["firstPayment"]))
check("거치 12개월 원리금균등: 거치 후 월 1,457,920원",
      g_pi["regularPayment"] == 1457920 and g_pi["lastPayment"] == 1457920,
      str((g_pi["regularPayment"], g_pi["lastPayment"])))
check("거치 12개월 원리금균등: 총 이자 219,356,298원",
      g_pi["totalInterest"] == 219356298, str(g_pi["totalInterest"]))
check("거치 12개월 원금균등: 첫 달 1,000,000원, 거치 후 첫 달 1,862,069원",
      g_ep["firstPayment"] == 1000000 and g_ep["regularPayment"] == 1862069,
      str((g_ep["firstPayment"], g_ep["regularPayment"])))
check("거치 12개월 원금균등: 총 이자 186,500,000원",
      g_ep["totalInterest"] == 186500000, str(g_ep["totalInterest"]))
check("거치 12개월 만기일시: 거치 없음과 동일",
      g_bu["totalInterest"] == bu["totalInterest"] and g_bu["lastPayment"] == bu["lastPayment"])
check("거치 12개월 잔액: 거치 끝까지 원금 3억 유지",
      g_pi["schedule"][11]["balance"] == 300000000 and g_pi["schedule"][11]["principal"] == 0,
      str(g_pi["schedule"][11]))
check("거치 중 원금 합계 0, 마지막 잔액 0",
      sum(x["principal"] for x in g_pi["schedule"][:12]) == 0 and g_pi["schedule"][-1]["balance"] == 0)

# 거치가 기간을 넘는 입력은 n-1로 제한
gcap = js_compare(dict(principal=10000000, annualRate=5.0, months=12, graceMonths=99))
check("거치 99개월 요청 → 11개월로 제한(마지막 1개월 상환)",
      gcap["inputs"]["graceMonths"] == 11 and gcap["byId"]["equalPI"]["schedule"][-1]["balance"] == 0,
      str(gcap["inputs"]))

print("\n### 6. 경계값·입력 정규화")
neg = js_compare(dict(principal=-500, annualRate=-3, months=-12, graceMonths=-1))
check("음수 입력 → 0으로 정규화",
      neg["inputs"]["principal"] == 0 and neg["inputs"]["annualRate"] == 0 and neg["inputs"]["months"] == 0
      and neg["byId"]["equalPI"]["totalInterest"] == 0)
nanv = js_compare(dict(principal="abc", annualRate=None, months="x", graceMonths=None))
check("NaN/None 입력 → 0으로 정규화", nanv["inputs"]["months"] == 0 and nanv["results"][0]["totalPayment"] == 0)
big = js_compare(dict(principal=100000000, annualRate=12, months=360, graceMonths=0))
check("12%·360개월 원리금균등 > 원금균등 > 0 (총 이자 순서)",
      big["byId"]["bullet"]["totalInterest"] > big["byId"]["equalPI"]["totalInterest"] > big["byId"]["equalPrincipal"]["totalInterest"] > 0,
      str([big["byId"][k]["totalInterest"] for k in ("equalPI", "equalPrincipal", "bullet")]))
check("최소 이자 방식 = 원금균등, 최대 = 만기일시",
      big["lowestInterestId"] == "equalPrincipal" and big["highestInterestId"] == "bullet")
check("interestSpread = 최대 - 최소",
      big["interestSpread"] == big["byId"]["bullet"]["totalInterest"] - big["byId"]["equalPrincipal"]["totalInterest"])

# 1개월 단기
one = js_compare(dict(principal=1200000, annualRate=12, months=1, graceMonths=0))
check("1개월 대출: 이자 12,000원, 원리금균등·원금균등·만기일시 모두 1,212,000원",
      one["byId"]["equalPI"]["totalInterest"] == 12000 and one["byId"]["equalPI"]["lastPayment"] == 1212000
      and one["byId"]["bullet"]["lastPayment"] == 1212000,
      str(one["byId"]["equalPI"]))

# 매월 상환 후 잔액이 0 미만으로 내려가지 않고, 원금 합계 = 원금
inv_bad = []
for inp in [dict(principal=300000000, annualRate=4.0, months=360, graceMonths=0),
            dict(principal=50000000, annualRate=5.5, months=120, graceMonths=24),
            dict(principal=100000000, annualRate=0, months=60, graceMonths=12),
            dict(principal=12000000, annualRate=7.25, months=36, graceMonths=6)]:
    rr = js_compare(inp)
    P = rr["inputs"]["principal"]
    for x in rr["results"]:
        psum = sum(s["principal"] for s in x["schedule"])
        tol = len(x["schedule"]) + 1  # 월별 원 단위 반올림 오차 허용
        if abs(x["_principalSum"] - P) > 0.01 or abs(psum - P) > tol or x["schedule"][-1]["balance"] != 0 or any(s["balance"] < 0 for s in x["schedule"]):
            inv_bad.append((inp, x["id"], psum, x["_principalSum"], x["schedule"][-1]["balance"]))
check("원금 합계 = 대출 원금, 잔액 음수 없음, 마지막 잔액 0", not inv_bad, str(inv_bad[:2]))

print("\n### 7. 무작위 120건 JS ↔ Python 독립 구현 대조")
random.seed(20261224)
mismatch = []
for n in range(120):
    P = random.choice([0, 1000000, 12000000, 50000000, 100000000, 300000000, 500000000, 1000000000])
    rate = random.choice([0, 0.5, 1.9, 3.25, 4.0, 4.5, 5.8, 7.0, 12.0])
    months = random.choice([1, 6, 12, 24, 36, 60, 120, 240, 360, 480])
    grace = random.choice([0, 0, 0, 3, 6, 12, 24, max(0, months - 1)])
    inp = dict(principal=P, annualRate=rate, months=months, graceMonths=grace)
    rr = js_compare(inp)
    p = rr["inputs"]
    for kind in ("equalPI", "equalPrincipal", "bullet"):
        x = rr["byId"][kind]
        ref = ref_summary(kind, p["principal"], p["annualRate"], p["months"], p["graceMonths"])
        got = dict(first=x["firstPayment"], last=x["lastPayment"], min=x["minPayment"], max=x["maxPayment"],
                   totalInterest=x["totalInterest"], totalPayment=x["totalPayment"])
        # 반올림 1원 오차 허용
        for k in ref:
            if abs(ref[k] - got[k]) > 1:
                mismatch.append((inp, kind, k, got[k], ref[k]))
if not mismatch:
    PASS += 1
    print("  [PASS] 120건 × 3방식 모두 Python 참조 구현과 일치(±1원)")
else:
    FAIL += 1
    print("  [FAIL] %d건 불일치: %s" % (len(mismatch), str(mismatch[:3])))

# ---------------------------------------------------------------------------
# 4. HTML 정적 검증
# ---------------------------------------------------------------------------
with open(INDEX, "r", encoding="utf-8") as f:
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
        self.links = []
        self._in_script = False
        self._script_type = ""
        self._script_src = ""
        self._buf = []
        self.tag_errors = []
        self.inputs = {}

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if "id" in d:
            self.ids[d["id"]] = self.ids.get(d["id"], 0) + 1
        if tag == "label" and "for" in d:
            self.labels.append(d["for"])
        if tag == "input":
            self.inputs[d.get("id", "")] = {
                "value": d.get("value", ""),
                "checked": "checked" in d,
                "type": d.get("type", "text"),
            }
        if tag == "select":
            self.inputs.setdefault(d.get("id", ""), {"value": "", "checked": False, "type": "select"})
            self._current_select = d.get("id", "")
        if tag == "option" and getattr(self, "_current_select", None):
            cur = self.inputs[self._current_select]
            if "selected" in d or cur["value"] == "":
                cur["value"] = d.get("value", "")
        if tag == "a" and "href" in d:
            self.links.append(("a", d["href"]))
        if tag == "link" and "href" in d:
            self.links.append(("link", d["href"]))
        if tag == "script":
            self._in_script = True
            self._script_type = d.get("type", "")
            self._script_src = d.get("src", "")
            self._buf = []
            if self._script_src:
                self.links.append(("script", self._script_src))
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        pass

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
            self.tag_errors.append("mismatched </%s> (open: %s)" % (tag, self.stack[-1]))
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

print("\n### 8. HTML 구조·SEO·AdSense")
check("태그 균형 오류 없음", not an.tag_errors and not an.stack, str(an.tag_errors[:3] + an.stack[:3]))
dups = [k for k, v in an.ids.items() if v > 1]
check("id 중복 없음", not dups, str(dups))
missing_labels = [l for l in an.labels if l not in an.ids]
check("모든 label for가 존재하는 id를 가리킴", not missing_labels, str(missing_labels))
check("필수 입력 id 존재", all(i in an.ids for i in ("principal", "rate", "term-years", "term-months", "grace")),
      str([i for i in ("principal", "rate", "term-years", "term-months", "grace") if i not in an.ids]))
check("필수 출력 컨테이너 존재",
      all(i in an.ids for i in ("result", "compare-body", "bars", "sched-equalPI", "sched-equalPrincipal", "sched-bullet")))

check("<title>에 대출 계산기 포함", "<title>" in html and "대출 이자·월 상환액 계산기" in html)
check("meta description 120자 이상", 'name="description"' in html and
      len(re.search(r'name="description" content="([^"]*)"', html).group(1)) >= 120)
check("Open Graph 태그", all(k in html for k in ['property="og:title"', 'property="og:description"', 'property="og:url"']))
check("canonical 링크", 'rel="canonical" href="https://doncheck24.kr/loan-calculator/"' in html)
check("JSON-LD 파싱(전체)", all(json.loads(j) for j in an.jsonld))
types = [json.loads(j).get("@type") for j in an.jsonld]
check("JSON-LD: WebApplication·FAQPage·BreadcrumbList",
      types == ["WebApplication", "FAQPage", "BreadcrumbList"], str(types))
faq = json.loads(an.jsonld[1])
check("FAQ JSON-LD 6문항", len(faq.get("mainEntity", [])) == 6, str(len(faq.get("mainEntity", []))))
check("FAQ <details> 6개", html.count('<details class="faq"') == 6, str(html.count('<details class="faq"')))
crumbs = json.loads(an.jsonld[2])
check("BreadcrumbList 2항목(홈→대출 계산기)",
      len(crumbs.get("itemListElement", [])) == 2 and crumbs["itemListElement"][1]["item"] == "https://doncheck24.kr/loan-calculator/")
ad_slots = [c for c in an.comments if "AdSense Slot" in c]
check("AdSense Slot 주석 4개", len(ad_slots) == 4, str(len(ad_slots)))
check("AdSense 공식 스크립트 <head>에 정확히 1회",
      html.count(ADSENSE_SNIPPET) == 1 and ADSENSE_SNIPPET in html.split("</head>")[0])
_ads_rem = re.sub(r"<!--[\s\S]*?-->", "", html).replace(ADSENSE_SNIPPET, "")
check("추가 광고 단위/가짜 광고 없음", "adsbygoogle" not in _ads_rem and "googlesyndication" not in _ads_rem)
check("script src=loan.js 참조", '<script src="loan.js"></script>' in html)
check("인라인 script 1개", len(an.scripts) == 1, str(len(an.scripts)))
check("브랜드명 돈체크24·문의 이메일", "돈체크24" in html and "winkja365@gmail.com" in html)
check("외부 CDN/폰트 의존 없음(AdSense 제외)",
      not re.search(r'(src|href)="https?://(?!doncheck24\.kr)', html.replace(ADSENSE_SNIPPET, "")))
check("placeholder 문자열 없음", not any(p in html for p in ("YOUR-DOMAIN", "YOUR-EMAIL", "__STYLE__", "__ICON__")))
check("면책·개인정보 문구",
      "참고용 모의계산 도구" in html and "입력값은 서버로 전송되지 않고 브라우저에서만 계산됩니다." in html)

# 내부 상대 링크 실파일 존재
broken = []
for tag, href in an.links:
    if href.startswith(("http://", "https://", "mailto:", "#", "data:")):
        continue
    target = href.split("#")[0].split("?")[0]
    if target == "":
        continue
    base = CALC_DIR if tag in ("a", "link", "script") else CALC_DIR
    path = os.path.normpath(os.path.join(base, target))
    if os.path.isdir(path):
        path = os.path.join(path, "index.html")
    if not os.path.exists(path):
        broken.append(href)
check("내부 상대 링크 모두 실파일 존재", not broken, str(broken))

# 인라인 JS 문법
try:
    ctx2 = quickjs.Context()
    ctx2.eval("new Function(" + json.dumps(an.scripts[0]) + ");")
    check("인라인 JS 문법 검사", True)
except Exception as e:
    check("인라인 JS 문법 검사", False, str(e))

# ---------------------------------------------------------------------------
# 5. 가짜 DOM으로 인라인 UI 스크립트 실행
# ---------------------------------------------------------------------------
print("\n### 9. 가짜 DOM 렌더링")
seed = {}
for iid, v in an.inputs.items():
    if iid:
        seed[iid] = {"value": v["value"], "checked": bool(v["checked"])}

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
    setAttribute: function (k, v) { this._attrs[k] = v; },
    focus: function () {},
    reset: function () {}
  };
  return e;
}
function __get(id) { if (!__els[id]) __els[id] = __mk(id); return __els[id]; }
var document = {
  getElementById: function (id) { return __get(id); },
  querySelectorAll: function () { return []; }
};
var window = globalThis;
var location = { hash: '' };
var history = { replaceState: function () {} };
function setTimeout(fn) { fn(); return 1; }
function clearTimeout() {}
var console = { log: function(){}, error: function(e){ __errors.push(String(e && e.stack || e)); } };
var __errors = [];
""" % json.dumps(seed, ensure_ascii=False)

ctx2 = quickjs.Context()
ctx2.eval(harness)
ctx2.eval(js_src)
ctx2.eval("var LoanCalc = (typeof module === 'object' && module.exports) ? module.exports : LoanCalc;")
ctx2.eval(an.scripts[0])

errors = ctx2.eval("JSON.stringify(__errors)")
check("초기 렌더링 오류 없음", errors == "[]", errors[:300])
res = ctx2.eval("__get('result').innerHTML")
cmp_html = ctx2.eval("__get('compare-body').innerHTML")
bars_html = ctx2.eval("__get('bars').innerHTML")
sched_html = ctx2.eval("__get('sched-equalPI').innerHTML")
check("기본값(3억·4%·30년) 결과 렌더링: 1,432,246원",
      "1,432,246원" in res and "215,608,519원" in res, res[:160])
check("기본값: 원금균등 첫 달 1,833,333원 · 만기일시 301,000,000원",
      "1,833,333원" in res and "301,000,000원" in res)
check("비교표: 총 이자 3방식 · 최소 표시",
      "215,608,519원" in cmp_html and "180,500,000원" in cmp_html and "360,000,000원" in cmp_html and "가장 적음" in cmp_html)
check("막대 비교: 3행 · 원금의 71.9% 표시", bars_html.count("bar-row") == 3 and "71.9%" in bars_html, bars_html[:200])
check("막대 안내: 최대-최소 차이 179,500,000원 표시", "179,500,000원" in ctx2.eval("__get('bar-note').innerHTML"))
check("연차별 스케줄: 1년차~30년차 · 첫 12개월 월별", "30년차" in sched_html and "첫 12개월 월별 스케줄" in sched_html and "1회차" in sched_html)
_st = ctx2.eval("__get('sched-equalPI-total').innerHTML")
check("스케줄 합계 문구: 총 이자 215,608,519원 · 총 상환액 515,608,519원", "215,608,519원" in _st and "515,608,519원" in _st, _st)
check("모든 결과에 NaN/undefined 없음",
      all(t not in (res + cmp_html + bars_html + sched_html) for t in ("NaN", "undefined", "Infinity")))

# 시나리오: 0% 무이자
ctx2.eval("__get('rate').value = '0'; __get('loan-form')._handlers['input'][0]();")
res0 = ctx2.eval("__get('result').innerHTML")
cmp0 = ctx2.eval("__get('compare-body').innerHTML")
check("0% 시나리오: 833,333원·총 이자 0원 표시", "833,333원" in res0 and "0원" in res0, res0[:200])
check("0% 시나리오: 비교표 총 이자 0원", cmp0.count("0원") >= 3)

# 시나리오: 거치 12개월 · 연 4% 복원
ctx2.eval("__get('rate').value = '4.0'; __get('grace').value = '12'; __get('loan-form')._handlers['change'][0]();")
resg = ctx2.eval("__get('result').innerHTML")
check("거치 12개월 시나리오: 거치 후 1,457,920원 · 총 이자 219,356,298원",
      "1,457,920원" in resg and "219,356,298원" in resg, resg[:200])
check("거치 안내 문구: 총 상환 기간 360개월 · 거치 12개월 → 거치 후 348개월",
      "348개월" in ctx2.eval("__get('term-info').innerHTML"))

# 시나리오: 1억·4.5%·20년·거치 0
ctx2.eval("__get('principal').value = '10000'; __get('rate').value = '4.5'; __get('term-years').value = '20'; __get('term-months').value = '0'; __get('grace').value = '0'; __get('loan-form')._handlers['input'][0]();")
r1 = js_compare(dict(principal=100000000, annualRate=4.5, months=240, graceMonths=0))
res1 = ctx2.eval("__get('result').innerHTML")
check("시나리오(1억·4.5%·20년): JS 엔진 값과 화면 일치",
      format(r1["byId"]["equalPI"]["totalInterest"], ",") + "원" in res1 and format(r1["byId"]["equalPI"]["firstPayment"], ",") + "원" in res1,
      res1[:200])

# 초기화
ctx2.eval("__get('reset-btn')._handlers['click'][0]();")
check("초기화 후 기본값 복원",
      ctx2.eval("__get('principal').value") == "30000" and ctx2.eval("__get('rate').value") == "4.0"
      and ctx2.eval("__get('term-years').value") == "30" and "1,432,246원" in ctx2.eval("__get('result').innerHTML"))
errors = ctx2.eval("JSON.stringify(__errors)")
check("전체 시나리오 오류 없음", errors == "[]", errors[:300])

print("\n==================================================")
print("결과: PASS=%d, FAIL=%d" % (PASS, FAIL))
print("==================================================")
sys.exit(1 if FAIL else 0)

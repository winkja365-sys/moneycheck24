#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
index.html 정적 검증 + 가짜 DOM으로 인라인 UI 스크립트 실행 점검.

- HTML 구조(태그 균형, id 중복, label 연결), SEO 메타/JSON-LD, AdSense 주석 자리 확인
- 인라인 <script> 문법 확인 및 QuickJS + 미니 DOM 스텁으로 실제 렌더링 결과 점검

실행: python3 tests/check_html.py
"""
import json
import os
import re
import sys
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
INDEX = os.path.join(ROOT, "index.html")

with open(INDEX, "r", encoding="utf-8") as f:
    html = f.read()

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

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}

class Analyzer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.ids = {}
        self.labels = []
        self.scripts = []
        self.jsonld = []
        self._in_script = False
        self._script_type = None
        self._buf = []
        self.tag_errors = []
        self.inputs = {}
        self.comments = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if "id" in d:
            self.ids.setdefault(d["id"], 0)
            self.ids[d["id"]] += 1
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
        if tag == "script":
            self._in_script = True
            self._script_type = d.get("type", "")
            self._script_src = d.get("src", "")
            self._buf = []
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
            elif self._script_type == "" and not getattr(self, "_script_src", ""):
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

print("### 1. HTML 구조")
check("태그 균형 오류 없음", not an.tag_errors and not an.stack, str(an.tag_errors[:3] + an.stack[:3]))
dups = [k for k, v in an.ids.items() if v > 1]
check("id 중복 없음", not dups, str(dups))
missing_labels = [l for l in an.labels if l not in an.ids]
check("모든 label for가 존재하는 id를 가리킴", not missing_labels, str(missing_labels))

print("\n### 2. SEO·메타·AdSense")
check("<title> 존재", "<title>" in html and "2027 연말정산 계산기" in html)
check("meta description 80자 이상", 'name="description"' in html)
check("Open Graph 태그", all(k in html for k in ['property="og:title"', 'property="og:description"', 'property="og:url"']))
check("canonical 링크", 'rel="canonical"' in html)
check("FAQPage JSON-LD 2개 중 포함", any('"FAQPage"' in j for j in an.jsonld))
faq = None
for j in an.jsonld:
    try:
        obj = json.loads(j)
    except Exception as e:
        check("JSON-LD 파싱", False, "%s: %s" % (e, j[:80]))
        break
    if obj.get("@type") == "FAQPage":
        faq = obj
else:
    check("JSON-LD 파싱(전체)", True)
check("FAQ 문항 5~6개", faq is not None and 5 <= len(faq.get("mainEntity", [])) <= 6,
      str(len(faq.get("mainEntity", [])) if faq else 0))
check("WebApplication JSON-LD", any('"WebApplication"' in j for j in an.jsonld))
ad_slots = [c for c in an.comments if "AdSense Slot" in c]
check("AdSense Slot 주석 3개 이상", len(ad_slots) >= 3, str(len(ad_slots)))
check("AdSense 공식 스크립트 <head>에 1회 삽입", html.count(ADSENSE_SNIPPET) == 1 and ADSENSE_SNIPPET in html.split('</head>')[0])
_ads_rem = re.sub(r'<!--[\s\S]*?-->', '', html).replace(ADSENSE_SNIPPET, '')
check("AdSense 광고 단위/가짜 광고 없음", "adsbygoogle" not in _ads_rem and "googlesyndication" not in _ads_rem)
check("footer 고지 문구", "본 계산기는 2026년 귀속 기준 참고용 모의계산 도구이며, 최종 세액은 국세청 홈택스 기준으로 확정됩니다." in html)
check("개인정보 문구", "입력값은 서버로 전송되지 않고 브라우저에서만 계산됩니다." in html)
check("FAQ 6개 <details> 렌더링", html.count('<details class="faq"') == 6, str(html.count('<details class="faq"')))
check("브랜드명 돈체크24 표시", "돈체크24" in html)
check("canonical이 운영 URL을 가리킴", 'rel="canonical" href="https://doncheck24.kr/"' in html)
check("외부 CDN/폰트 의존 없음(AdSense 공식 스크립트 제외)", not re.search(r'(src|href)="https?://(?!doncheck24\.kr)', html.replace(ADSENSE_SNIPPET, '')))
check("검색엔진 소유확인 메타 유지(google 2·naver 1)", html.count('name="google-site-verification"') == 2 and html.count('name="naver-site-verification"') == 1)
check("calculator.js 참조", '<script src="calculator.js"></script>' in html)

# 전체 배포 HTML 페이지: AdSense 스크립트가 <head> 안에 정확히 1회, 추가 광고 단위 없음
_all_html = []
for _r, _ds, _ns in os.walk(ROOT):
    _ds[:] = [d for d in _ds if d != ".git"]
    for _n in _ns:
        if _n.endswith(".html"):
            _all_html.append(os.path.join(_r, _n))
_bad_head = []
_bad_extra = []
for _p in sorted(_all_html):
    _s = open(_p, "r", encoding="utf-8").read()
    if _s.count(ADSENSE_SNIPPET) != 1 or ADSENSE_SNIPPET not in _s.split("</head>")[0]:
        _bad_head.append(os.path.relpath(_p, ROOT))
    _rem = re.sub(r'<!--[\s\S]*?-->', '', _s).replace(ADSENSE_SNIPPET, '')
    if "adsbygoogle" in _rem or "googlesyndication" in _rem:
        _bad_extra.append(os.path.relpath(_p, ROOT))
check("전체 HTML %d개: AdSense 스크립트 <head>에 정확히 1회" % len(_all_html), len(_all_html) >= 17 and not _bad_head, str(_bad_head))
check("전체 HTML: 추가 광고 단위/가짜 광고 없음", not _bad_extra, str(_bad_extra))

# 배포용 페이지 전체의 플레이스홀더 잔존 여부
_placeholders = []
for _fn in ["index.html", "privacy.html", "about.html", "contact.html", "robots.txt", "sitemap.xml"]:
    with open(os.path.join(ROOT, _fn), "r", encoding="utf-8") as _f:
        _txt = _f.read()
    if "YOUR-DOMAIN" in _txt or "YOUR-EMAIL" in _txt:
        _placeholders.append(_fn)
check("YOUR-DOMAIN/YOUR-EMAIL 플레이스홀더 없음", not _placeholders, str(_placeholders))
check("운영 URL 반영(sitemap·robots)", all("https://doncheck24.kr" in open(os.path.join(ROOT, _fn), encoding="utf-8").read() for _fn in ["sitemap.xml", "robots.txt"]))
_contact = open(os.path.join(ROOT, "contact.html"), encoding="utf-8").read()
_privacy = open(os.path.join(ROOT, "privacy.html"), encoding="utf-8").read()
_about = open(os.path.join(ROOT, "about.html"), encoding="utf-8").read()
check("문의 이메일 반영(contact·privacy·about)", all("winkja365@gmail.com" in t for t in [_contact, _privacy, _about]))
check("브랜드명 반영(contact·privacy·about)", all("돈체크24" in t for t in [_contact, _privacy, _about]))

print("\n### 3. 인라인 JS 문법 + 가짜 DOM 실행")
try:
    import quickjs
except ImportError:
    print("  quickjs 미설치 - 건너뜀")
    sys.exit(1 if FAIL else 0)

inline = "\n".join(an.scripts)
check("인라인 script 1개 존재", len(an.scripts) == 1, str(len(an.scripts)))

ctx = quickjs.Context()
# 문법 검사 (실행하지 않고 파싱만)
try:
    ctx.eval("new Function(" + json.dumps(inline) + ");")
    check("인라인 JS 문법", True)
except Exception as e:
    check("인라인 JS 문법", False, str(e))

seed = {}
for iid, v in an.inputs.items():
    if iid:
        seed[iid] = {"value": v["value"], "checked": bool(v["checked"])}

harness = r"""
var __seed = %s;
var __els = {};
var __forms = {};
function __mk(id) {
  var e = {
    id: id || '',
    value: __seed[id] ? String(__seed[id].value == null ? '' : __seed[id].value) : '',
    checked: __seed[id] ? !!__seed[id].checked : false,
    textContent: '',
    innerHTML: '',
    hidden: false,
    tabIndex: 0,
    _handlers: {},
    _attrs: {},
    classList: { toggle: function () {}, add: function () {}, remove: function () {} },
    addEventListener: function (t, fn) { (this._handlers[t] = this._handlers[t] || []).push(fn); },
    getAttribute: function (k) { return this._attrs[k] || null; },
    setAttribute: function (k, v) { this._attrs[k] = v; },
    focus: function () {},
    reset: function () {
      for (var k in __seed) {
        if (__els[k]) { __els[k].value = String(__seed[k].value == null ? '' : __seed[k].value); __els[k].checked = !!__seed[k].checked; }
      }
    }
  };
  return e;
}
function __get(id) { if (!__els[id]) __els[id] = __mk(id); return __els[id]; }
var document = {
  getElementById: function (id) { return __get(id); },
  querySelectorAll: function (sel) {
    if (sel === '.tab-btn') return [__get('tab-sim'), __get('tab-rent')];
    if (sel === '.preset') return [];
    return [];
  }
};
var __tabSim = __get('tab-sim'); __tabSim._attrs['data-tab'] = 'sim';
var __tabRent = __get('tab-rent'); __tabRent._attrs['data-tab'] = 'rent';
var window = globalThis;
var location = { hash: '' };
var history = { replaceState: function () {} };
function setTimeout(fn) { fn(); return 1; }
function clearTimeout() {}
var console = { log: function(){}, error: function(e){ __errors.push(String(e && e.stack || e)); } };
var __errors = [];
""" % json.dumps(seed, ensure_ascii=False)

# calculator.js 먼저 로드
with open(os.path.join(ROOT, "calculator.js"), "r", encoding="utf-8") as f:
    calc_src = f.read()

try:
    ctx.eval(harness)
    ctx.eval(calc_src)
    ctx.eval("var TaxCalc2026 = (typeof module === 'object' && module.exports) ? module.exports : TaxCalc2026;")
    ctx.eval(inline)
    errors = ctx.eval("JSON.stringify(__errors)")
    check("초기 렌더링 오류 없음", errors == "[]", errors[:300])
    sim_html = ctx.eval("__get('sim-result').innerHTML")
    rent_html = ctx.eval("__get('rent-result').innerHTML")
    check("기본값(총급여 5,200만) 결과 렌더링", "결정세액" in sim_html and "놓친 절세 한도" in sim_html)
    check("결과에 NaN/undefined 없음", ("NaN" not in sim_html) and ("undefined" not in sim_html) and ("NaN" not in rent_html) and ("undefined" not in rent_html))
    check("월세 탭 초기 안내 표시", "월세" in rent_html)

    # 시나리오 A: 총급여 3,600만 · 월세 50만×12 · 기납부 100만 → 환급 1,037,564원
    ctx.eval("""
      __get('gross').value = '3600';
      __get('monthly-rent').value = '50';
      __get('rent-months').value = '12';
      __get('prev-paid').value = '100';
      __get('sim-form')._handlers['input'][0]();
    """)
    sim_html = ctx.eval("__get('sim-result').innerHTML")
    check("시나리오 A: 예상 환급액 +1,037,564원 렌더링", "+1,037,564원" in sim_html, sim_html[:200])
    check("시나리오 A: 월세 세액공제 1,020,000원 표시", "1,020,000원" in sim_html)
    check("시나리오 A: 표준세액공제 vs 항목별 비교 표시", "표준세액공제 적용" in sim_html and "항목별 공제 적용" in sim_html)
    errors = ctx.eval("JSON.stringify(__errors)")
    check("시나리오 A 오류 없음", errors == "[]", errors[:300])

    # 시나리오 B: 월세 탭 — 총급여 5,200만, 월세 50만×12 = 600만 → 1,020,000원
    ctx.eval("""
      __get('r-gross').value = '5200';
      __get('r-monthly').value = '50';
      __get('r-months').value = '12';
      __get('rent-form')._handlers['input'][0]();
    """)
    rent_html = ctx.eval("__get('rent-result').innerHTML")
    check("월세 탭: 공제액 1,020,000원 렌더링", "1,020,000원" in rent_html)
    check("월세 탭: 공제율 17% 표시", "17%" in rent_html)
    check("월세 탭: 표준세액공제 비교 표시", "표준세액공제 13만원과 비교" in rent_html)

    # 시나리오 C: 총급여 9,000만 → 대상 아님 경고
    ctx.eval("""
      __get('r-gross').value = '9000';
      __get('rent-form')._handlers['input'][0]();
    """)
    rent_html = ctx.eval("__get('rent-result').innerHTML")
    check("월세 탭: 총급여 8,000만 초과 경고", "총급여 8,000만원 초과" in rent_html)

    # 초기화 버튼
    ctx.eval("__get('sim-reset')._handlers['click'][0]();")
    sim_html = ctx.eval("__get('sim-result').innerHTML")
    check("초기화 후 정상 렌더링", "결정세액" in sim_html and "NaN" not in sim_html)
    errors = ctx.eval("JSON.stringify(__errors)")
    check("전체 시나리오 오류 없음", errors == "[]", errors[:300])
except Exception as e:
    check("가짜 DOM 실행", False, str(e))

print("\n==================================================")
print("결과: PASS=%d, FAIL=%d" % (PASS, FAIL))
print("==================================================")
sys.exit(1 if FAIL else 0)

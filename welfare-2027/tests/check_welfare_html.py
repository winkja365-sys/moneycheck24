#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
welfare-2027/index.html 정적 검증 + 가짜 DOM으로 인라인 UI 스크립트 실행 점검.

- HTML 구조(태그 균형, id 중복, label 연결), SEO 메타/JSON-LD, AdSense 주석 자리 확인
- 인라인 <script> 문법 확인 및 QuickJS + 미니 DOM 스텁으로 실제 렌더링 결과 점검

실행: python3 tests/check_welfare_html.py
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
        self._script_src = ""
        self._buf = []
        self.tag_errors = []
        self.inputs = {}
        self.comments = []
        self._current_select = None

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

print("### 1. HTML 구조")
check("태그 균형 오류 없음", not an.tag_errors and not an.stack, str(an.tag_errors[:3] + an.stack[:3]))
dups = [k for k, v in an.ids.items() if v > 1]
check("id 중복 없음", not dups, str(dups))
missing_labels = [l for l in an.labels if l not in an.ids]
check("모든 label for가 존재하는 id를 가리킴", not missing_labels, str(missing_labels))

print("\n### 2. SEO·메타·AdSense")
check("<title> 존재 + 2027 기준중위소득", "<title>" in html and "2027 기준중위소득" in html)
check("meta description 존재", 'name="description"' in html and len(html.split('name="description"')[1].split('>')[0]) > 80)
check("Open Graph 태그", all(k in html for k in ['property="og:title"', 'property="og:description"', 'property="og:url"']))
check("canonical 링크가 운영 URL", 'rel="canonical" href="https://doncheck24.kr/welfare-2027/"' in html)
faq = None
jsonld_ok = True
for j in an.jsonld:
    try:
        obj = json.loads(j)
    except Exception as e:
        jsonld_ok = False
        check("JSON-LD 파싱", False, "%s: %s" % (e, j[:80]))
        break
    if obj.get("@type") == "FAQPage":
        faq = obj
check("JSON-LD 파싱(전체)", jsonld_ok and len(an.jsonld) == 2, str(len(an.jsonld)))
check("FAQPage JSON-LD 문항 6개", faq is not None and len(faq.get("mainEntity", [])) == 6,
      str(len(faq.get("mainEntity", [])) if faq else 0))
check("FAQ <details> 6개 렌더링", html.count('<details class="faq"') == 6, str(html.count('<details class="faq"')))
check("WebApplication JSON-LD", any('"WebApplication"' in j for j in an.jsonld))
ad_slots = [c for c in an.comments if "AdSense Slot" in c]
check("AdSense Slot 주석 3개 이상", len(ad_slots) >= 3, str(len(ad_slots)))
_ADSENSE = '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-2464019380900586" crossorigin="anonymous"></script>'
check("AdSense 공식 스크립트 <head>에 1회 삽입", html.count(_ADSENSE) == 1 and _ADSENSE in html.split('</head>')[0])
_ads_rem = re.sub(r'<!--[\s\S]*?-->', '', html).replace(_ADSENSE, '')
check("AdSense 광고 단위/가짜 광고 없음", "adsbygoogle" not in _ads_rem and "googlesyndication" not in _ads_rem)
check("개인정보 문구", "입력값은 서버로 전송되지 않고 브라우저에서만 계산됩니다." in html)
check("브랜드명 돈체크24 표시", "돈체크24" in html)
check("공식 신청 링크(복지로·정부24·홈택스)", all(u in html for u in
      ["https://www.bokjiro.go.kr", "https://www.gov.kr", "https://www.hometax.go.kr"]))
check("내부 링크(../, ../salary-2027/, ../guides/)", all(u in html for u in
      ['href="../"', 'href="../salary-2027/"', 'href="../guides/"']))
check("welfare.js 참조", '<script src="welfare.js"></script>' in html)
check("연락처 이메일", "winkja365@gmail.com" in html)
# 외부 CDN/폰트 의존 없음 (공식 신청 링크 제외)
ext_assets = re.findall(r'(?:src|rel="stylesheet")="(https?://[^"]+)"', html.replace(_ADSENSE, ''))
check("외부 스크립트·스타일시트 의존 없음(AdSense 공식 제외)", not ext_assets, str(ext_assets))

print("\n### 3. 인라인 JS 문법 + 가짜 DOM 실행")
try:
    import quickjs
except ImportError:
    print("  quickjs 미설치 - 건너뜀")
    sys.exit(1 if FAIL else 0)

inline = "\n".join(an.scripts)
check("인라인 script 1개 존재", len(an.scripts) == 1, str(len(an.scripts)))

ctx = quickjs.Context()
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
function __mk(id) {
  var e = {
    id: id || '',
    value: __seed[id] ? String(__seed[id].value == null ? '' : __seed[id].value) : '',
    checked: __seed[id] ? !!__seed[id].checked : false,
    textContent: '', innerHTML: '', hidden: false,
    _handlers: {},
    addEventListener: function (t, fn) { (this._handlers[t] = this._handlers[t] || []).push(fn); },
    getAttribute: function (k) { return this._attrs ? this._attrs[k] : null; },
    setAttribute: function (k, v) { this._attrs = this._attrs || {}; this._attrs[k] = v; },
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
  querySelectorAll: function (sel) { return []; }
};
var window = globalThis;
var console = { log: function(){}, error: function(e){ __errors.push(String(e && e.stack || e)); } };
var __errors = [];
function setTimeout(fn) { fn(); return 1; }
function clearTimeout() {}
""" % json.dumps(seed, ensure_ascii=False)

with open(os.path.join(ROOT, "welfare.js"), "r", encoding="utf-8") as f:
    ws_src = f.read()

try:
    ctx.eval(harness)
    ctx.eval(ws_src)
    ctx.eval(inline)
    errors = ctx.eval("JSON.stringify(__errors)")
    check("초기 렌더링 오류 없음", errors == "[]", errors[:300])
    out = ctx.eval("__get('w-result').innerHTML")
    check("기본값(4인·월 260만) 결과 렌더링", "2027년 기준중위소득 대비" in out and "생계급여" in out)
    check("결과에 NaN/undefined 없음", ("NaN" not in out) and ("undefined" not in out))
    check("기본값: 4인 2027 기준 37.5% 렌더링", "37.5%" in out, out[:300])

    # 시나리오 A: 4인 · 월 200만 · 홑벌이 · 0세 자녀 있음
    ctx.eval("""
      __get('household').value = '4';
      __get('income').value = '200';
      __get('hhtype').value = '홑벌이';
      __get('ageband').value = 'adult';
      __get('housing').value = '전세';
      __get('children').value = '2';
      __get('infant').value = 'age0';
      __get('w-form')._handlers['input'][0]();
    """)
    out = ctx.eval("__get('w-result').innerHTML")
    check("A: 28.9% 렌더링", "28.9%" in out)
    check("A: 생계급여 월 217,563원 표시", "217,563원" in out)
    check("A: 부모급여 0세 카드 표시", "부모급여(0세)" in out and "1,000,000원" in out)
    check("A: 근로장려금 카드 표시", "근로장려금" in out)
    check("A: 자녀장려금 카드 표시", "자녀장려금" in out)
    check("A: 문화누리 카드 표시", "문화누리카드" in out)

    # 시나리오 B: 1인 청년 · 월 160만 · 월세 · 구직 중
    ctx.eval("""
      __get('household').value = '1';
      __get('income').value = '160';
      __get('hhtype').value = '단독';
      __get('ageband').value = 'youth';
      __get('housing').value = '월세';
      __get('children').value = '0';
      __get('infant').value = 'none';
      __get('jobseeking').checked = true;
      __get('hasincome').checked = true;
      __get('w-form')._handlers['input'][0]();
    """)
    out = ctx.eval("__get('w-result').innerHTML")
    check("B: 58.5% 렌더링", "58.5%" in out)
    check("B: 청년월세 지원 카드 표시", "청년월세 지원" in out)
    check("B: 국민취업지원제도 카드 표시", "국민취업지원제도" in out)
    check("B: 생계급여 초과 표시", "초과" in out)

    # 시나리오 C: 5인 · 월 1,000만 → 해당 카드 없음
    ctx.eval("""
      __get('household').value = '5';
      __get('income').value = '1000';
      __get('hhtype').value = '맞벌이';
      __get('ageband').value = 'adult';
      __get('housing').value = '자가';
      __get('children').value = '0';
      __get('infant').value = 'none';
      __get('jobseeking').checked = false;
      __get('w-form')._handlers['input'][0]();
    """)
    out = ctx.eval("__get('w-result').innerHTML")
    check("C: 124.0% 렌더링", "124.0%" in out)
    check("C: 진단되는 혜택 없음 안내", "진단되는 혜택이 없습니다" in out)

    # 시나리오 D: 음수/빈 입력에도 오류 없음
    ctx.eval("""
      __get('household').value = '4';
      __get('income').value = '-50';
      __get('w-form')._handlers['input'][0]();
    """)
    out = ctx.eval("__get('w-result').innerHTML")
    check("D: 음수 입력 → 0원·0.0% 안전 렌더링", "0.0%" in out and "NaN" not in out)

    # 초기화
    ctx.eval("__get('w-reset')._handlers['click'][0]();")
    out = ctx.eval("__get('w-result').innerHTML")
    check("초기화 후 정상 렌더링(37.5%)", "37.5%" in out and "NaN" not in out)
    errors = ctx.eval("JSON.stringify(__errors)")
    check("전체 시나리오 오류 없음", errors == "[]", errors[:300])
except Exception as e:
    check("가짜 DOM 실행", False, str(e))

print("\n==================================================")
print("결과: PASS=%d, FAIL=%d" % (PASS, FAIL))
print("==================================================")
sys.exit(1 if FAIL else 0)

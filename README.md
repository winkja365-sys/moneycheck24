# 🧮 돈체크24 — 2027 연말정산·월세 세액공제 계산기 (2026년 귀속)

**2026년 귀속(2027년 1~2월 정산) 기준**의 연말정산 환급금 시뮬레이터와 월세 세액공제 계산기, 2027 월급 실수령액 비교기, 정부지원금 진단기, 대출 이자·월 상환액 계산기(4호기), 그리고 SEO용 가이드 15편·FAQ를 담은 **정적(static) 웹사이트**입니다. 빌드 도구나 백엔드가 필요 없고, 파일만 올리면 GitHub Pages·Cloudflare Pages에서 그대로 동작합니다.

- 운영 사이트(Live): **https://doncheck24.kr/**
- GitHub 저장소: **https://github.com/winkja365-sys/moneycheck24** (public, GitHub Pages — `main` / `/`)
- 문의 이메일: **winkja365@gmail.com**
- 기준 확인일: **2026-12-24**
- 언어: 한국어
- 외부 의존성: 없음(시스템 폰트만 사용, 오프라인 동작)

---

## 1. 파일 구성

```
side-project/yearend-tax-2027/
├── index.html        # 메인 페이지(연말정산·월세 계산기 + 가이드 + FAQ + JSON-LD + AdSense 슬롯 주석)
├── calculator.js     # 계산 엔진(브라우저 전역 TaxCalc2026 / Node·QuickJS module.exports 동시 지원)
├── privacy.html      # 개인정보처리방침 (AdSense 승인 대비)
├── about.html        # 소개 (AdSense 승인 대비)
├── contact.html      # 문의 (AdSense 승인 대비)
├── robots.txt        # 크롤링 규칙 + sitemap 위치
├── sitemap.xml       # 사이트맵 (운영 URL 23개 · lastmod 2026-12-24)
├── CNAME             # GitHub Pages 커스텀 도메인 (doncheck24.kr)
├── salary-2027/      # 2027 월급 실수령액·4대보험 비교기 (index.html · salary.js · tests/ · README.md)
├── welfare-2027/     # 2027 기준중위소득·정부지원금 진단기 (index.html · welfare.js · tests/)
├── loan-calculator/  # 4호기 대출 이자·월 상환액 계산기 (index.html · loan.js · tests/verify_loan.py)
├── guides/           # 가이드 목록(index.html) + 가이드 15편 HTML (연말정산·절세·지원금·금융·세금·부동산)
├── tests/
│   ├── verify.py     # 계산 엔진 검증(공식 예시 + 독립 구현 대조 300건)
│   └── check_html.py # HTML 구조·SEO·가짜 DOM UI 렌더링 검증
└── README.md
```

---

## 2. 무엇을 계산할 수 있나

### 탭 ① 연말정산 환급 시뮬레이터
- 입력: 총급여, 기본공제 부양가족 수, 카드 한도 가산 자녀 수, 자녀세액공제 대상 자녀 수(9세 이상), 4대보험료(자동 추정/직접 입력), 신용카드·체크카드·현금영수증·전통시장·대중교통·문화체육 사용액, 연금저축·IRP 납입액, 월세(월세·납부 개월·요건 충족), 기납부 소득세
- 출력: 과세표준 → 산출세액 → 세액공제 → **결정세액(소득세)** → **지방소득세(10%)** → **예상 환급/추가납부액**
- **표준세액공제 13만원 vs 항목별 공제(건강·고용보험료 + 월세)** 두 경로를 모두 계산해 더 유리한 쪽을 자동 선택
- **“놓친 절세 한도” 팁**: 연금저축·IRP 잔여 한도, 월세 한도 잔여, 카드 25% 문턱·기본/추가한도, 표준세액공제 비교, 기납부세액 미입력 안내 등
- 프리셋: 사회초년생 3,600만 / 직장인 5,200만 / 맞벌이 6,800만 / 고소득 8,500만

### 탭 ② 월세 세액공제 빠른 계산기
- 입력: 총급여, 월세(월), 납부 개월, 요건 충족 여부
- 출력: 공제율(17%/15%)·연간 월세·공제대상 월세(한도 1,000만원)·**월세 세액공제액**·지방소득세 포함 절세 효과·**표준세액공제 13만원과의 비교**·한도 잔여
- 요건 체크리스트(무주택 세대주, 소득·주택·계약·서류) 포함

---

## 3. 검증된 세법 수치 (2026년 귀속, 확인일 2026-12-24)

| 항목 | 내용 | 근거 |
|---|---|---|
| 근로소득공제 | 500만 이하 70% / 500~1,500만 350만+40% / 1,500~4,500만 750만+15% / 4,500만~1억 1,200만+5% / 1억 초과 1,475만+2%, **한도 2,000만원** | 소득세법 §47 (시행 2026.7.1, 법률 제21221호) |
| 소득세율 | 1,400만 이하 6% / 5,000만 15% / 8,800만 24% / 1.5억 35% / 3억 38% / 5억 40% / 10억 42% / 초과 45% | 소득세법 §55 |
| 근로소득세액공제 | 산출세액 130만 이하 55%, 초과 71.5만+30%. 한도: 총급여 3,300만 이하 74만 / 3,300~7,000만 `74만−(총급여−3,300만)×0.008`(최저 66만) / 7,000만~1.2억 `66만−(총급여−7,000만)×50%`(최저 50만) / 1.2억 초과 `50만−(총급여−1.2억)×50%`(최저 20만) | 소득세법 §59 |
| 월세 세액공제 | 총급여 8,000만원 이하(종합소득금액 7,000만 초과 제외), **17%**(총급여 5,500만 이하+종합소득금액 4,500만 이하) / **15%**, 월세액 **연 1,000만원 한도** → 최대 170만/150만원(소득세) | 조세특례제한법 §95의2 |
| 2026년 월세 변경 | 주소를 달리하는 무주택 맞벌이 부부 각자 공제(부부 합산 1,000만원 한도), 3자녀 이상 주택 면적 85→100㎡ | 국세청 보도참고자료 2026-12-16 |
| 연금저축·IRP | 연금저축 600만 / 합산 900만원, 15%(총급여 5,500만 이하)·12% → 지방소득세 포함 **16.5%·13.2%** | 소득세법 §59조의3 |
| 신용카드 등 소득공제 | 총급여 **25% 초과분**부터. 신용 15% / 체크·현금영수증 30% / 전통시장 40% / 대중교통 40% / 문화체육 30%(총급여 7,000만 이하). 기본한도: 7,000만 이하 300만(자녀 1명 350만·2명 이상 400만), 초과 250만(275만·300만). 추가한도: 300만/200만(전통시장·대중교통, 7,000만 이하 문화체육 포함) | 조세특례제한법 §126의2 (2025.12.23 개정 반영) |
| 표준세액공제 | 연 13만원. 특별소득공제(건강·고용보험료 등)·특별세액공제·월세 세액공제를 신청하지 않은 경우에만 적용(택일) | 소득세법 §59조의4⑨ |
| 자녀세액공제 | 2026년 귀속 대상 **9세 이상**(2017년생은 13세 이상). 1명 25만 / 2명 55만 / 3명 이상 55만+2명 초과 1명당 40만원 | 소득세법 §59조의2 (2026.4.21 개정) |
| 기타 2026년 개정 | 보육수당 비과세 자녀 1인당 월 20만원, 9세 미만·초2 이하 예능학원·체육시설 교육비 공제, 대학생 교육비 소득요건 폐지, 육아휴직수당·생산직 비과세 확대, 고향사랑기부금 10~20만원 40% | 국세청 보도참고자료 2026-12-16 |
| 2027년 1월 1일 시행(참고, **2026년 귀속 미적용**) | 월세 한도 1,400만원·청년 17%, 부양가족 소득요건 300만/750만원, 출산·입양 세액공제 폐지, 대중교통 40% 구분 폐지, 청년 IRP 15% | 소득세법 법률 제22151호·조특법 제22152호(2026-12-22 공포) |
| 4대보험료(자동 추정) | 국민연금 4.75%(월 기준소득월액 상한 659만원), 건강보험 3.595%+장기요양 13.14%, 고용보험 0.9% → 건강·고용 합계율 4.9674% | 국민연금공단·4대사회보험 정보연계센터 (2026년) |

### 단순화 가정 (화면 “계산 기준과 한계”에도 표기)
- 상시근로자, **근로소득만 있는 경우**를 가정(근로소득 외 종합소득·종합소득금액 기준 미반영).
- 반영: 근로소득공제, 기본공제(본인+1명당 150만원), 국민연금·건강·장기요양·고용보험료(추정/입력), 신용카드 등 소득공제, 자녀세액공제, 연금계좌 세액공제, 월세 vs 표준세액공제 택일, 근로소득세액공제, 지방소득세 10%.
- 미반영: 추가공제(경로우대·장애인·부녀자·한부모), 출산·입양·혼인 세액공제, 보장성보험료·의료비·교육비·기부금 세액공제, 주택자금 공제, 세액감면, 소득공제 종합한도(2,500만원), 지방소득세 조례 가감, ISA 전환 추가한도, 농어촌특별세.
- 지방소득세는 결정세액의 10%, 기납부 지방소득세는 기납부 소득세의 10%로 가정. 원 단위 미만 절사.
- 4대보험료 자동 추정은 2026년 요율을 총급여에 단순 적용한 근사치(정확한 값은 원천징수영수증 입력 권장).

> 세법은 바뀔 수 있습니다. 실제 신고 전에는 국세청 홈택스 연말정산 간소화 서비스·미리보기와 회사 정산 결과로 확인해야 합니다.

---

## 4. 로컬에서 확인하기

```bash
cd side-project/yearend-tax-2027
python3 -m http.server 8080
# 브라우저에서 http://localhost:8080 열기 (또는 index.html을 직접 열어도 동작)
```

### 테스트 실행

```bash
pip install quickjs          # JS 엔진을 Python에서 실행하기 위한 패키지 (최초 1회)
python3 tests/verify.py      # 계산 엔진: 202 checks PASS (공식 계산표 + 독립 구현 300건 대조)
python3 tests/check_html.py  # HTML 구조·SEO·AdSense 슬롯 + 가짜 DOM UI 렌더링: 44 checks PASS
python3 salary-2027/tests/verify_salary.py            # 실수령액 비교기 엔진·HTML 검증: 96 checks PASS
python3 welfare-2027/tests/verify_welfare.py           # 지원금 진단기 엔진 검증: 349 checks PASS
python3 welfare-2027/tests/check_welfare_html.py       # 지원금 진단기 HTML·UI 검증: 42 checks PASS
python3 loan-calculator/tests/verify_loan.py           # 4호기 대출 계산기: 3가지 상환 공식·0%·거치기간·HTML/AdSense 검증: 83 checks PASS
```

- `verify.py`는 ① 국세청·참고 계산표 사례(총급여 3,000만/4,000만/5,000만) ② 브리프 필수 케이스(3,600만·월세 600만 / 5,200만·연금 300만·월세 660만 / 8,500만·월세 제외) ③ 경계값·예외(총급여 0, 문턱 정확히, 한도 경계, 12개월 초과, NaN 입력 등) ④ 무작위 300건을 JS ↔ Python 독립 구현으로 대조합니다.

---

## 5. 배포 (현재 GitHub Pages 운영 중 · 대안 Cloudflare Pages)

> **현재 배포 상태**: `@winkja365-sys` 계정의 public 저장소 `moneycheck24` → GitHub Pages(`main` / `/`)로 배포되어 커스텀 도메인 **https://doncheck24.kr/** (루트 `CNAME` = `doncheck24.kr`) 에서 서비스 중입니다. 브랜드명(`돈체크24`)·canonical·og:url·JSON-LD·sitemap·robots·문의 이메일(`winkja365@gmail.com`)은 모두 운영 URL 기준으로 반영되어 있습니다.

### A. Cloudflare Pages (대안 · 커스텀 도메인을 붙일 때 추천)
1. Cloudflare 계정 → **Workers & Pages → Create → Pages → Direct Upload**
2. 프로젝트 이름 입력 후 `yearend-tax-2027` 폴더의 파일(index.html, calculator.js, privacy.html, about.html, contact.html, robots.txt, sitemap.xml)을 한 번에 업로드 → Deploy
   - (Git 연동 시: Build command **비움**, Build output directory **`/`** 또는 해당 폴더)
3. **Custom domains**에서 도메인 연결(예: `yearend-tax.com`). DNS는 Cloudflare에서 자동 설정, HTTPS 자동 발급.
4. 이후 수정 시 같은 화면에서 새 배포(Deployments → Create deployment)로 폴더 재업로드.

### B. GitHub Pages (현재 사용 중)
1. GitHub에 새 저장소(public) 생성 → 이 폴더의 파일을 push (기본 브랜치 `main`, 루트에 index.html) — 저장소: `winkja365-sys/moneycheck24`
2. 저장소 **Settings → Pages → Build and deployment → Source: Deploy from a branch → Branch: `main` / `/ (root)` → Save**
3. 1~2분 뒤 `https://<아이디>.github.io/<저장소>/`에서 확인
4. 커스텀 도메인: Settings → Pages → Custom domain 입력 → DNS에 CNAME 레코드(`<아이디>.github.io`) 추가. 루트 도메인이면 A 레코드 4개(185.199.108~111.153) 사용, `CNAME` 파일을 루트에 추가. **현재는 `CNAME` 파일에 `doncheck24.kr`이 설정되어 있고, 가비아 DNS에서 `doncheck24.kr` → `winkja365-sys.github.io`(CNAME)로 연결하면 됩니다.**

### 도메인·이메일을 바꿀 때
현재 기준 URL은 `https://doncheck24.kr`(커스텀 도메인, `CNAME` = `doncheck24.kr`), 문의 이메일은 `winkja365@gmail.com`입니다. 도메인을 다시 바꾸려면 아래처럼 일괄 치환합니다.
```bash
# 프로젝트 폴더(.git 제외)에서 현재 URL을 새 도메인으로 바꿉니다
grep -rl "https://doncheck24.kr" --exclude-dir=.git . | xargs sed -i 's|https://doncheck24.kr|https://새도메인.com|g'
printf '새도메인.com\n' > CNAME
```
대상: `index.html`(canonical·og:url·JSON-LD), `privacy.html`, `about.html`, `contact.html`, `salary-2027/index.html`, `welfare-2027/index.html`, `loan-calculator/index.html`, `guides/*.html`, `sitemap.xml`, `robots.txt`, 그리고 운영 URL을 검증하는 테스트(`tests/check_html.py`, `salary-2027/tests/verify_salary.py`, `welfare-2027/tests/check_welfare_html.py`, `loan-calculator/tests/verify_loan.py`).
문의 이메일은 `contact.html`·`privacy.html`·`about.html`의 `winkja365@gmail.com`을 바꿔 주세요.

### SEO 기본 세팅
1. **Google Search Console**에 도메인 등록(소유 확인: DNS TXT 또는 HTML 파일) → `sitemap.xml` 제출
2. **네이버 서치어드바이저**에도 사이트 등록 + 사이트맵 제출(한국 검색 유입에 필요)
3. Search Console에서 `FAQPage`·`WebApplication` 구조화 데이터 오류가 없는지 확인(리치 결과 테스트)
4. 페이지 수정 후 배포하면 `sitemap.xml`의 `lastmod` 날짜를 갱신하세요.

---

## 6. Google AdSense 승인 체크리스트

| 단계 | 할 일 | 비고 |
|---|---|---|
| 1. 도메인·HTTPS | 커스텀 도메인 연결, HTTPS 확인 | AdSense는 하위 도메인(`*.github.io`, `*.pages.dev`)보다 자체 도메인 승인율이 높음 |
| 2. 필수 페이지 | 개인정보처리방침(`privacy.html`), 소개(`about.html`), 문의(`contact.html`) | 이미 포함. 문의 이메일·운영자 정보를 실제 값으로 교체 |
| 3. 콘텐츠 | 계산기 + 가이드 6개 섹션 + FAQ 6문항 + 계산 기준·출처 | 고유하고 유용한 텍스트 확보. 첫 신청 전 블로그 글 10~20편 이상을 추가로 발행하는 것을 권장 |
| 4. 신뢰 요소 | 최종 업데이트 날짜, 출처 표기, 면책 고지 | 이미 표기. 매년 12월 세법 개정 시 내용 갱신 |
| 5. 정책 준수 | 광고 클릭 유도·보상·오해 문구 금지, 계산기 버튼을 가리지 않게 배치 | 광고는 `index.html`의 `[AdSense Slot 1~4]` 주석 위치에만 삽입 |
| 6. 검색 색인 | Search Console·네이버 사이트 등록 + sitemap 제출 후 1~2주 대기 | 색인과 자연 유입이 생긴 뒤 신청하는 것이 안전 |
| 7. 신청 | AdSense 계정 생성 → 사이트 URL 입력 → 소유권 확인 코드를 `<head>`에 삽입 | 소유권 확인만 먼저 하고 승인 전 코드를 걷어내도 됨 |
| 8. 승인 후 | 광고 코드를 슬롯 주석 위치에 삽입, `ads.txt` 게시 | `ads.txt`는 승인 후 AdSense에서 제공하는 `pub-…` 값으로 생성 |
| 9. 운영 | 월 1회 이상 콘텐츠 업데이트, 정책 위반 페이지 없음 유지 | 자동광고를 켤 경우 계산기 결과와 겹치지 않게 ‘앵커’는 꺼두는 것을 권장 |

**광고 자리(HTML 주석으로만 표시, 현재는 빈 자리라 UX에 영향 없음)**
- `index.html`: `[AdSense Slot 1]` 히어로 아래 · `[AdSense Slot 2]` 계산기 아래 · `[AdSense Slot 3]` 가이드 중간 · `[AdSense Slot 4]` FAQ 직전

승인 후 코드 예시:
```html
<!-- [AdSense Slot 1] 자리에 삽입 -->
<ins class="adsbygoogle" style="display:block" data-ad-client="ca-pub-XXXXXXXXXXXXXXXX" data-ad-slot="0000000000" data-ad-format="auto" data-full-width-responsive="true"></ins>
<script>(adsbygoogle = window.adsbygoogle || []).push({});</script>
```
그리고 `</head>` 직전에 AdSense 기본 스크립트(`<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-…" crossorigin="anonymous"></script>`)를 추가합니다.

---

## 7. 다음에 쓰면 좋은 SEO 블로그 글 5가지 (계산기와 상호 링크)

1. **“2027년 연말정산 달라지는 점 총정리 (2026년 귀속)”** — 월세 주말부부 각자 공제, 보육수당 자녀별 비과세, 카드 한도 자녀 가산, 자녀세액공제 9세·인상, 교육비 확대 + “2027년 시행 개정은 이번 정산에 미적용” 해설
2. **“월세 세액공제 신청 방법·서류·탈락 사유 체크리스트”** — 사람·소득·주택·계약 4관문, 17% vs 15% 경계(종합소득금액 4,500만), 표준세액공제와의 비교, 빠른 계산기 링크
3. **“연금저축·IRP 900만원, 12월 31일 전에 채우는 방법”** — 600/900만 구조, 16.5% vs 13.2%, ISA 만기 전환(최대 300만 추가), 중도 해지 주의
4. **“신용카드 소득공제 황금비율 25% — 총급여별 한도·공제율 완전 정리”** — 자녀 수별 한도표(2026년 신설), 전통시장·대중교통 40%, 추가한도 계산 예시
5. **“연말정산 환급금 계산 사례 5가지”** — 총급여 3,600만(사회초년생·월세 600만) / 5,200만(직장인) / 6,800만(맞벌이) / 8,500만(월세 제외) / 연금 900만 채운 경우의 환급액 변화. 각 글 하단에 계산기 링크 + 계산기 페이지에서 가이드 섹션으로 연결

---

## 8. 세법이 바뀌면 여기만 고치세요

- **단일 진실 원천**: `calculator.js`의 `RULES` 객체(세율·공제율·한도·연도)와 각 `*TaxCredit` 함수
- **화면 문구·가이드·FAQ·JSON-LD**: `index.html` (가이드 섹션 6개 + `<script type="application/ld+json">`의 FAQ 답변도 함께 수정)
- **테스트 기대값**: `tests/verify.py` (규칙 변경 시 참고 사례·경계값을 새 기준으로 갱신)
- **2027년 귀속(2028년 정산) 대비 메모**: 월세 한도 1,400만원·15~34세 청년 17%, 부양가족 기본공제 300만원/750만원, 출산·입양 세액공제 폐지, 대중교통 40% 구분 폐지, 문화체육 총급여 제한 폐지, 추가한도 100만·200만원, 청년 IRP 15%. 이 내용은 이미 가이드의 “2027년 1월 1일부터 달라지는 제도” 표에 정리해 두었습니다.

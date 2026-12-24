/*!
 * 머니체크24 — 2027 기준중위소득·정부지원금 1분 진단기 엔진
 * - 의존성 없음. 브라우저(전역 WelfareCalc2027)와 Node/QuickJS(module.exports)에서 모두 동작.
 * - 기준 확인일: 2026-12-24
 * - 공식 출처:
 *   · 2026년 기준중위소득: 보건복지부 고시 제2025-135호 (2025-08-01, 시행 2026-01-01)
 *   · 2027년 기준중위소득: 보건복지부 고시 제2026-157호 (2026-07-29, 시행 2027-01-01),
 *     보건복지부 보도자료 2026-07-28 (제80차 중앙생활보장위원회)
 *   · 주거급여 선정기준(중위 48%): 국토교통부 고시 (2027년 제2026-455호)
 *   · 근로장려금: 조세특례제한법 제100조의3·제100조의5 (법률 제22152호, 2026-12-22 공포, 2027-01-01 시행, 부칙 제61조)
 *   · 자녀장려금: 조세특례제한법 제100조의28·제100조의29, 시행령 별표 11의2
 *   · 부모급여/아이맞이지원금·아동기본수당: 보건복지부 2027년 예산 확정 보도참고자료(2026-12-03) 붙임2,
 *     2027년 경제정책방향(2026-12-22). 아동수당법 개정안은 2026-12-21 법제사법위원회 통과(2026-12-24 기준 본회의·공포 전)
 *   · 청년월세 지원: 국토교통부 2027년 예산안(2026-09-16), 복지로 2026년 사업 안내
 * - 모든 금액 단위: 원(정수). 기준중위소득×비율은 원 단위 반올림(사사오입) — 공식 표와 동일.
 * - 단순화 가정은 각 함수 주석과 결과의 assumptions 배열에 명시한다.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.WelfareCalc2027 = factory();
  }
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  var RULES = {
    verifiedOn: '2026-12-24',
    // 월 기준중위소득 (원). index 0은 사용하지 않음.
    median: {
      2026: [0, 2564238, 4199292, 5359036, 6494738, 7556719, 8555952, 9515150],
      2027: [0, 2736042, 4480645, 5718091, 6929885, 8063019, 9129201, 10152665]
    },
    // 8인 이상: 7인 + (7인 − 6인) × (n − 7)
    med7: { 2026: 9515150, 2027: 10152665 },
    med7Step: { 2026: 959198, 2027: 1023464 }, // 7인 − 6인
    // 급여별 선정기준 비율 (국민기초생활 보장법 시행령 제5조)
    benefitRatios: { 생계: 32, 의료: 40, 주거: 48, 교육: 50 },
    // 2027년 기준중위소득 주요 활용 배율
    referenceRatios: [32, 40, 48, 50, 60, 100, 120, 150, 200],
    // 근로장려금 (조세특례제한법 제100조의3·제100조의5)
    eitc: {
      // 2026년 소득분 → 2027년 3월·5월 신청 (종전 기준, 부칙 제61조)
      2026: {
        단독: { limit: 22000000, max: 1650000, flatLo: 4000000, flatHi: 9000000 },
        홑벌이: { limit: 32000000, max: 2850000, flatLo: 7000000, flatHi: 14000000 },
        맞벌이: { limit: 44000000, max: 3300000, flatLo: 8000000, flatHi: 17000000 }
      },
      // 2027년 소득분 → 2027년 9월 반기 신청부터 (법률 제22152호)
      2027: {
        단독: { limit: 26000000, max: 1800000, flatLo: 4000000, flatHi: 9000000 },
        홑벌이: { limit: 37000000, max: 3100000, flatLo: 7000000, flatHi: 14000000 },
        맞벌이: { limit: 52000000, max: 3600000, flatLo: 8000000, flatHi: 18000000 }
      }
    },
    eitcPropertyLimit: 240000000,
    eitcPropertyHalf: 170000000,
    // 자녀장려금 (총소득 7,000만원 미만, 18세 미만 부양자녀 1인당)
    ctc: {
      totalIncomeLimit: 70000000,
      maxPerChild: 1000000,
      singleBase: 21000000, singleDiv: 4900, // 홑벌이: 100만 − (총급여−2,100만)×50/4,900
      dualBase: 25000000, dualDiv: 4500,     // 맞벌이: 100만 − (총급여−2,500만)×50/4,500
      dualMinIncome: 6000000                 // 맞벌이 산정표는 부부 합산 600만원 미만 해당 없음
    },
    // 부모급여(기존, 2026-12-31 이전 출생아)
    parentalBenefit: { age0Monthly: 1000000, age1Monthly: 500000 },
    // 아이맞이지원금·아동기본수당(2027-01-01 이후 출생아, 2027-07-01 시행 예정)
    childSupport2027: {
      welcome: { 1: 10000000, 2: 12000000, 3: 15000000 },
      premiumRegionAdd: 5000000,
      basicMonthly: 200000,
      premiumMonthly: 300000,
      homeCareAddMonthly: 300000,
      appliesFrom: '2027-07-01 (2027-01-01 이후 출생아부터 소급)'
    },
    // 청년월세 지원 (국토교통부)
    youthRent: {
      monthly: 200000,
      months: 24,
      monthsLowIncome2027Plan: 48,
      age2026: [19, 34],
      age2027Plan: [18, 37],
      incomePct2026: 60,
      incomePct2027Plan: 100,
      propertyYouth: 122000000,
      propertyOrigin: 470000000
    },
    // 국민취업지원제도
    employment: { type1Pct: 60, type2Pct: 100 },
    cultureCardPct: 50,
    // 아동수당(2026-12-31 이전 출생아, 2027년 10세 미만)
    childAllowanceMonthly: 100000
  };

  /* ---------------- 유틸 ---------------- */
  function num(v) {
    var n = Number(v);
    if (!isFinite(n) || n < 0) return 0;
    return n;
  }
  function int(v) {
    return Math.floor(num(v));
  }
  function clampHousehold(n) {
    var v = int(n);
    if (v < 1) v = 1;
    if (v > 7) v = 7;
    return v;
  }
  // 기준중위소득 표 조회: 8인 이상은 7인 + (7인−6인)×(n−7) 산식 (고시 제2조 제2항)
  function householdForMedian(n) {
    var v = int(n);
    if (v < 1) v = 1;
    return v;
  }
  // 반올림(사사오입): pct는 정수 백분율(예: 32 → 32%)
  function pctAmount(median, pct) {
    return Math.floor((median * pct + 50) / 100);
  }
  function round1(x) {
    return Math.round(x * 10) / 10;
  }
  function won(v) {
    return Math.round(v);
  }
  // 천 단위 콤마(Intl 없이 어느 JS 엔진에서도 동일하게 동작)
  function fmt(v) {
    var n = Math.round(Number(v) || 0);
    var s = String(n);
    return s.replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  }

  /* ---------------- 기준중위소득 ---------------- */
  function medianIncome(year, householdSize) {
    var y = (Number(year) === 2026) ? 2026 : 2027;
    var n = householdForMedian(householdSize);
    if (n <= 7) return RULES.median[y][n];
    return RULES.med7[y] + RULES.med7Step[y] * (n - 7);
  }

  function benefitThreshold(year, householdSize, kind) {
    var ratio = RULES.benefitRatios[kind];
    if (!ratio) return 0;
    return pctAmount(medianIncome(year, householdSize), ratio);
  }

  function percentOfMedian(year, householdSize, income) {
    var m = medianIncome(year, householdSize);
    return round1(num(income) / m * 100);
  }

  /* ---------------- 기초생활보장 급여 ---------------- */
  function basicLivelihood(income, householdSize, year) {
    var y = (Number(year) === 2026) ? 2026 : 2027;
    var inc = int(income);
    var n = clampHousehold(householdSize);
    var m = medianIncome(y, n);
    var kinds = ['생계', '의료', '주거', '교육'];
    var items = {};
    kinds.forEach(function (k) {
      var th = benefitThreshold(y, n, k);
      var pass = inc <= th;
      items[k] = {
        kind: k,
        ratio: RULES.benefitRatios[k],
        threshold: th,
        eligible: pass,
        gap: pass ? th - inc : 0,
        over: pass ? 0 : inc - th
      };
    });
    return {
      year: y,
      householdSize: n,
      income: inc,
      median: m,
      pct: round1(inc / m * 100),
      items: items,
      // 생계급여는 선정기준이 곧 최저보장수준 → 예상 월 급여액 = 선정기준 − 소득인정액
      estimatedLivingBenefit: items['생계'].eligible ? items['생계'].gap : 0
    };
  }

  /* ---------------- 근로장려금 ---------------- */
  // incomeYear: 2026(2027년 3·5월 신청, 종전 기준) 또는 2027(2027년 9월 반기부터, 개정 기준)
  // annualIncome: 부부합산 연간 총소득(원). 재산 요건(2.4억 미만, 1.7억 이상 50%)은 이 함수에서 가정/별도 안내.
  function earnedIncomeCredit(annualIncome, householdType, incomeYear) {
    var type = RULES.eitc[2027][householdType] ? householdType : '단독';
    var y = (Number(incomeYear) === 2026) ? 2026 : 2027;
    var rule = RULES.eitc[y][type];
    var x = num(annualIncome);
    var amount = 0;
    if (x > 0 && x < rule.limit) {
      if (x < rule.flatLo) {
        amount = rule.max * x / rule.flatLo;
      } else if (x <= rule.flatHi) {
        amount = rule.max;
      } else {
        amount = rule.max - (x - rule.flatHi) * rule.max / (rule.limit - rule.flatHi);
      }
    }
    amount = Math.max(0, Math.floor(amount / 10) * 10); // 10원 미만 절사
    return {
      incomeYear: y,
      householdType: type,
      annualIncome: x,
      limit: rule.limit,
      max: rule.max,
      flatLo: rule.flatLo,
      flatHi: rule.flatHi,
      eligible: amount > 0,
      amount: amount,
      propertyLimit: RULES.eitcPropertyLimit,
      propertyHalfFrom: RULES.eitcPropertyHalf
    };
  }

  /* ---------------- 자녀장려금 ---------------- */
  // 홑벌이/맞벌이만 해당(단독가구 없음). 연간 총소득 7,000만원 미만, 18세 미만 부양자녀 1명당.
  // 금액: 조특법 제100조의29 산식 후 시행령 별표 11의2 방식(1,000원 단위 올림). 산정표와 ±1,000원 차이 가능.
  function childCredit(annualIncome, children, householdType) {
    var type = (householdType === '맞벌이') ? '맞벌이' : (householdType === '홑벌이' ? '홑벌이' : '단독');
    var kids = Math.max(0, Math.min(10, int(children)));
    var x = num(annualIncome);
    var C = RULES.ctc;
    var result = {
      householdType: type,
      annualIncome: x,
      children: kids,
      totalIncomeLimit: C.totalIncomeLimit,
      eligible: false,
      perChild: 0,
      amount: 0,
      reason: ''
    };
    if (type === '단독') { result.reason = '단독가구는 자녀장려금 대상이 아닙니다'; return result; }
    if (kids < 1) { result.reason = '18세 미만 부양자녀가 없습니다'; return result; }
    if (x <= 0 || x >= C.totalIncomeLimit) { result.reason = '부부합산 총소득 7,000만원 미만이어야 합니다'; return result; }
    if (type === '맞벌이' && x < C.dualMinIncome) { result.reason = '맞벌이 부부 합산 총급여액 등 600만원 미만은 산정표상 해당 없음'; return result; }
    var per;
    if (type === '홑벌이') {
      per = x < C.singleBase ? C.maxPerChild : C.maxPerChild - (x - C.singleBase) * 50 / C.singleDiv;
    } else {
      per = x < C.dualBase ? C.maxPerChild : C.maxPerChild - (x - C.dualBase) * 50 / C.dualDiv;
    }
    if (per < 0) per = 0;
    per = Math.ceil(per / 1000) * 1000;
    result.perChild = per;
    result.amount = per * kids;
    result.eligible = result.amount > 0;
    if (!result.eligible) result.reason = '산정액이 0원입니다';
    return result;
  }

  /* ---------------- 부모급여 / 아이맞이지원금 ---------------- */
  // childAge: 'age0' | 'age1' | 'none'
  function parentBenefit(childAge) {
    var age = (childAge === 'age0' || childAge === 'age1') ? childAge : 'none';
    var CS = RULES.childSupport2027;
    if (age === 'none') return { applicable: false };
    var monthly = age === 'age0' ? RULES.parentalBenefit.age0Monthly : RULES.parentalBenefit.age1Monthly;
    return {
      applicable: true,
      childAge: age,
      // 2026-12-31 이전 출생아: 현행 부모급여 유지
      existingMonthly: monthly,
      existingAnnual: monthly * 12,
      existingLabel: age === 'age0' ? '부모급여 0세 월 100만원' : '부모급여 1세 월 50만원',
      // 2027-01-01 이후 출생아: 아이맞이지원금 + 아동기본수당 (2027-07-01 시행 예정, 1~6월생은 차액 정산)
      reformedWelcome: CS.welcome,
      reformedWelcomePremiumAdd: CS.premiumRegionAdd,
      reformedBasicMonthly: CS.basicMonthly,
      reformedPremiumMonthly: CS.premiumMonthly,
      reformedHomeCareAddMonthly: CS.homeCareAddMonthly,
      reformedStatus: '아동수당법 개정안 2026-12-21 법제사법위원회 통과, 2026-12-24 기준 본회의·공포 전'
    };
  }

  /* ---------------- 청년월세 지원 ---------------- */
  function youthRent(opts) {
    opts = opts || {};
    var isYouth = !!opts.youth; // 19~34세(2027년 계획 18~37세)
    var isRent = opts.housing === '월세';
    var inc = int(opts.income);
    var n = clampHousehold(opts.householdSize || 1);
    var YR = RULES.youthRent;
    var th2026 = pctAmount(medianIncome(2026, n), YR.incomePct2026);
    var th2027 = pctAmount(medianIncome(2027, n), YR.incomePct2027Plan);
    var eligible2026 = isYouth && isRent && inc <= th2026;
    var eligible2027Plan = isYouth && isRent && inc <= th2027;
    return {
      applicable: isYouth && isRent,
      youth: isYouth,
      housing: opts.housing || '',
      referenceHouseholdSize: n, // 1인 청년가구 기준(원가구 심사는 별도)
      threshold2026: th2026,
      threshold2027Plan: th2027,
      eligible2026: eligible2026,
      eligible2027Plan: eligible2027Plan,
      monthly: YR.monthly,
      months: YR.months,
      maxTotal: YR.monthly * YR.months,
      monthsLowIncome2027Plan: YR.monthsLowIncome2027Plan,
      propertyYouth: YR.propertyYouth,
      propertyOrigin: YR.propertyOrigin,
      note: '청년가구(본인) 소득·재산과 원가구(부모) 소득·재산을 함께 심사합니다. 2027년 기준 완화·모집 일정은 예정 사항으로 공고에서 확정됩니다.'
    };
  }

  /* ---------------- 국민취업지원제도 ---------------- */
  function employmentSupport(opts) {
    opts = opts || {};
    var seeking = !!opts.jobSeeking;
    var inc = int(opts.income);
    var n = clampHousehold(opts.householdSize || 1);
    var th60 = pctAmount(medianIncome(2027, n), RULES.employment.type1Pct);
    var th100 = pctAmount(medianIncome(2027, n), RULES.employment.type2Pct);
    return {
      applicable: seeking,
      jobSeeking: seeking,
      threshold60: th60,
      threshold100: th100,
      eligibleType1: seeking && inc <= th60,
      eligibleType2: seeking && inc <= th100,
      note: 'I유형(중위 60% 이하)은 구직활동지원금·훈련비 등, II유형(중위 100% 이하)은 취업활동계획 수립·알선 중심입니다. 재산·취업경험 요건은 별도 확인이 필요합니다.'
    };
  }

  /* ---------------- 문화누리카드(차상위) ---------------- */
  function cultureCard(income, householdSize, year) {
    var y = (Number(year) === 2026) ? 2026 : 2027;
    var n = clampHousehold(householdSize);
    var th = pctAmount(medianIncome(y, n), RULES.cultureCardPct);
    var inc = int(income);
    return { eligible: inc <= th, threshold: th, ratio: RULES.cultureCardPct };
  }

  /* ---------------- 통합 진단 ---------------- */
  // input: { householdSize, monthlyIncome(원), householdType('단독'|'홑벌이'|'맞벌이'),
  //          ageBand('youth'|'adult'|'senior'), housing('자가'|'전세'|'월세'|'기타'),
  //          children(18세 미만 수), infant('none'|'age0'|'age1'), jobSeeking(bool), hasIncome(bool) }
  function diagnose(input) {
    input = input || {};
    var n = clampHousehold(input.householdSize);
    var monthly = int(input.monthlyIncome);
    var annual = monthly * 12;
    var type = (input.householdType === '맞벌이' || input.householdType === '홑벌이') ? input.householdType : '단독';
    var ageBand = (input.ageBand === 'youth' || input.ageBand === 'senior') ? input.ageBand : 'adult';
    var housing = input.housing || '기타';
    var children = Math.max(0, Math.min(10, int(input.children)));
    var infant = (input.infant === 'age0' || input.infant === 'age1') ? input.infant : 'none';
    var jobSeeking = !!input.jobSeeking;
    var hasIncome = input.hasIncome !== false;

    var bl2027 = basicLivelihood(monthly, n, 2027);
    var bl2026 = basicLivelihood(monthly, n, 2026);
    var eitc2026 = earnedIncomeCredit(annual, type, 2026);
    var eitc2027 = earnedIncomeCredit(annual, type, 2027);
    var ctc = childCredit(annual, children, type);
    var parent = parentBenefit(infant);
    var yrent = youthRent({ youth: ageBand === 'youth', housing: housing, income: monthly, householdSize: n });
    var emp = employmentSupport({ jobSeeking: jobSeeking, income: monthly, householdSize: n });
    var culture = cultureCard(monthly, n, 2027);
    var culture2026 = cultureCard(monthly, n, 2026);

    var cards = [];
    var p = bl2027.pct;

    // 1) 기초생활보장 4종
    ['생계', '의료', '주거', '교육'].forEach(function (k) {
      var it = bl2027.items[k];
      if (it.eligible) {
        cards.push({
          id: 'bl-' + k,
          category: '기초생활보장',
          title: k + '급여',
          status: 'eligible',
          badge: '가능성 높음',
          summary: '2027년 ' + k + '급여 선정기준(중위 ' + it.ratio + '%) ' + fmt(it.threshold) + '원 이하 — 내 소득인정액 ' + fmt(monthly) + '원',
          amountText: k === '생계' ? ('예상 생계급여 월 ' + fmt(it.gap) + '원 (선정기준 − 소득인정액)') : (k + '급여 수급 가능성 있음'),
          detail: k === '생계' ? '생계급여는 선정기준액에서 소득인정액을 뺀 금액을 매월 지급합니다. 부양의무자(1촌) 연소득 1.3억원·일반재산 12억원 초과 시 제외될 수 있습니다.'
            : (k === '의료' ? '의료급여 수급권자로 선정되면 입원·외래 진료비 본인부담이 크게 줄어듭니다. 부양의무자 기준이 적용됩니다.'
              : (k === '주거' ? '주거급여(임차가구 임차료 지원·자가가구 수선 지원) 대상 가능성. 소득인정액 기준이며 부양의무자 기준은 없습니다.'
                : '교육급여(교육활동지원비 등) 대상 가능성. 초·중·고 재학 자녀가 있어야 합니다. 부양의무자 기준은 없습니다.')),
          link: 'https://www.bokjiro.go.kr',
          linkLabel: '복지로에서 신청·확인'
        });
      }
    });

    // 2) 근로장려금 (2026년 소득분 / 2027년 소득분)
    if (hasIncome) {
      var eOk2026 = eitc2026.eligible;
      var eOk2027 = eitc2027.eligible;
      if (eOk2026 || eOk2027) {
        var parts = [];
        if (eOk2027) parts.push('2027년 소득분(새 기준) 약 ' + fmt(eitc2027.amount) + '원');
        if (eOk2026) parts.push('2026년 소득분(2027년 5월 신청) 약 ' + fmt(eitc2026.amount) + '원');
        cards.push({
          id: 'eitc',
          category: '세금 환급',
          title: '근로장려금',
          status: 'eligible',
          badge: '가능성 높음',
          summary: (type === '단독' ? '단독가구' : type + ' 가구') + ' 기준 — 연 환산 소득 ' + fmt(annual) + '원 (월 소득인정액 × 12 추정)',
          amountText: parts.join(' · '),
          detail: '2027년 3·5월 신청은 2026년 소득분이라 종전 기준(단독 2,200만·홑벌이 3,200만·맞벌이 4,400만원 미만), 2027년 9월 반기 신청부터는 개정 기준(단독 2,600만·홑벌이 3,700만·맞벌이 5,200만원 미만)입니다. 재산 2.4억원 미만(1.7억원 이상은 50% 지급)이어야 하며, 실제 금액은 국세청 심사·시행령 산정표에 따라 달라집니다.',
          link: 'https://www.hometax.go.kr',
          linkLabel: '홈택스에서 확인'
        });
      }
    }

    // 3) 자녀장려금
    if (ctc.eligible) {
      cards.push({
        id: 'ctc',
        category: '세금 환급',
        title: '자녀장려금',
        status: 'eligible',
        badge: '가능성 높음',
        summary: '부양자녀 ' + children + '명 · ' + (type === '맞벌이' ? '맞벌이' : '홑벌이') + ' 가구 · 부부합산 총소득 7,000만원 미만',
        amountText: '연 약 ' + fmt(ctc.amount) + '원 (자녀 1인당 ' + fmt(ctc.perChild) + '원)',
        detail: '18세 미만 부양자녀 1인당 50만~100만원(최대 100만원). 근로장려금과 함께 신청하며, 연말정산 자녀세액공제를 받은 금액만큼 차감됩니다. 재산 2.4억원 미만(1.7억원 이상 50%) 조건, 총소득은 필요.',
        link: 'https://www.hometax.go.kr',
        linkLabel: '홈택스에서 확인'
      });
    }

    // 4) 부모급여 / 아이맞이지원금
    if (parent.applicable) {
      cards.push({
        id: 'parent',
        category: '양육 지원',
        title: parent.childAge === 'age0' ? '부모급여(0세) · 아이맞이지원금' : '부모급여(1세) · 아동기본수당',
        status: 'eligible',
        badge: '출생 연도 확인',
        summary: parent.childAge === 'age0'
          ? '2026년 12월 31일 이전 출생아: 0세(0~11개월) 월 100만원'
          : '2026년 12월 31일 이전 출생아: 1세(12~23개월) 월 50만원',
        amountText: parent.childAge === 'age0'
          ? '현행 월 ' + fmt(parent.existingMonthly) + '원(연 ' + fmt(parent.existingAnnual) + '원) / 2027년 1월 1일 이후 출생아는 아이맞이지원금 첫째 1,000만·둘째 1,200만·셋째 이상 1,500만원 + 아동기본수당 월 20만원(가정양육 0~1세 +월 30만원)'
          : '현행 월 ' + fmt(parent.existingMonthly) + '원(연 ' + fmt(parent.existingAnnual) + '원) / 2027년 1월 1일 이후 출생아는 아동기본수당 월 20만원(+가정양육 +월 30만원), 아이맞이지원금은 출생 시 분기 지급',
        detail: '소득·재산과 무관하게 지급됩니다. 2027년 1월 1일 이후 출생아부터 아이맞이지원금·아동기본수당으로 개편(2027년 7월 1일 시행, 1~6월 출생아는 차액 정산) — 아동수당법 개정안은 2026-12-21 법사위 통과 후 본회의·공포 전입니다. 어린이집 이용 시 보육료 차감.',
        link: 'https://www.bokjiro.go.kr',
        linkLabel: '복지로에서 신청'
      });
    }

    // 5) 청년월세 지원
    if (yrent.applicable) {
      if (yrent.eligible2027Plan || yrent.eligible2026) {
        cards.push({
          id: 'youth-rent',
          category: '주거 지원',
          title: '청년월세 지원',
          status: 'eligible',
          badge: yrent.eligible2026 ? '2026 기준 충족' : '2027 완화 기준 충족(예정)',
          summary: '청년 · 월세 거주 · ' + n + '인 가구 기준 ' +
            (yrent.eligible2026 ? ('2026년 기준 중위 60% 이하(' + fmt(yrent.threshold2026) + '원)') : ('2027년 예정 기준 중위 100% 이하(' + fmt(yrent.threshold2027Plan) + '원)')),
          amountText: '실제 납부 월세 범위에서 월 최대 20만원 × 최대 24개월(최대 480만원), 생애 1회',
          detail: yrent.note + ' 재산은 청년가구 1억 2,200만원·원가구 4억 7,000만원 이하 등 별도 요건이 있습니다. 부모와 별도 거주하는 무주택 청년이 대상이며, 2027년 모집은 상반기 예정입니다.',
          link: 'https://www.bokjiro.go.kr',
          linkLabel: '복지로에서 확인'
        });
      } else {
        cards.push({
          id: 'youth-rent',
          category: '주거 지원',
          title: '청년월세 지원',
          status: 'check',
          badge: '소득 기준 초과',
          summary: '청년·월세 거주이지만 ' + n + '인 가구 2027년 예정 기준(중위 100%) ' + fmt(yrent.threshold2027Plan) + '원을 넘습니다',
          amountText: '—',
          detail: '2027년 기준은 1인 가구 중위 100%(월 273만 6,042원)로의 완화가 예정되어 있습니다. 원가구(부모) 소득·재산 심사와 재산 1억 2,200만원 이하 요건도 확인하세요.',
          link: 'https://www.bokjiro.go.kr',
          linkLabel: '복지로에서 확인'
        });
      }
    }

    // 6) 국민취업지원제도
    if (emp.applicable) {
      cards.push({
        id: 'employment',
        category: '취업 지원',
        title: '국민취업지원제도',
        status: (emp.eligibleType1 || emp.eligibleType2) ? 'eligible' : 'check',
        badge: emp.eligibleType1 ? 'I유형 가능성 높음' : (emp.eligibleType2 ? 'II유형 가능성 높음' : '소득 기준 초과'),
        summary: '구직 중 · 2027년 ' + n + '인 가구 기준 I유형(중위 60%) ' + fmt(emp.threshold60) + '원 / II유형(중위 100%) ' + fmt(emp.threshold100) + '원',
        amountText: emp.eligibleType1 ? 'I유형: 구직활동지원금·직업훈련비 등 + 취업성공수당' : (emp.eligibleType2 ? 'II유형: 취업활동계획 수립·일자리 알선 중심' : '—'),
        detail: emp.note,
        link: 'https://www.work24.go.kr',
        linkLabel: '고용24에서 확인'
      });
    }

    // 7) 문화누리카드 (차상위)
    if (culture.eligible) {
      cards.push({
        id: 'culture',
        category: '문화 지원',
        title: '문화누리카드 · 차상위 지원',
        status: 'eligible',
        badge: '가능성 높음',
        summary: '2027년 기준 중위 50% 이하(' + fmt(culture.threshold) + '원) — 기초생활수급자·차상위계층 대상',
        amountText: '문화누리카드 연간 지원금(매년 공고) · 차상위 본인부담금 경감 등',
        detail: '기초생활수급자(생계·의료·주거·교육)와 차상위계층이 대상입니다. 매년 2~3월 신청 공고가 나오며, 주민센터·복지로에서 확인할 수 있습니다.',
        link: 'https://www.bokjiro.go.kr',
        linkLabel: '복지로에서 확인'
      });
    }

    return {
      verifiedOn: RULES.verifiedOn,
      income: monthly,
      annualIncome: annual,
      householdSize: n,
      householdType: type,
      ageBand: ageBand,
      housing: housing,
      children: children,
      infant: infant,
      jobSeeking: jobSeeking,
      hasIncome: hasIncome,
      median2027: medianIncome(2027, n),
      median2026: medianIncome(2026, n),
      pct2027: bl2027.pct,
      pct2026: bl2026.pct,
      basic2027: bl2027,
      basic2026: bl2026,
      eitc2026: eitc2026,
      eitc2027: eitc2027,
      childCredit: ctc,
      parentBenefit: parent,
      youthRent: yrent,
      employment: emp,
      cultureCard2027: culture,
      cultureCard2026: culture2026,
      cards: cards,
      assumptions: [
        '기준중위소득 비율은 원 단위 반올림(사사오입)으로 계산했으며, 보건복지부 고시 표와 같은 방식입니다.',
        '기초생활보장 급여는 소득인정액만으로 판정했습니다. 실제 선정에서는 재산·부양의무자 기준(생계·의료: 1촌 연소득 1.3억원, 일반재산 12억원 초과 시 제외)과 가구특성별 지출비용 등이 함께 반영됩니다.',
        '근로장려금·자녀장려금은 월 소득인정액 × 12를 연간 총소득으로 추정했습니다. 실제 자격은 부부합산 총소득·재산 2.4억원 미만 기준으로 국세청이 판정합니다.',
        '근로장려금 2027년 소득분 금액은 법정 산식으로 계산한 추정치로, 시행령 산정표에 따라 수천 원 차이가 날 수 있습니다.',
        '청년월세 지원은 청년 1인 가구 기준으로 계산했으며, 원가구(부모) 소득·재산과 2027년 모집 공고에 따라 달라집니다.',
        '부모급여·아이맞이지원금·아동기본수당은 2026-12-24 기준 확정·예산 반영 내용이며, 아동수당법 개정안은 국회 본회의·공포 전입니다.'
      ]
    };
  }

  return {
    RULES: RULES,
    medianIncome: medianIncome,
    benefitThreshold: benefitThreshold,
    percentOfMedian: percentOfMedian,
    pctAmount: pctAmount,
    basicLivelihood: basicLivelihood,
    earnedIncomeCredit: earnedIncomeCredit,
    childCredit: childCredit,
    parentBenefit: parentBenefit,
    youthRent: youthRent,
    employmentSupport: employmentSupport,
    cultureCard: cultureCard,
    diagnose: diagnose
  };
});

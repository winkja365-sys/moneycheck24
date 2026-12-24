/*!
 * 2026년 귀속(2027년 1~2월 정산) 연말정산·월세 세액공제 계산 엔진
 * - 의존성 없음. 브라우저(전역 TaxCalc2026)와 Node/QuickJS(module.exports)에서 모두 동작.
 * - 기준 확인일: 2026-12-24 (국세청 연말정산 종합안내, 국세청 보도참고자료 2026-12-16,
 *   국가법령정보센터 소득세법 §47·§55·§59·§59조의2·§59조의4, 조세특례제한법 §95조의2·§126조의2)
 * - 모든 금액 단위: 원(정수). 단수는 원 미만 절사(Math.floor).
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.TaxCalc2026 = factory();
  }
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  var RULES = {
    taxYear: 2026,
    settlement: '2027년 1~2월 연말정산 (2026년 귀속)',
    verifiedOn: '2026-12-24',
    earnedIncomeDeductionLimit: 20000000,
    // 소득세법 §55 (2026년 시행, 법률 제21221호)
    taxBrackets: [
      { upTo: 14000000, base: 0, rate: 0.06, over: 0 },
      { upTo: 50000000, base: 840000, rate: 0.15, over: 14000000 },
      { upTo: 88000000, base: 6240000, rate: 0.24, over: 50000000 },
      { upTo: 150000000, base: 15360000, rate: 0.35, over: 88000000 },
      { upTo: 300000000, base: 37060000, rate: 0.38, over: 150000000 },
      { upTo: 500000000, base: 94060000, rate: 0.40, over: 300000000 },
      { upTo: 1000000000, base: 174060000, rate: 0.42, over: 500000000 },
      { upTo: Infinity, base: 384060000, rate: 0.45, over: 1000000000 }
    ],
    // 소득세법 §59
    earnedIncomeTaxCredit: {
      lowThreshold: 1300000,
      lowRate: 0.55,
      baseCredit: 715000,
      highRate: 0.30,
      limitLow: 740000,
      limitMiddle1: 660000,
      limitMiddle2: 500000,
      limitHigh: 200000
    },
    // 조세특례제한법 §95조의2
    rent: {
      grossLimit: 80000000,
      grossLimitHighRate: 55000000,
      rateHigh: 0.17,
      rateLow: 0.15,
      annualLimit: 10000000
    },
    // 소득세법 §59조의3
    pension: {
      pensionLimit: 6000000,
      combinedLimit: 9000000,
      grossThreshold: 55000000,
      rateHigh: 0.15,
      rateLow: 0.12
    },
    // 조세특례제한법 §126조의2
    card: {
      thresholdRate: 0.25,
      grossSplit: 70000000,
      creditRate: 0.15,
      debitRate: 0.30,
      cultureRate: 0.30,
      tradTransitRate: 0.40,
      baseLimitLowIncome: 3000000,
      baseLimitHighIncome: 2500000,
      childAddLowIncome: 500000,
      childAddHighIncome: 250000,
      childAddMax: 1000000,
      childAddMaxHighIncome: 500000,
      extraLimitLowIncome: 3000000,
      extraLimitHighIncome: 2000000
    },
    // 소득세법 §59조의4 ⑨
    standardCredit: 130000,
    // 소득세법 §59조의2 (2026년 귀속: 9세 이상, 2026.4.21. 개정 반영)
    childCredit: {
      one: 250000,
      two: 550000,
      threePlusBase: 550000,
      threePlusPerExtra: 400000
    },
    localIncomeTaxRate: 0.10,
    // 2026년 4대보험 근로자 부담률(추정용, 국민연금공단·4대사회보험 정보연계센터)
    insurance: {
      npsRate: 0.0475,
      npsMonthlyCap: 6590000,
      // 건강보험 3.595% + 장기요양(건강보험료의 13.14%) + 고용보험 0.9% = 4.9674%
      healthEmploymentRate: 0.049674
    },
    basicDeductionPerPerson: 1500000
  };

  function toNumber(v) {
    var n = typeof v === 'number' ? v : parseFloat(v);
    return isFinite(n) ? n : 0;
  }
  function nonNeg(v) {
    return Math.max(0, toNumber(v));
  }
  function floorWon(x) {
    // 부동소수점 오차 보정 후 원 미만 절사
    return Math.floor(x + 1e-6);
  }

  /* ---------- 1. 근로소득공제 (소득세법 §47) ---------- */
  function earnedIncomeDeduction(gross) {
    var g = nonNeg(gross);
    if (g <= 0) return 0;
    var d;
    if (g <= 5000000) {
      d = g * 0.70;
    } else if (g <= 15000000) {
      d = 3500000 + (g - 5000000) * 0.40;
    } else if (g <= 45000000) {
      d = 7500000 + (g - 15000000) * 0.15;
    } else if (g <= 100000000) {
      d = 12000000 + (g - 45000000) * 0.05;
    } else {
      d = 14750000 + (g - 100000000) * 0.02;
    }
    d = Math.min(d, RULES.earnedIncomeDeductionLimit, g);
    return floorWon(d);
  }

  /* ---------- 2. 종합소득 산출세액 (소득세법 §55) ---------- */
  function calculatedIncomeTax(taxableBase) {
    var b = nonNeg(taxableBase);
    if (b <= 0) return 0;
    var i, br;
    for (i = 0; i < RULES.taxBrackets.length; i++) {
      br = RULES.taxBrackets[i];
      if (b <= br.upTo) {
        return floorWon(br.base + (b - br.over) * br.rate);
      }
    }
    return 0;
  }

  function marginalRate(taxableBase) {
    var b = nonNeg(taxableBase);
    for (var i = 0; i < RULES.taxBrackets.length; i++) {
      if (b <= RULES.taxBrackets[i].upTo) return RULES.taxBrackets[i].rate;
    }
    return RULES.taxBrackets[RULES.taxBrackets.length - 1].rate;
  }

  /* ---------- 3. 근로소득세액공제 (소득세법 §59) ---------- */
  function earnedIncomeTaxCreditLimit(gross) {
    var g = nonNeg(gross);
    if (g <= 33000000) return 740000;
    if (g <= 70000000) {
      var v1 = 740000 - (g - 33000000) * 0.008;
      return floorWon(Math.max(660000, v1));
    }
    if (g <= 120000000) {
      var v2 = 660000 - (g - 70000000) * 0.5;
      return floorWon(Math.max(500000, v2));
    }
    var v3 = 500000 - (g - 120000000) * 0.5;
    return floorWon(Math.max(200000, v3));
  }

  function earnedIncomeTaxCredit(calcTax, gross) {
    var t = nonNeg(calcTax);
    if (t <= 0) return 0;
    var raw;
    if (t <= RULES.earnedIncomeTaxCredit.lowThreshold) {
      raw = t * RULES.earnedIncomeTaxCredit.lowRate;
    } else {
      raw = RULES.earnedIncomeTaxCredit.baseCredit +
        (t - RULES.earnedIncomeTaxCredit.lowThreshold) * RULES.earnedIncomeTaxCredit.highRate;
    }
    return floorWon(Math.min(raw, earnedIncomeTaxCreditLimit(gross)));
  }

  /* ---------- 4. 자녀세액공제 (소득세법 §59조의2, 2026년 귀속 9세 이상) ---------- */
  function childTaxCredit(childCount) {
    var n = Math.floor(nonNeg(childCount));
    if (n <= 0) return 0;
    if (n === 1) return RULES.childCredit.one;
    if (n === 2) return RULES.childCredit.two;
    return RULES.childCredit.threePlusBase + (n - 2) * RULES.childCredit.threePlusPerExtra;
  }

  /* ---------- 5. 연금계좌 세액공제 (소득세법 §59조의3) ---------- */
  function pensionTaxCredit(gross, pensionSavings, irp) {
    var g = nonNeg(gross);
    var p = nonNeg(pensionSavings);
    var i = nonNeg(irp);
    var rate = g <= RULES.pension.grossThreshold ? RULES.pension.rateHigh : RULES.pension.rateLow;
    var eligiblePension = Math.min(p, RULES.pension.pensionLimit);
    var eligible = Math.min(eligiblePension + i, RULES.pension.combinedLimit);
    var eligibleIrp = Math.max(0, eligible - eligiblePension);
    var credit = floorWon(eligible * rate);
    return {
      rate: rate,
      rateWithLocal: rate * 1.1,
      eligiblePension: eligiblePension,
      eligibleIrp: eligibleIrp,
      eligible: eligible,
      credit: credit,
      creditWithLocal: floorWon(credit * 1.1),
      remaining: RULES.pension.combinedLimit - eligible,
      pensionExcess: Math.max(0, p - RULES.pension.pensionLimit),
      totalPaid: p + i,
      excluded: Math.max(0, p + i - eligible)
    };
  }

  /* ---------- 6. 월세액 세액공제 (조세특례제한법 §95조의2) ---------- */
  function rentTaxCredit(gross, monthlyRent, months, eligibleFlag) {
    var g = nonNeg(gross);
    var m = Math.floor(nonNeg(months));
    if (m > 12) m = 12;
    var monthly = nonNeg(monthlyRent);
    var annualRent = floorWon(monthly * m);
    var incomeEligible = g > 0 && g <= RULES.rent.grossLimit;
    var rate = g <= RULES.rent.grossLimitHighRate ? RULES.rent.rateHigh : RULES.rent.rateLow;
    var eligible = !!eligibleFlag && incomeEligible && annualRent > 0;
    var cappedRent = Math.min(annualRent, RULES.rent.annualLimit);
    var credit = eligible ? floorWon(cappedRent * rate) : 0;
    return {
      incomeEligible: incomeEligible,
      eligible: eligible,
      rate: rate,
      rateWithLocal: rate * 1.1,
      annualRent: annualRent,
      cappedRent: eligible ? cappedRent : 0,
      credit: credit,
      creditWithLocal: floorWon(credit * 1.1),
      remainingLimit: eligible ? RULES.rent.annualLimit - cappedRent : RULES.rent.annualLimit,
      maxCredit: floorWon(RULES.rent.annualLimit * rate)
    };
  }

  /* ---------- 7. 신용카드 등 사용금액 소득공제 (조세특례제한법 §126조의2) ---------- */
  function cardDeduction(input) {
    var inp = input || {};
    var gross = nonNeg(inp.gross);
    var credit = nonNeg(inp.credit);          // 일반 신용카드 사용분
    var debit = nonNeg(inp.debit);            // 체크카드·현금영수증 등
    var tradTransit = nonNeg(inp.tradTransit); // 전통시장 + 대중교통
    var cultureInput = nonNeg(inp.culture);   // 문화체육 (총급여 7,000만원 이하만 30%)
    var lowIncome = gross <= RULES.card.grossSplit;
    var culture = lowIncome ? cultureInput : 0;
    var total = credit + debit + tradTransit + culture;
    var threshold = floorWon(gross * RULES.card.thresholdRate);
    var childCount = Math.floor(nonNeg(inp.cardChildren));

    var baseLimit, extraLimit, childAdd;
    if (lowIncome) {
      childAdd = Math.min(childCount * RULES.card.childAddLowIncome, RULES.card.childAddMax);
      baseLimit = RULES.card.baseLimitLowIncome + childAdd;
      extraLimit = RULES.card.extraLimitLowIncome;
    } else {
      childAdd = Math.min(childCount * RULES.card.childAddHighIncome, RULES.card.childAddMaxHighIncome);
      baseLimit = RULES.card.baseLimitHighIncome + childAdd;
      extraLimit = RULES.card.extraLimitHighIncome;
    }

    var result = {
      total: total,
      threshold: threshold,
      lowIncome: lowIncome,
      cultureApplied: culture,
      cultureIgnored: lowIncome ? 0 : cultureInput,
      childCount: childCount,
      childAdd: childAdd,
      baseLimit: baseLimit,
      extraLimit: extraLimit,
      tradTransit: tradTransit,
      credit: credit,
      debit: debit,
      raw: 0,
      basic: 0,
      extra: 0,
      extraEligible: 0,
      final: 0,
      excluded: 0,
      tradPart: 0,
      culturePart: 0,
      debitPart: 0,
      creditPart: 0,
      thresholdShortfall: 0
    };

    if (gross <= 0 || total <= 0) return result;
    if (total <= threshold) {
      result.thresholdShortfall = threshold - total + 1;
      return result;
    }

    var tradPart = tradTransit * RULES.card.tradTransitRate;
    var culturePart = culture * RULES.card.cultureRate;
    var debitPart = debit * RULES.card.debitRate;
    var creditPart = credit * RULES.card.creditRate;

    // 최저사용금액(총급여 25%) 차감: 신용카드 → 직불·현금(+문화체육) → 전통시장·대중교통 순
    var excluded;
    if (threshold <= credit) {
      excluded = threshold * RULES.card.creditRate;
    } else if (threshold <= credit + debit + culture) {
      excluded = credit * RULES.card.creditRate + (threshold - credit) * RULES.card.debitRate;
    } else {
      excluded = credit * RULES.card.creditRate +
        (debit + culture) * RULES.card.debitRate +
        (threshold - credit - debit - culture) * RULES.card.tradTransitRate;
    }

    var raw = floorWon(Math.max(0, tradPart + culturePart + debitPart + creditPart - excluded));
    var basic = Math.min(raw, baseLimit);
    var extra = 0;
    var extraEligible = 0;
    if (raw > baseLimit) {
      // 추가공제 재원: 전통시장·대중교통(+문화체육) 공제액, 한도 extraLimit
      extraEligible = floorWon(Math.min(tradPart + culturePart, extraLimit));
      extra = Math.min(raw - baseLimit, extraEligible);
    }

    result.tradPart = floorWon(tradPart);
    result.culturePart = floorWon(culturePart);
    result.debitPart = floorWon(debitPart);
    result.creditPart = floorWon(creditPart);
    result.excluded = floorWon(excluded);
    result.raw = raw;
    result.basic = basic;
    result.extraEligible = extraEligible;
    result.extra = extra;
    result.final = basic + extra;
    return result;
  }

  /* ---------- 8. 4대보험료 추정 (2026년 요율) ---------- */
  function estimateInsurance(gross) {
    var g = nonNeg(gross);
    var npsBase = Math.min(g, RULES.insurance.npsMonthlyCap * 12);
    var nps = floorWon(npsBase * RULES.insurance.npsRate);
    var healthEmployment = floorWon(g * RULES.insurance.healthEmploymentRate);
    return {
      nps: nps,                          // 연금보험료공제 (국민연금)
      healthEmployment: healthEmployment, // 특별소득공제 (건강·장기요양·고용보험료)
      estimated: true
    };
  }

  /* ---------- 9. 월세 세액공제 빠른 계산 (탭 2) ---------- */
  function quickRent(input) {
    var inp = input || {};
    var gross = nonNeg(inp.gross);
    var rent = rentTaxCredit(gross, inp.monthlyRent, inp.months, inp.eligible !== false);
    var standard = RULES.standardCredit;
    var diff = rent.credit - standard;
    var comparison = {
      standardCredit: standard,
      difference: diff, // 양수: 월세 세액공제가 유리, 음수: 표준세액공제가 유리
      better: diff > 0 ? 'rent' : 'standard',
      insuranceNote: '월세 세액공제를 받으면 표준세액공제 13만원과 함께 건강·고용보험료 소득공제(특별소득공제)도 포기해야 합니다. 소득이 높을수록 실질 손익분기점은 13만원보다 높아집니다.'
    };
    return { gross: gross, rent: rent, comparison: comparison };
  }

  /* ---------- 10. 종합 시뮬레이션 ---------- */
  function simulate(input) {
    var inp = input || {};
    var gross = Math.floor(nonNeg(inp.gross));
    var dependents = Math.floor(nonNeg(inp.dependents));
    var taxChildren = Math.floor(nonNeg(inp.taxChildren));
    var cardChildren = Math.floor(nonNeg(inp.cardChildren));

    var earnedDeduction = earnedIncomeDeduction(gross);
    var earnedIncome = Math.max(0, gross - earnedDeduction);
    var personalDeduction = RULES.basicDeductionPerPerson * (1 + dependents);

    var manualInsurance = inp.insuranceMode === 'manual';
    var ins;
    if (manualInsurance) {
      ins = {
        nps: floorWon(nonNeg(inp.nps)),
        healthEmployment: floorWon(nonNeg(inp.healthEmployment)),
        estimated: false
      };
    } else {
      ins = estimateInsurance(gross);
    }

    var card = cardDeduction({
      gross: gross,
      credit: inp.creditCard,
      debit: inp.debitCard,
      tradTransit: inp.tradTransit,
      culture: inp.culture,
      cardChildren: cardChildren
    });

    var pension = pensionTaxCredit(gross, inp.pension, inp.irp);
    var rent = rentTaxCredit(gross, inp.monthlyRent, inp.rentMonths, inp.rentEligible);
    var childCredit = childTaxCredit(taxChildren);
    var standardCredit = RULES.standardCredit;

    function buildPath(mode) {
      var specialIncomeDeduction = mode === 'itemized' ? ins.healthEmployment : 0;
      var taxableBase = Math.max(0, earnedIncome - personalDeduction - ins.nps - specialIncomeDeduction - card.final);
      var calcTax = calculatedIncomeTax(taxableBase);
      var earnedCredit = earnedIncomeTaxCredit(calcTax, gross);
      var specialCredit = mode === 'itemized' ? rent.credit : standardCredit;
      var specialLabel = mode === 'itemized'
        ? (rent.credit > 0 ? '월세 세액공제' : '표준세액공제 미적용(항목별 공제)')
        : '표준세액공제';
      // 세액공제 합계는 산출세액을 넘을 수 없음(결정세액은 0원 미만이 되지 않음)
      var creditSum = earnedCredit + childCredit + pension.credit + specialCredit;
      var appliedCreditSum = Math.min(creditSum, calcTax);
      var determined = Math.max(0, calcTax - appliedCreditSum);
      var localTax = floorWon(determined * RULES.localIncomeTaxRate);
      return {
        mode: mode,
        specialIncomeDeduction: specialIncomeDeduction,
        taxableBase: taxableBase,
        calcTax: calcTax,
        earnedCredit: earnedCredit,
        childCredit: childCredit,
        pensionCredit: pension.credit,
        specialCredit: specialCredit,
        specialCreditLabel: specialLabel,
        creditSum: creditSum,
        appliedCreditSum: appliedCreditSum,
        unusedCredit: Math.max(0, creditSum - calcTax),
        determined: determined,
        localTax: localTax,
        totalTax: determined + localTax
      };
    }

    var pathStandard = buildPath('standard');
    var pathItemized = buildPath('itemized');
    var chosen;
    if (pathItemized.totalTax < pathStandard.totalTax) {
      chosen = pathItemized;
    } else if (pathStandard.totalTax < pathItemized.totalTax) {
      chosen = pathStandard;
    } else {
      // 동률이면 세액공제 금액이 큰 쪽, 그래도 같으면 표준세액공제
      chosen = pathItemized.specialCredit > pathStandard.specialCredit ? pathItemized : pathStandard;
    }

    // 항목별 공제(건강·고용보험료 + 월세)를 택했을 때의 절세 효과(표준세액공제 13만원과 비교용)
    var itemizedBenefit = (pathStandard.calcTax - pathItemized.calcTax) + rent.credit;

    // 기납부세액과 비교 (기납부 지방소득세는 소득세의 10%로 가정)
    var prevRaw = inp.prevPaidTax;
    var hasPrev = prevRaw !== null && prevRaw !== undefined && prevRaw !== '' && isFinite(Number(prevRaw)) && Number(prevRaw) >= 0;
    var refund = null;
    if (hasPrev) {
      var prevNational = Math.floor(Number(prevRaw));
      var prevLocal = floorWon(prevNational * RULES.localIncomeTaxRate);
      var nationalDiff = prevNational - chosen.determined;
      var localDiff = prevLocal - chosen.localTax;
      refund = {
        prevNational: prevNational,
        prevLocal: prevLocal,
        prevTotal: prevNational + prevLocal,
        nationalDiff: nationalDiff,
        localDiff: localDiff,
        total: nationalDiff + localDiff
      };
    }

    var result = {
      rules: RULES,
      gross: gross,
      dependents: dependents,
      taxChildren: taxChildren,
      cardChildren: cardChildren,
      earnedDeduction: earnedDeduction,
      earnedIncome: earnedIncome,
      personalDeduction: personalDeduction,
      insurance: ins,
      insuranceMode: manualInsurance ? 'manual' : 'auto',
      card: card,
      pension: pension,
      rent: rent,
      childCredit: childCredit,
      standardCredit: standardCredit,
      standard: pathStandard,
      itemized: pathItemized,
      chosen: chosen,
      chosenMode: chosen.mode,
      itemizedBenefit: itemizedBenefit,
      marginalRate: marginalRate(chosen.taxableBase),
      refund: refund,
      inputs: {
        gross: gross,
        dependents: dependents,
        taxChildren: taxChildren,
        cardChildren: cardChildren,
        creditCard: nonNeg(inp.creditCard),
        debitCard: nonNeg(inp.debitCard),
        tradTransit: nonNeg(inp.tradTransit),
        culture: nonNeg(inp.culture),
        pension: nonNeg(inp.pension),
        irp: nonNeg(inp.irp),
        monthlyRent: nonNeg(inp.monthlyRent),
        rentMonths: Math.min(12, Math.floor(nonNeg(inp.rentMonths))),
        rentEligible: !!inp.rentEligible,
        prevPaidTax: hasPrev ? Math.floor(Number(prevRaw)) : null
      }
    };

    result.tips = buildTips(result);
    return result;
  }

  /* ---------- 11. 놓친 절세 한도 팁 ---------- */
  function comma(n) {
    var s = String(Math.round(Math.abs(Number(n) || 0)));
    var out = '';
    while (s.length > 3) {
      out = ',' + s.slice(-3) + out;
      s = s.slice(0, -3);
    }
    return (Number(n) < 0 ? '-' : '') + s + out;
  }
  function fmtManwonText(n) {
    var v = Math.round(Number(n) / 10000);
    if (v === 0) return comma(n) + '원';
    return comma(v) + '만원';
  }

  function buildTips(r) {
    var tips = [];
    var i, text;

    // (1) 연금저축·IRP
    if (r.gross > 0 && r.pension.remaining > 0) {
      var pensionRate = r.pension.rate;
      var potential = floorWon(r.pension.remaining * pensionRate);
      var potentialLocal = floorWon(potential * 1.1);
      // 실제로 활용 가능한 세액 한도(다른 세액공제 반영 후 남은 산출세액)
      var remainingTax = Math.max(0, r.chosen.calcTax - r.chosen.earnedCredit - r.chosen.childCredit - r.chosen.specialCredit);
      text = '연금저축·IRP 세액공제 한도 900만원 중 ' + fmtManwonText(r.pension.remaining) + '이 남아 있습니다. 한도까지 추가 납입하면 최대 ' +
        fmtManwonText(potentialLocal) + '(지방소득세 포함)을 더 절약할 수 있습니다. 2026년 12월 31일까지 입금된 금액이 인정됩니다.';
      if (r.pension.pensionExcess > 0) {
        text += ' 연금저축은 600만원까지만 공제되므로 초과분은 IRP 납입 방식을 활용하세요.';
      }
      if (remainingTax < potential) {
        text += ' 다만 남은 산출세액이 적어 실제 절세 효과는 ' + fmtManwonText(Math.min(potentialLocal, Math.floor(remainingTax * 1.1))) + ' 정도일 수 있습니다.';
      }
      tips.push({
        key: 'pension',
        title: '연금저축·IRP 한도가 남아 있어요',
        text: text,
        amount: Math.min(potentialLocal, Math.floor(remainingTax * 1.1))
      });
    }

    // (2) 월세 세액공제
    if (r.inputs.monthlyRent > 0 && r.inputs.rentMonths > 0) {
      if (!r.rent.incomeEligible) {
        tips.push({
          key: 'rent-income',
          title: '월세 세액공제 소득 기준 초과',
          text: '총급여가 8,000만원을 넘어 월세 세액공제 대상이 아닙니다. 임대인이 사업자라면 월세에 대해 현금영수증을 발급받아 신용카드 등 사용금액 소득공제에 포함하는 방법을 확인해 보세요.'
        });
      } else if (!r.rent.eligible) {
        tips.push({
          key: 'rent-flag',
          title: '월세 세액공제 요건을 확인해 보세요',
          text: '무주택 세대주(또는 세대주가 관련 공제를 받지 않는 세대원·요건을 갖춘 배우자), 국민주택규모 또는 기준시가 4억원 이하 주택, 임대차계약서 주소지와 주민등록 주소지 일치(전입신고) 요건을 모두 갖추면 월세 세액공제를 받을 수 있습니다. 요건을 충족한다면 월세 세액공제액은 ' +
            fmtManwonText(r.rent.credit) + '입니다.'
        });
      } else {
        if (r.rent.credit < r.standardCredit) {
          tips.push({
            key: 'rent-vs-standard',
            title: '월세 세액공제보다 표준세액공제가 유리해요',
            text: '월세 세액공제액 ' + comma(r.rent.credit) + '원이 표준세액공제 130,000원보다 작아 표준세액공제를 적용했습니다.'
          });
        }
        if (r.rent.remainingLimit > 0) {
          var extraCredit = floorWon(r.rent.remainingLimit * r.rent.rate);
          tips.push({
            key: 'rent-limit',
            title: '월세 세액공제 한도가 남아 있어요',
            text: '공제 대상 월세는 연 1,000만원이 한도입니다. 지금까지 ' + fmtManwonText(r.rent.cappedRent) + '을 채워 한도까지 ' + fmtManwonText(r.rent.remainingLimit) +
              '이 남았고, 이만큼 더 지출하면 최대 ' + fmtManwonText(extraCredit) + '(지방소득세 포함 ' + fmtManwonText(floorWon(extraCredit * 1.1)) + ')을 더 공제받을 수 있습니다.'
          });
        }
      }
    }

    // (3) 신용카드 등 소득공제
    var c = r.card;
    if (r.gross > 0 && c.total > 0) {
      if (c.total <= c.threshold) {
        tips.push({
          key: 'card-threshold',
          title: '카드 사용액이 최저사용금액(총급여 25%)에 못 미쳐요',
          text: '최저사용금액은 ' + fmtManwonText(c.threshold) + '이고, 지금 사용액은 ' + fmtManwonText(c.total) + '입니다. 문턱을 넘어야 소득공제가 시작되는데, 공제를 위해 소비를 늘리는 것은 오히려 손해일 수 있습니다. 결제수단을 체크카드·현금영수증(공제율 30%)으로 바꾸는 것이 더 효과적입니다.'
        });
      } else if (c.raw < c.baseLimit) {
        tips.push({
          key: 'card-room',
          title: '신용카드 등 소득공제 기본한도에 여유가 있어요',
          text: '계산된 소득공제액은 ' + fmtManwonText(c.raw) + '으로 기본한도 ' + fmtManwonText(c.baseLimit) + '까지 여유가 있습니다. 같은 지출이라면 체크카드·현금영수증(30%)이 신용카드(15%)보다 공제율이 2배 높습니다.'
        });
      } else if (c.raw === c.baseLimit || c.extra < c.extraLimit) {
        if (c.raw > c.baseLimit && c.extra < c.extraLimit) {
          var extraRoom = c.extraLimit - c.extra;
          text = '기본한도 ' + fmtManwonText(c.baseLimit) + '을 채웠습니다. 전통시장·대중교통' + (c.lowIncome ? '·문화체육' : '') +
            ' 지출에 대한 추가공제 한도 ' + fmtManwonText(c.extraLimit) + ' 중 ' + fmtManwonText(c.extra) + '을 사용했습니다(남은 한도 ' + fmtManwonText(extraRoom) + ').';
          if (c.tradTransit + c.cultureApplied === 0) {
            text += ' 전통시장·대중교통에서 결제하면 추가로 공제받을 수 있습니다.';
          }
          tips.push({ key: 'card-extra', title: '추가공제 한도가 남아 있어요', text: text });
        } else if (c.raw === c.baseLimit) {
          tips.push({
            key: 'card-extra',
            title: '기본한도를 꽉 채웠어요',
            text: '계산된 소득공제액이 기본한도 ' + fmtManwonText(c.baseLimit) + '에 딱 맞게 도달했습니다. 전통시장·대중교통(40%)' + (c.lowIncome ? '·문화체육(30%)' : '') +
              ' 지출이 더 있으면 추가한도 ' + fmtManwonText(c.extraLimit) + '까지 추가로 공제받을 수 있습니다.'
          });
        }
      }
    }

    // (4) 표준세액공제 vs 항목별 공제
    if (r.chosenMode === 'standard' && (r.insurance.healthEmployment > 0 || r.rent.credit > 0) && r.gross > 0) {
      tips.push({
        key: 'standard',
        title: '표준세액공제 13만원이 더 유리해요',
        text: '건강·고용보험료 소득공제와 월세 세액공제를 합친 항목별 공제의 절세 효과(' + fmtManwonText(r.itemizedBenefit) +
          ')보다 표준세액공제 13만원이 커서 표준세액공제를 적용했습니다.'
      });
    }

    // (5) 기납부세액 미입력
    if (r.gross > 0 && r.refund === null) {
      tips.push({
        key: 'prepaid',
        title: '기납부 소득세를 입력하면 환급·추납액을 알려드려요',
        text: '근로소득 원천징수영수증 1쪽 Ⅲ. 세액명세의 “기납부세액(주현·종전근무지 소득세 합계)”을 입력하세요. 기납부 지방소득세는 소득세의 10%로 가정해 계산합니다.'
      });
    }

    // (6) 부양가족 기본공제
    if (r.gross > 0 && r.inputs.dependents === 0 && r.inputs.taxChildren === 0) {
      tips.push({
        key: 'dependents',
        title: '부양가족이 있다면 기본공제를 확인하세요',
        text: '배우자·부모·자녀 등 기본공제 대상이 있으면 1명당 연 150만원이 근로소득금액에서 빠집니다. 소득금액 100만원 이하(근로소득만 있으면 총급여 500만원 이하) 등 요건을 확인해 보세요.'
      });
    }

    // (7) 아이가 있는데 자녀세액공제 0
    if (r.gross > 0 && r.cardChildren > 0 && r.taxChildren === 0) {
      tips.push({
        key: 'child-age',
        title: '자녀세액공제 대상 나이를 확인해 보세요',
        text: '2026년 귀속 자녀세액공제는 기본공제 대상 자녀·손자녀 중 9세 이상(2017년생은 13세 이상)이 대상입니다. 대상이면 1명 25만원, 2명 55만원, 3명 이상은 55만원 + 2명 초과 1명당 40만원을 세액에서 빼 줍니다.'
      });
    }

    for (i = 0; i < tips.length; i++) {
      // no-op: 자리 보정용
    }
    return tips;
  }

  return {
    RULES: RULES,
    earnedIncomeDeduction: earnedIncomeDeduction,
    calculatedIncomeTax: calculatedIncomeTax,
    marginalRate: marginalRate,
    earnedIncomeTaxCreditLimit: earnedIncomeTaxCreditLimit,
    earnedIncomeTaxCredit: earnedIncomeTaxCredit,
    childTaxCredit: childTaxCredit,
    pensionTaxCredit: pensionTaxCredit,
    rentTaxCredit: rentTaxCredit,
    cardDeduction: cardDeduction,
    estimateInsurance: estimateInsurance,
    quickRent: quickRent,
    simulate: simulate,
    buildTips: buildTips
  };
});

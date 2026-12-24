/*!
 * 돈체크24 — 대출 이자·월 상환액 계산 엔진 (원리금균등상환·원금균등상환·만기일시상환)
 * - 의존성 없음. 브라우저 전역(window.LoanCalc)과 Node/QuickJS(module.exports)에서 모두 동작.
 * - 기준 확인일: 2026-12-24
 *
 * [계산 원칙]
 *   · 대출 원금 P, 연 이자율 r(%), 월 이자율 i = r / 100 / 12, 총 상환 개월 n, 거치 개월 g(0 ≤ g < n)
 *   · 거치기간(g개월)에는 원금 상환 없이 이자만 납부(P × i)합니다.
 *   · 원리금균등상환: 거치 후 m = n − g 개월 동안 매월 같은 금액 A를 냅니다.
 *       i > 0 : A = P × i × (1+i)^m ÷ ((1+i)^m − 1)
 *       i = 0 : A = P ÷ m
 *     매월 이자 = 전월 잔액 × i, 원금 = A − 이자(마지막 달은 잔액 전부).
 *   · 원금균등상환: 거치 후 m개월 동안 매월 원금 P ÷ m을 같게 갚고, 이자는 전월 잔액 × i.
 *       월 납부액 = P ÷ m + 잔액 × i (납부액은 매월 감소).
 *   · 만기일시상환: 만기까지 매월 이자 P × i만 납부하고, 마지막 달에 원금 P 전액 + 이자를 납부.
 *       거치기간이 있어도 계산 결과는 같습니다(원래 매월 이자만 내는 구조).
 *   · 0% 이자(무이자)도 정상 계산합니다. 원리금균등·원금균등 모두 매월 P ÷ m, 총 이자 0원.
 *   · 금액은 원 단위 반올림(Math.round)한 값을 결과에 담고, 합계는 반올림 전 월별 금액을 더한 뒤 반올림합니다.
 *       따라서 월별 반올림 값의 합과 총액이 1~몇 원 다를 수 있습니다.
 *
 * [참고] 실제 금융기관은 일수 단위(365일·윤년) 이자, 원 단위 절사, 중도상환수수료, 인지세,
 *       변동금리 재산정 등에 따라 금액이 달라질 수 있습니다. 이 계산기는 원리금균등·원금균등·만기일시의
 *       표준 상환 공식을 단순 적용한 참고용 도구입니다.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.LoanCalc = factory();
  }
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  var TYPES = [
    { id: 'equalPI', name: '원리금균등상환', short: '원리금균등', desc: '매월 원금+이자를 같은 금액으로' },
    { id: 'equalPrincipal', name: '원금균등상환', short: '원금균등', desc: '매월 같은 원금, 이자는 매월 감소' },
    { id: 'bullet', name: '만기일시상환', short: '만기일시', desc: '매월 이자만, 원금은 만기일에 한 번에' }
  ];

  var LIMITS = {
    maxMonths: 600,      // 50년
    maxAnnualRate: 100   // 연 100%
  };

  function roundWon(x) {
    if (!isFinite(x)) return 0;
    return Math.round(x + 1e-9);
  }

  function normalize(input) {
    input = input || {};
    var principal = Number(input.principal);
    if (!isFinite(principal) || principal < 0) principal = 0;
    principal = Math.round(principal);
    if (principal > 1e13) principal = 1e13;

    var annualRate = Number(input.annualRate);
    if (!isFinite(annualRate) || annualRate < 0) annualRate = 0;
    if (annualRate > LIMITS.maxAnnualRate) annualRate = LIMITS.maxAnnualRate;

    var months = Math.floor(Number(input.months));
    if (!isFinite(months) || months < 0) months = 0;
    if (months > LIMITS.maxMonths) months = LIMITS.maxMonths;

    var grace = Math.floor(Number(input.graceMonths));
    if (!isFinite(grace) || grace < 0) grace = 0;
    if (months > 0 && grace > months - 1) grace = months - 1;
    if (months === 0) grace = 0;

    return {
      principal: principal,
      annualRate: annualRate,
      monthlyRate: annualRate / 100 / 12,
      months: months,
      graceMonths: grace
    };
  }

  /* 원리금균등 월 납부액(거치 후 m개월 기준) */
  function levelPayment(principal, monthlyRate, months) {
    if (months <= 0 || principal <= 0) return 0;
    if (monthlyRate <= 0) return principal / months;
    var pow = Math.pow(1 + monthlyRate, months);
    return principal * monthlyRate * pow / (pow - 1);
  }

  /* 월별 상환 스케줄(반올림 전 원 단위 실수) */
  function buildSchedule(type, p) {
    var P = p.principal, i = p.monthlyRate, n = p.months, g = p.graceMonths;
    var rows = [];
    if (P <= 0 || n <= 0) return rows;

    var balance = P;
    var m = n - g;
    var annuity = levelPayment(P, i, m);
    var equalPrin = P / m;

    for (var month = 1; month <= n; month++) {
      var interest = balance * i;
      var prinPaid = 0;
      var payment = 0;

      if (type === 'equalPI') {
        if (month <= g) {
          prinPaid = 0;
          payment = interest;
        } else {
          prinPaid = (month === n) ? balance : (annuity - interest);
          if (prinPaid < 0) prinPaid = 0;
          if (prinPaid > balance) prinPaid = balance;
          payment = prinPaid + interest;
        }
      } else if (type === 'equalPrincipal') {
        if (month <= g) {
          prinPaid = 0;
          payment = interest;
        } else {
          prinPaid = (month === n) ? balance : equalPrin;
          if (prinPaid > balance) prinPaid = balance;
          payment = prinPaid + interest;
        }
      } else { /* bullet */
        if (month === n) {
          prinPaid = balance;
          payment = prinPaid + interest;
        } else {
          prinPaid = 0;
          payment = interest;
        }
      }

      balance -= prinPaid;
      if (month === n) balance = 0;

      rows.push({
        month: month,
        payment: payment,
        principal: prinPaid,
        interest: interest,
        balance: balance
      });
    }
    return rows;
  }

  function summarize(type, p) {
    var meta = null;
    for (var t = 0; t < TYPES.length; t++) {
      if (TYPES[t].id === type) { meta = TYPES[t]; break; }
    }
    if (!meta) meta = { id: type, name: type, short: type, desc: '' };

    var rows = buildSchedule(type, p);
    var n = rows.length;
    if (n === 0) {
      return {
        id: meta.id, name: meta.name, short: meta.short, desc: meta.desc,
        firstPayment: 0, lastPayment: 0, minPayment: 0, maxPayment: 0,
        regularPayment: 0, graceMonthlyInterest: 0,
        totalInterest: 0, totalPayment: 0, interestRatio: 0,
        schedule: [], yearly: []
      };
    }

    var sumInterest = 0, sumPayment = 0, sumPrincipal = 0;
    var minPay = Infinity, maxPay = -Infinity;
    var yearly = [];
    var y = null;
    for (var k = 0; k < n; k++) {
      var r = rows[k];
      sumInterest += r.interest;
      sumPayment += r.payment;
      sumPrincipal += r.principal;
      if (r.payment < minPay) minPay = r.payment;
      if (r.payment > maxPay) maxPay = r.payment;

      var yr = Math.floor(k / 12) + 1;
      if (!y || y.year !== yr) {
        y = { year: yr, principal: 0, interest: 0, payment: 0, endBalance: 0, months: 0 };
        yearly.push(y);
      }
      y.principal += r.principal;
      y.interest += r.interest;
      y.payment += r.payment;
      y.endBalance = r.balance;
      y.months += 1;
    }

    var yearlyOut = yearly.map(function (row) {
      return {
        year: row.year,
        principal: roundWon(row.principal),
        interest: roundWon(row.interest),
        payment: roundWon(row.payment),
        endBalance: roundWon(row.endBalance),
        months: row.months
      };
    });

    var monthlyOut = rows.map(function (r) {
      return {
        month: r.month,
        payment: roundWon(r.payment),
        principal: roundWon(r.principal),
        interest: roundWon(r.interest),
        balance: roundWon(r.balance)
      };
    });

    var regular;
    if (type === 'equalPI') {
      regular = roundWon(levelPayment(p.principal, p.monthlyRate, n - p.graceMonths));
    } else if (type === 'equalPrincipal') {
      regular = roundWon(p.principal / (n - p.graceMonths) + p.principal * p.monthlyRate);
    } else {
      regular = roundWon(p.principal * p.monthlyRate);
    }

    var graceInterest = p.graceMonths > 0 ? roundWon(p.principal * p.monthlyRate) : 0;
    var totalInterest = roundWon(sumInterest);
    var totalPayment = roundWon(sumPayment);

    return {
      id: meta.id, name: meta.name, short: meta.short, desc: meta.desc,
      firstPayment: roundWon(rows[0].payment),
      lastPayment: roundWon(rows[n - 1].payment),
      minPayment: roundWon(minPay),
      maxPayment: roundWon(maxPay),
      regularPayment: regular,
      graceMonthlyInterest: graceInterest,
      totalInterest: totalInterest,
      totalPayment: totalPayment,
      interestRatio: p.principal > 0 ? totalInterest / p.principal : 0,
      schedule: monthlyOut,
      yearly: yearlyOut,
      // 반올림 전 원금 합계(검증용) — 원금과 같아야 함
      _principalSum: sumPrincipal
    };
  }

  function compareAll(input) {
    var p = normalize(input);
    var equalPI = summarize('equalPI', p);
    var equalPrincipal = summarize('equalPrincipal', p);
    var bullet = summarize('bullet', p);
    var results = [equalPI, equalPrincipal, bullet];

    var lowest = results[0], highest = results[0];
    for (var i = 1; i < results.length; i++) {
      if (results[i].totalInterest < lowest.totalInterest) lowest = results[i];
      if (results[i].totalInterest > highest.totalInterest) highest = results[i];
    }

    return {
      inputs: p,
      results: results,
      byId: { equalPI: equalPI, equalPrincipal: equalPrincipal, bullet: bullet },
      lowestInterestId: lowest.id,
      highestInterestId: highest.id,
      interestSpread: roundWon(highest.totalInterest - lowest.totalInterest)
    };
  }

  return {
    TYPES: TYPES,
    LIMITS: LIMITS,
    normalize: normalize,
    levelPayment: levelPayment,
    buildSchedule: buildSchedule,
    summarize: summarize,
    compareAll: compareAll
  };
});

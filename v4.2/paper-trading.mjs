#!/usr/bin/env node
// Paper trading simulation for model v4.2. Three virtual portfolios, thresholds 0.3 / 0.4 / 0.6.
// Signal source: v4.2 nine-axis lines in token-analysis.md; prices from monitor-state.json.
// Aligned with model-v3.md / model-v4.md v4.2 spec:
//   - EMA(alpha=0.5) smoothed composite score per token
//   - 0.15 hysteresis deadzone (smoothed change < 0.15 does not change effective decision score)
//   - 2x consecutive confirmations above/below threshold before opening/closing signal trades
//   - Stop-loss (-10%) and profit-protection exits remain immediate (exempt from deadzone & 2x confirm)
//   - Buy-side $0.02 gas fee included in realizedPnl (matching sell-side $0.02 gas)
//   - Seeded positions/trades (seeded: true) strictly separated from pure-signal metrics
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const DIR = path.dirname(fileURLToPath(import.meta.url)) + '/';
const args = process.argv.slice(2);
const stateArgIdx = args.indexOf('--state');
const STATE_PATH = stateArgIdx >= 0 && args[stateArgIdx + 1] ? args[stateArgIdx + 1] : (DIR + 'paper-state.json');
const DRY_RUN = args.includes('--dry-run');

const readJson = (p, d) => { try { return JSON.parse(fs.readFileSync(p, 'utf8')); } catch { return d; } };
const SYMBOLS = ['WETH', 'WBTC', 'LINK', 'UNI', 'AAVE'];
const THRESHOLDS = [0.3, 0.4, 0.6];
const TRADE_USDC = 5;
const SLIPPAGE = 0.001;
const GAS_USD = 0.02;
const EMA_ALPHA = 0.5;
const DEADZONE = 0.15;
const CONFIRM_COUNT = 2;
const STOP_LOSS_PCT = -0.10;
const FALLBACK_IMPACT_PCT = 0.1; // conservative fallback if impact is anomalous/missing

// Parse all v4.2 nine-axis lines per symbol to compute EMA(0.5) & 0.15 deadzone
const rawSeries = Object.fromEntries(SYMBOLS.map(s => [s, new Map()]));
for (const line of fs.readFileSync(DIR + 'token-analysis.md', 'utf8').split('\n')) {
  if (!line.includes('趨勢線') || !line.includes('KOL')) continue;
  const m = line.match(/^- (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) \| (\w+) \| 價格 \$([\d.]+) \| 複合分 ([+-]?[\d.]+|無)/);
  if (m && SYMBOLS.includes(m[2]) && m[4] !== '無') {
    rawSeries[m[2]].set(m[1], { t: m[1], price: +m[3], raw: +m[4] });
  }
}

const scores = {};
for (const s of SYMBOLS) {
  const entries = [...rawSeries[s].values()].sort((a, b) => a.t.localeCompare(b.t));
  if (!entries.length) continue;
  let smoothed = entries[0].raw;
  let prevSmoothed = null;
  let effectiveScore = smoothed;
  let inDeadzone = false;
  for (let i = 1; i < entries.length; i++) {
    prevSmoothed = smoothed;
    smoothed = EMA_ALPHA * entries[i].raw + (1 - EMA_ALPHA) * smoothed;
    if (Math.abs(smoothed - effectiveScore) >= DEADZONE) {
      effectiveScore = smoothed;
      inDeadzone = false;
    } else {
      inDeadzone = true;
    }
  }
  const latest = entries[entries.length - 1];
  scores[s] = {
    t: latest.t,
    price: latest.price,
    composite: latest.raw,
    raw: latest.raw,
    smoothed: +smoothed.toFixed(4),
    prevSmoothed: prevSmoothed == null ? null : +prevSmoothed.toFixed(4),
    effectiveScore: +effectiveScore.toFixed(4),
    inDeadzone,
    samples: entries.length,
  };
}

const mon = readJson(DIR + 'monitor-state.json', { history: {} });
const prices = {}, impacts = {}, impactAnomalies = {};
for (const s of SYMBOLS) {
  const h = mon.history?.[s] || [];
  const last = h[h.length - 1];
  prices[s] = last?.price ?? scores[s]?.price;
  const isAnom = Boolean(last?.impactAnomaly || last?.impact == null || last?.impact < 0);
  impactAnomalies[s] = isAnom;
  impacts[s] = isAnom ? FALLBACK_IMPACT_PCT : last.impact;
}

const state = readJson(STATE_PATH, null) || {
  startedAt: new Date().toISOString(),
  model: 'v4.2',
  portfolios: Object.fromEntries(THRESHOLDS.map(t => [t, { threshold: t, cash: 20, positions: {}, realizedPnl: 0, trades: 0, wins: 0, lastSignal: {}, confirm: {} }])),
  equity: [],
  trades: [],
};
state.model = 'v4.2';
state.rules = { emaAlpha: EMA_ALPHA, deadzone: DEADZONE, confirmCount: CONFIRM_COUNT, buyGasUsd: GAS_USD, sellGasUsd: GAS_USD, stopLossPct: STOP_LOSS_PCT };
state.signalState = scores;

for (const t of THRESHOLDS) {
  if (!state.portfolios[t]) {
    state.portfolios[t] = { threshold: t, cash: 20, positions: {}, realizedPnl: 0, trades: 0, wins: 0, lastSignal: {}, confirm: {}, addedAt: new Date().toISOString() };
  }
  state.portfolios[t].lastSignal ??= {};
  state.portfolios[t].confirm ??= {};
}

const events = [];
const now = new Date();
const ts = now.toLocaleString('sv-SE', { timeZone: 'Asia/Taipei' }).slice(0, 16);

// Seed test position: node paper-trading.mjs --seed WETH 5
if (args[0] === '--seed') {
  const sym = args[1] || 'WETH', amt = +(args[2] || 5);
  for (const thr of THRESHOLDS) {
    const p = state.portfolios[thr];
    if (p.positions[sym]) continue;
    const costPct = SLIPPAGE + Math.min(impacts[sym] / 100, 0.005) * (amt / 100);
    const qty = (amt * (1 - costPct)) / prices[sym];
    p.cash -= amt + GAS_USD;
    p.positions[sym] = { qty, entryPrice: prices[sym], entryTime: ts, entryComposite: scores[sym]?.smoothed ?? null, entryRawComposite: scores[sym]?.raw ?? null, cost: amt, buyGas: GAS_USD, seeded: true };
    p.trades++;
    const tr = { t: ts, threshold: thr, symbol: sym, side: 'buy', price: prices[sym], qty, usdc: amt, buyGas: GAS_USD, composite: scores[sym]?.raw ?? null, smoothedComposite: scores[sym]?.smoothed ?? null, seeded: true };
    state.trades.push(tr);
    events.push(tr);
  }
}

function executeSell(p, thr, s, sc, costPct, reason) {
  const pos = p.positions[s];
  const buyGas = pos.buyGas ?? GAS_USD;
  const totalCost = pos.cost + buyGas;
  const proceeds = pos.qty * prices[s] * (1 - costPct) - GAS_USD;
  const pnl = proceeds - totalCost;
  p.cash += proceeds;
  p.realizedPnl += pnl;
  if (pnl > 0) p.wins++;
  const tr = {
    t: ts,
    threshold: thr,
    symbol: s,
    side: 'sell',
    price: prices[s],
    qty: pos.qty,
    usdc: +proceeds.toFixed(4),
    composite: sc.raw,
    smoothedComposite: sc.smoothed,
    effectiveScore: sc.effectiveScore,
    pnl: +pnl.toFixed(4),
    buyGas,
    sellGas: GAS_USD,
    buyGasIncluded: true,
    entryPrice: pos.entryPrice,
    entryTime: pos.entryTime,
    seeded: Boolean(pos.seeded),
    reason,
  };
  state.trades.push(tr);
  events.push(tr);
  delete p.positions[s];
}

for (const thr of THRESHOLDS) {
  const p = state.portfolios[thr];
  for (const s of SYMBOLS) {
    const sc = scores[s];
    if (!sc || !prices[s]) continue;
    const costPct = SLIPPAGE + Math.min(impacts[s] / 100, 0.005) * (TRADE_USDC / 100);

    // 1. Immediate exits (stop-loss & profit-protection) — exempt from 2x confirm & deadzone
    if (p.positions[s]) {
      const pos = p.positions[s];
      const buyGas = pos.buyGas ?? GAS_USD;
      const totalCost = pos.cost + buyGas;
      const estProceeds = pos.qty * prices[s] * (1 - costPct) - GAS_USD;
      const estPnl = estProceeds - totalCost;
      const stopLossHit = (estPnl / totalCost) <= STOP_LOSS_PCT;
      const entryRef = pos.entryComposite ?? 0;
      const bigBearShift = (sc.smoothed <= entryRef - 0.8) || (sc.raw <= entryRef - 0.8) || (sc.prevSmoothed != null && (sc.prevSmoothed - sc.smoothed) >= 0.8);
      const profitProtectHit = estPnl > 0 && bigBearShift;
      if (stopLossHit) {
        executeSell(p, thr, s, sc, costPct, 'stop-loss');
        p.confirm[s] = { buyCount: 0, sellCount: 0, lastSignalTime: sc.t };
        continue;
      }
      if (profitProtectHit) {
        executeSell(p, thr, s, sc, costPct, 'profit-protect');
        p.confirm[s] = { buyCount: 0, sellCount: 0, lastSignalTime: sc.t };
        continue;
      }
    }

    // 2. Signal-driven entries/exits — only advance on new analysis timestamp
    const prevKey = p.lastSignal[s] || '';
    const prevTime = prevKey.slice(0, 16);
    const signalKey = `${sc.t}:${sc.raw}`;
    const isNewAnalysis = sc.t !== prevTime;
    if (!isNewAnalysis) {
      if (p.lastSignal[s] !== signalKey) p.lastSignal[s] = signalKey;
      continue;
    }
    p.lastSignal[s] = signalKey;

    const c = p.confirm[s] || { buyCount: 0, sellCount: 0, lastSignalTime: null };
    if (sc.effectiveScore >= thr) {
      c.buyCount = (c.buyCount || 0) + 1;
      c.sellCount = 0;
    } else if (sc.effectiveScore <= -thr) {
      c.sellCount = (c.sellCount || 0) + 1;
      c.buyCount = 0;
    } else {
      c.buyCount = 0;
      c.sellCount = 0;
    }
    c.lastSignalTime = sc.t;
    p.confirm[s] = c;

    if (c.buyCount >= CONFIRM_COUNT && !p.positions[s] && p.cash >= TRADE_USDC + GAS_USD) {
      const qty = (TRADE_USDC * (1 - costPct)) / prices[s];
      p.cash -= TRADE_USDC + GAS_USD;
      p.positions[s] = {
        qty,
        entryPrice: prices[s],
        entryTime: ts,
        entryComposite: sc.smoothed,
        entryRawComposite: sc.raw,
        cost: TRADE_USDC,
        buyGas: GAS_USD,
        seeded: false,
      };
      p.trades++;
      const tr = {
        t: ts,
        threshold: thr,
        symbol: s,
        side: 'buy',
        price: prices[s],
        qty,
        usdc: TRADE_USDC,
        buyGas: GAS_USD,
        composite: sc.raw,
        smoothedComposite: sc.smoothed,
        effectiveScore: sc.effectiveScore,
        seeded: false,
        reason: 'signal-2x-confirm',
      };
      state.trades.push(tr);
      events.push(tr);
    } else if (p.positions[s] && c.sellCount >= CONFIRM_COUNT) {
      executeSell(p, thr, s, sc, costPct, 'signal-2x-confirm');
    }
  }
}

// Recompute accurate net-of-buy-gas realized & unrealized metrics, separating seeded vs pure-signal
for (const thr of THRESHOLDS) {
  const p = state.portfolios[thr];
  const pTrades = state.trades.filter(t => String(t.threshold) === String(thr));
  const buys = pTrades.filter(t => t.side === 'buy');
  const sells = pTrades.filter(t => t.side === 'sell');

  let pureRealized = 0, seededRealized = 0;
  let pureSells = 0, seededSells = 0, pureWins = 0, seededWins = 0;

  for (const s of sells) {
    const matchBuy = buys.find(b => b.symbol === s.symbol && b.t === s.entryTime);
    const isSeeded = Boolean(s.seeded || matchBuy?.seeded);
    const netPnl = s.buyGasIncluded ? s.pnl : (s.pnl - GAS_USD);
    if (isSeeded) {
      seededRealized += netPnl;
      seededSells++;
      if (netPnl > 0) seededWins++;
    } else {
      pureRealized += netPnl;
      pureSells++;
      if (netPnl > 0) pureWins++;
    }
  }

  let pureUnreal = 0, seededUnreal = 0;
  for (const [sym, pos] of Object.entries(p.positions)) {
    const val = pos.qty * (prices[sym] || pos.entryPrice);
    const unreal = val - (pos.cost + (pos.buyGas ?? GAS_USD));
    if (pos.seeded) seededUnreal += unreal;
    else pureUnreal += unreal;
  }

  p.pureSignalRealizedPnl = +pureRealized.toFixed(4);
  p.seededRealizedPnl = +seededRealized.toFixed(4);
  p.pureSignalUnrealizedPnl = +pureUnreal.toFixed(4);
  p.seededUnrealizedPnl = +seededUnreal.toFixed(4);
  p.pureSignalTrades = buys.filter(b => !b.seeded).length;
  p.seededTrades = buys.filter(b => b.seeded).length;
  p.pureSignalWins = pureWins;
  p.seededWins = seededWins;
  p.realizedPnl = +(pureRealized + seededRealized).toFixed(4);
}

const equityOf = p => p.cash + Object.entries(p.positions).reduce((a, [s, pos]) => a + pos.qty * (prices[s] || pos.entryPrice), 0);
const snap = {
  t: now.getTime(),
  ts,
  prices,
  scores: Object.fromEntries(SYMBOLS.map(s => [s, scores[s]?.raw ?? null])),
  smoothedScores: Object.fromEntries(SYMBOLS.map(s => [s, scores[s]?.smoothed ?? null])),
  equity: Object.fromEntries(THRESHOLDS.map(t => [t, +equityOf(state.portfolios[t]).toFixed(4)])),
};
const lastEq = state.equity[state.equity.length - 1];
if (!lastEq || now.getTime() - lastEq.t >= 5 * 60 * 1000 || events.length) state.equity.push(snap);
state.equity = state.equity.filter(e => now.getTime() - e.t < 30 * 24 * 3600 * 1000);
state.updatedAt = now.toISOString();

if (!DRY_RUN) {
  const tmpPath = STATE_PATH + '.tmp.' + process.pid;
  fs.writeFileSync(tmpPath, JSON.stringify(state, null, 1));
  fs.renameSync(tmpPath, STATE_PATH);
  if (events.length && STATE_PATH === DIR + 'paper-state.json') {
    const lines = events.map(tr => `- ${tr.t} | 門檻 ±${tr.threshold} | ${tr.side === 'buy' ? '買入' : '賣出'} ${tr.symbol} @ $${tr.price} | 原始分 ${tr.composite} / EMA ${tr.smoothedComposite ?? 'N/A'}${tr.pnl !== undefined ? ` | 淨損益 ${tr.pnl >= 0 ? '+' : ''}$${tr.pnl}` : ''}${tr.seeded ? ' | [seeded]' : ''}${tr.reason ? ` | ${tr.reason}` : ''}`).join('\n') + '\n';
    fs.appendFileSync(DIR + 'paper-trades.md', lines);
  }
}

const summary = Object.fromEntries(THRESHOLDS.map(t => {
  const p = state.portfolios[t];
  return [t, {
    equity: snap.equity[t],
    pnl: +(snap.equity[t] - 20).toFixed(4),
    realizedPnl: p.realizedPnl,
    pureSignalRealizedPnl: p.pureSignalRealizedPnl,
    seededRealizedPnl: p.seededRealizedPnl,
    pureSignalUnrealizedPnl: p.pureSignalUnrealizedPnl,
    seededUnrealizedPnl: p.seededUnrealizedPnl,
    trades: p.trades,
    pureSignalTrades: p.pureSignalTrades,
    seededTrades: p.seededTrades,
    openPositions: Object.keys(p.positions),
  }];
}));

console.log(JSON.stringify({ wake: events.length > 0, events, summary, scores: snap.scores, smoothedScores: snap.smoothedScores }));

# Crypto Model v5 規格書（PAPER ONLY，$20 實戰對齊紙盤）

- 定稿時間：2026-12-20 15:50 UTC+8
- 依據：12 席共識草案（CHIEF 彙整 15:41 UTC+8）＋ RISK 三項終審鎖定裁定＋使用者指示「立即實作 v5，只跑 $20 實戰對齊紙盤（單筆 $8–$10、最多 1 倉）」
- 模式：**PAPER ONLY**。不讀取私鑰、不呼叫 owner-trade.mjs、不送出任何鏈上交易。
- v4.2 封存：本機封存（未收錄於本儲存庫）（project/ 完整副本、monitor-daemon.mjs、bridge、v4.2-eval-report.md、paper-state 快照）。v4.2 `paper-trading.mjs` 已自 daemon 移除，v4.2 紙盤凍結為歷史基準。

## 1. 檔案
| 檔案 | 用途 |
|---|---|
| `v5/lib.mjs` | 參數與純函式（成本、閘門、體制、特徵、UNI 追蹤） |
| `v5/engine.mjs` | 三層引擎，每 5 分鐘＋啟動時執行；評分並決定紙盤進場 |
| `v5/paper-book.mjs` | $20 紙盤帳本（開倉／平倉／權益／畢業門檻） |
| `v5/exit-monitor.mjs` | 與評分解耦的 1 分鐘出場監控 |
| `v5/test-v5.mjs` | 單元測試（使用隔離暫存目錄） |
| `v5/ledger.jsonl` | append-only 交易與生命週期事件 |
| `v5/signals.jsonl` | append-only 每 5 分鐘評分快照 |
| `v5/whale-unit-delta.jsonl` | append-only 大戶各幣「純數量」餘額與變化（影子紀錄） |
| `v5/state.json` | 原子寫入（tmp + rename）的當前狀態 |

## 2. 標的池
- Tier 1 可交易：WETH、WBTC、LINK、AAVE。
- UNI：只觀察。持續 KILL，直到鏈上 100 USDC 池衝擊連續 24h ≤ 0.35%（`uniRecovery.uniRecoveryStreakHours`，任一筆 > 0.35%、異常或取樣缺口 > 5 分鐘即歸零）。達標後僅轉為 `PENDING_RISK_CONDITIONAL`（50% 倉位、2.5× C_rt、需 RISK 明確核准），永不自動交易；`paper-book` 亦拒絕非 Tier 1 標的。
- 擴充六幣 PEPE／SHIB／COMP／LDO／CRV／ENS：移出 v5 評分與交易。

## 3. 第一層：硬閘門（fail-closed，任一不過即 NO_TRADE）
1. 60 分鐘連續性：monitor 近 60 分鐘無 > 5 分鐘缺口且連續 ≥ 60 分鐘（全域與單幣）。
2. 報價新鮮度：鏈上报價 ≤ 5 分鐘；volume-state ≤ 15 分鐘；Coinbase ticker ≤ 5 分鐘。
3. 資料潔淨：`impactAnomaly`、負衝擊、缺衝擊、`volumeAnomaly` 任一成立即 KILL 該幣。不沿用舊值、不重分配權重。
4. 流動性：0 ≤ 衝擊 ≤ 0.50%；0.35%–0.50% 為 CONDITIONAL（需 RISK），v5 不自動進場。
5. **進場前雙源價差（RISK 鎖定）**：|P_onchain − P_coinbase| / P_coinbase > 1.5% 或無法取得 → `BLIND -> KILL`。
6. **成本閘門（RISK 鎖定）**：`E[r_H | x] ≥ 2.0 × C_rt`，嚴格 2.0 倍，傳入較低倍數也會被強制為 2.0。
   - `C_rt = roundTripGasPct + roundTripPoolFeePct + roundTripSlippagePct`
   - roundTripGasPct = 2 × $0.02 / 單筆金額（$8 → 0.50%）
   - roundTripPoolFeePct = 2 × 池費（WETH/WBTC 0.05%，LINK/AAVE/UNI 0.30%）
   - roundTripSlippagePct = 2 × 0.05% 滑價緩衝 + 2 × 即時池衝擊
   - 基準以 $8 單筆計算；若實際選擇 $9/$10，會以該金額重算並再次檢查。
   - 單筆 C_rt > 1.20% → KILL。
7. 資金／倉位：$20 紙盤，單筆嚴格 $8.00–$10.00，最多同時 1 倉，禁止 $20 全倉。
8. 資金防磨損：權益 ≤ $17 或單日虧損 ≥ $1 → FLOOR_HALTED（僅人工可解）；近 7 日成本 ≥ $0.60 或當日 2 筆來回 → CHURN HALT。
9. 體制 HIGH_VOL 或 BLIND → 不開新倉。

## 4. 第二層：三態體制
以 Coinbase 1h 已完成 K 線的 WETH+WBTC 等權指數計算：σ_h＝近 24 根小時對數報酬標準差；方向強度＝近 24 根對數價格線性迴歸 R²。
- HIGH_VOL：σ_h > 1.5%，或 1h 報酬 ≤ −1.5σ_h，或 Polymarket WETH 月度分數（市場量 ≥ $50k）1h 變化 ≤ −0.5。
- TREND：σ_h ≥ 0.65% 且 24h R² ≥ 0.45。
- RANGE：其餘情況。
v4.2 反向的趨勢線軸已完全移除，不作方向因子。

## 5. 第三層：正交因子與 E[r_H | x]
- 均值回歸 mr＝0.5·clip(−z/2) + 0.25·clip((50−RSI14)/20) + 0.25·clip((0.5−%B)/0.5)，z＝(P−EMA50)/EMA50 除以波動離散度。
- 動量 mom＝tanh(平均[ r_4h/(σ√4), r_12h/(σ√12), r_24h/(σ√24) ])。
- RANGE：只用 mr，動量權重 0；未處於區間極端（48h 位置 > 0.15 且 z > −1.5）時多方邊際壓為 ≤ 0；MACD 負柱仍在擴大時 mr 減半（防接刀）；量比 > 2.5 且當小時下跌時多方邊際壓為 ≤ 0。
- TREND：0.8·mom（mom > 0 時加 0.2·max(mr,0)）；逆勢均值回歸停用；mom > 0 但量比 < 1.2 時減半。
- HIGH_VOL：0.5·mr，且不開新倉。
- 交易量只作濾網，不作方向權重；流動性只作成本與閘門。
- **WHALE 軸權重鎖定 0%**。引擎以唯讀 RPC 讀取 whale-config 內 6 個錢包的 ETH/WBTC/LINK/UNI/AAVE/USDC/USDT 餘額，將純數量（非 USD）與相對前筆的數量變化寫入 `whale-unit-delta.jsonl`，並追蹤 daysCollected 與 nonOverlappingSamples（≥ 4h 間隔）。啟用前提：≥ 14 天且 ≥ 60–100 個不重疊 4h–24h 樣本外樣本通過 Purged Walk-Forward，再經 RISK 核准，上限 5%。
- 情緒／KOL：不進方向評分。
- 校正：`E[r_H | x] = composite × σ_h × √H × shrinkage`，H = 8h，shrinkage = 0.25（尚未經樣本外校準的保守先驗；只可用 walk-forward 結果調整）。

## 6. 紙盤帳本（唯一：$20 實戰對齊組）
- 起始現金 20.00 USDC，無種子倉。
- 單筆：$8 基本；E ≥ 1.5 × 所需邊際 → $9；E ≥ 2.0 × 所需邊際 → $10；強制夾在 [8, 10]。
- 成本：每邊 Gas $0.02；每邊池費＋滑價緩衝＋衝擊按名目扣除。grossPnl、gasCosts、totalCosts、netPnl 分開記錄。
- 候選排序：E / 所需邊際 由高到低，同分取衝擊較低者（高相關幣同向只開 1 檔，由最多 1 倉自然保證）。

## 7. 1 分鐘出場監控（exit-monitor.mjs）
- 硬停損：−clip(2.0 × σ_4h, 2.0%, 2.5%)，即 −2.0% 至 −2.5%，絕不超过 −2.5%；立即觸發，不受 4h 最短持有限制。
- 持倉後雙源價差：> 3% 記錄 WARN（ledger＋state.exitWarnings）；> 10% 立即 EMERGENCY_EXIT（不受 4h 限制）。
- 硬停利：毛利 ≥ +8.0%。
- 移動停損：淨利 ≥ max(3.0%, 2.5 × C_rt) 啟動，自高點回落 1.5% 出場。
- 最短持有 4h：4h 內不因訊號翻轉（E ≤ 0）出場；滿 4h 後訊號翻轉才可出場。
- 時間出場：24h 且 |淨損益| < 0.8% → 死水出場；48h → 強制結清。
- 報價過期 > 5 分鐘：記錄 EXIT_MONITOR_BLIND，不出場。
- 無持倉時每分鐘更新權益並輸出 FLAT 健康狀態。

## 8. 紙盤畢業門檻（state.graduation）
pureCloses ≥ 30、elapsedDays ≥ 7、netEV > 0、profitFactor ≥ 1.25、gasPctOfGross < 35%、maxDrawdown < 8%。六項全過且 RISK 明確簽核前，狀態固定為 `PAPER_ONLY_NOT_GRADUATED`。畢業也不代表實盤，仍需人類核准。

## 9. 排程
- monitor-daemon.mjs：每 60 秒 monitor.mjs → polymarket.mjs → v5/exit-monitor.mjs → bridge；每 3 分鐘 whale-monitor.mjs、ta.mjs、volume.mjs；每 5 分鐘＋啟動時 v5/engine.mjs。v4.2 paper-trading.mjs 不再執行。
- bridge 在 consolidated-snapshot.json 的 `cryptoModelV5` 與 consolidated-brief.md 第 4 節輸出 v5 狀態；原有 RISK 硬閘門保持不變。

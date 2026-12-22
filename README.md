# Crypto Model — V4.2 與 V5 歷史量化模型封存

> **僅供研究與教育用途（Research & educational use only）｜非投資建議（NOT investment advice）｜預設模擬盤、無金鑰（PAPER ONLY / NO KEYS）**

本儲存庫收錄 **Crypto Model V4.2** 與 **Crypto Model V5** 的歷史量化模型規格與研究程式碼，作為封存與研究參考。
**V5.1（現行模型）依規保留，待後續 V6 驗證通過後再行評估是否公開**；本儲存庫不含 V5.1、V6 或任何現行交易桌／守護程序的程式與設定。

## English summary

This repository archives the specifications and research code of the historical quantitative models **Crypto Model V4.2** (nine-axis composite scoring with an EMA-smoothed paper-trading simulator) and **Crypto Model V5** (three-layer gate / regime / orthogonal-factor paper engine, specification only — see note below).
**V5.1 is intentionally withheld** pending validation of V6. Research and educational use only; **not investment advice**; everything defaults to **PAPER ONLY / NO KEYS** — no private keys, wallets, API credentials, live execution code, runtime state or trade history are included.

---

## 免責聲明（RISK 必要聲明）

1. **僅供研究與教育用途**：本儲存庫內容為歷史模型規格與離線研究程式，不構成任何形式的交易系統或服務。
2. **非投資建議**：任何輸出、分數、回測或模擬結果均不構成投資、財務或交易建議；加密資產價格波動劇烈，使用者須自行承擔一切風險。
3. **預設 PAPER ONLY / NO KEYS**：所有程式預設僅作紙上模擬；本儲存庫不包含、也不需要任何私鑰、助記詞、錢包、API 金鑰或 RPC 憑證，請勿將任何金鑰放入本儲存庫。
4. 歷史績效不代表未來結果。V4.2 評估報告本身即記錄其複合分方向命中率約等於隨機、且成本侵蝕明顯。

## 版本邊界與重要說明

| 版本 | 收錄內容 | 說明 |
|---|---|---|
| V4.2 | 規格、紙盤模擬引擎、評估報告、評估腳本 | 完整收錄可公開之規格與研究程式 |
| V5（v5.0） | **僅規格書** `v5/v5-spec.md` | V5.1 當時是**直接在 V5 的程式檔上原地修改**，且沒有留下任何 V5.0 程式碼封存或版本紀錄；磁碟上最早的 V5 程式備份已是 V5.1。因此無法在不混入 V5.1 邏輯的前提下，乾淨拆出 V5.0 的實作程式，本儲存庫僅收錄 V5 規格書。 |
| V5.1 | 不收錄 | 依規保留 |
| V6 | 不收錄 | 研究中 |

## 目錄結構

```
.
├── LICENSE                      # MIT License
├── README.md
├── .gitignore
├── v4.2/
│   ├── model-v4.md              # V4 → V4.1 → V4.2 模型規格（九軸權重、平滑、死區、確認、獲利保護等）
│   ├── paper-trading.mjs        # V4.2 紙盤模擬引擎（三組門檻 ±0.3 / ±0.4 / ±0.6，純模擬）
│   ├── v4.2-eval-report.md      # V4.2 量化評估報告（預測力、成本、失效模式）
│   └── eval/                    # V4.2 評估用研究腳本（Python 3，僅標準庫）
│       ├── cbrecon.py  evaldata.py  final.py  fit.py
│       └── recon.py  score.py  stats.py  stats2.py
└── v5/
    └── v5-spec.md               # V5 規格書（三層引擎、硬閘門、出場規則、紙盤畢業門檻）
```

## 架構摘要

### V4.2
- 九軸加權複合分：趨勢線 4、動量 12、均值回歸 12、情緒 8、大戶淨流向 16、流動性 8、交易量 14、技術分析 16、KOL 10（總和 100）；缺資料的軸排除後等比例重分配。
- 決策：複合分以 EMA(α=0.5) 平滑，0.15 死區，連續兩次確認才改變訊號；停損與獲利保護不受死區與確認限制。
- `paper-trading.mjs` 以三組門檻（±0.3 / ±0.4 / ±0.6）平行模擬，每筆 5 USDC，並計入 Gas、滑價與池衝擊成本。

### V5
- 第一層硬閘門（fail-closed）：資料連續性、報價新鮮度、資料潔淨、流動性衝擊、雙源價差、成本閘門（預期報酬 ≥ 2.0 × 來回成本）、倉位與資金防磨損。
- 第二層三態體制：HIGH_VOL / TREND / RANGE。
- 第三層正交因子：均值回歸與動量依體制組合，估算預期報酬並與成本比較。
- 1 分鐘出場監控：硬停損、停利、移動停損、最短持有、時間出場。
- 紙盤畢業門檻：需滿足全部條件並經風控簽核，畢業亦不代表實盤。

## 離線執行方式（佔位設定）

需求：Node.js ≥ 18（V4.2 紙盤引擎）、Python ≥ 3.9（評估腳本）。不需要安裝任何第三方套件，也不需要網路或金鑰。

歷史輸入資料（評分紀錄、監控狀態、K 線快照、紙盤狀態）**未收錄**於本儲存庫，請以自備或公開資料取代，放入 `data/`（已被 `.gitignore` 排除）。

### V4.2 紙盤模擬（dry-run，不寫入任何狀態）

```bash
cd v4.2
# 準備輸入：v4.2/token-analysis.md（九軸評分紀錄）、v4.2/monitor-state.json（價格與池衝擊歷史）
node paper-trading.mjs --dry-run
# 指定獨立的模擬狀態檔
node paper-trading.mjs --dry-run --state ./data/paper-state.example.json
```

### V4.2 評估腳本

```bash
cd v4.2/eval
mkdir -p data
# 將自備的九軸評分紀錄放到 data/token-analysis.md，或用環境變數指定
export TOKEN_ANALYSIS_MD=data/token-analysis.md
export MONITOR_STATE_JSON=data/monitor-state.json
# Coinbase 公開 K 線快照（cb5m_<SYM>.json / cb1h_<SYM>.json）放在同一目錄
python3 score.py        # 驗證複合分計算與紀錄一致
python3 evaldata.py     # 產生 samples.json
python3 stats.py        # 命中率與相關性統計
python3 stats2.py       # 固定 1h/2h/4h 前瞻與 EMA 統計
```

以上腳本為當時評估所用的研究腳本，原樣保留（僅將本機絕對路徑改為可由環境變數覆寫的相對路徑）。

### V5

僅提供規格書，無隨附可執行程式（原因見「版本邊界與重要說明」）。

## 去敏說明

- 僅以白名單複製檔案；未收錄任何憑證、錢包、金鑰、執行期狀態、日誌、交易紀錄或資料庫。
- 文件中的本機絕對路徑已改寫為一般性描述；評估腳本中的本機絕對路徑已改為相對路徑。
- 本儲存庫不含任何錢包或合約地址。

## 授權

[MIT License](LICENSE)

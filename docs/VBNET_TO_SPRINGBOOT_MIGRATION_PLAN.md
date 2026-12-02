# VB.NET → Java Spring Boot 程式移轉：Agno Workflow 規劃方針

> **給誰看**：負責在公司內部 Agno 環境實作的工程師或內部 Coding Agent。
> **文件性質**：這是設計方針與規格，不是可直接執行的程式。所有 Agno API 都已在 `agno==3.2.1` 驗證過，請搭配 [AGNO_AGENTOS_GUIDE.md](AGNO_AGENTOS_GUIDE.md) 一起看。
> **參考實作**：本 repo 的 [`src/agno_demo/workflows.py`](../src/agno_demo/workflows.py)（`Step` + `Loop` 測試閘門）與 [`src/agno_demo/tools/opencode_runner.py`](../src/agno_demo/tools/opencode_runner.py)。

---

## 0. 目標與 PoC 範圍

**目標**：在 AgentOS 上建立一條可以用 API 觸發、可追蹤、可審核的確定性 `Workflow`，把舊 VB.NET repo 裡**單一模組**移轉到新的 Spring Boot repo，並且每個階段都要有可量測的品質閘門（Quality Gate）。

**PoC 建議範圍（重要）**：
- **只挑 1 個垂直切片（vertical slice）**：例如「訂單查詢 + 計價規則」這種 1–3 個 VB class 加上對應 SQL 的模組。不要第一輪就整個 repo 一起跑。
- **優先挑「已經人工移轉完成」的模組來跑**（見 §6 Benchmark）。這樣 AI 的產出就有標準答案可以比對，老闆最在意的「到底準不準」可以直接用數字回答。

**PoC 成功標準（可以給老闆的指標）**：

| 指標 | 目標值（建議） |
| :--- | :--- |
| Business Rule 抽取召回率（對照人工/SA 清單） | ≥ 90% |
| 移轉後 Java 編譯 + 單元測試通過 | 100% |
| Characterization Test（行為等價測試）通過率 | ≥ 95% |
| 每條 BR 都能追溯到 Java 程式碼位置 + 測試案例 | 100% |
| 人工審查需要修改的比例（diff 行數） | 記錄即可，作為後續改善基準 |
| 單模組端到端耗時 / Token 成本 | 記錄即可 |

---

## 1. 設計原則（實作前一定要先理解）

1. **用 `Workflow`，不要用 `Team`**：1 對 1 移轉步驟固定，要的是可重現、可稽核，所以骨架用確定性的 `Workflow`。只有在單一步驟內部（例如抽 BR）才讓 LLM 自由發揮。
2. **每一步的產出都要落地成檔案（Artifact），不要只存在 LLM context 裡**：每個 Step 把結果寫成 JSON 或 Markdown 放在 run 工作區（§3），下一步讀檔。好處：
   - 可以從任一步重跑（resume），不需要從頭再燒一次 Token。
   - 人工審查看的是檔案，不是對話紀錄。
   - Artifact 可以 commit 到 target repo 的 `docs/migration/`，留下稽核軌跡。
3. **閘門分兩種，優先用「確定性檢查」**：
   - **確定性閘門**（純 Python executor，不花 Token）：編譯、測試、覆蓋率、靜態分析、JSON schema 驗證、追溯矩陣完整性。
   - **LLM 評審閘門**（Agent-as-Judge）：只用在「沒辦法用程式判斷」的地方，例如 BR 描述是否清楚、設計是否符合規範。評分要有明確的 rubric 和門檻。
4. **人工卡點只放在高價值的地方**：BR 確認、設計確認、最終 PR 這 3 個點用 `HumanReview`，其他步驟全自動。
5. **OpenCode 只負責「寫程式」**：clone repo、跑測試、算分數、開 PR 全部由 Workflow 的 Python Step 負責，不要叫 OpenCode 自己判斷有沒有過關。
6. **一次只處理一個 unit**：實作階段用 `Loop` 以 class / 功能為單位逐一處理，避免一次塞整個模組造成 context 爆掉。

---

## 2. 輸入（觸發 API 的 payload）

透過 `POST /workflows/vbnet-to-springboot-migration/runs` 觸發，`message` 帶 JSON 字串（或使用 `Workflow(input_schema=...)` 定義 Pydantic schema）：

```json
{
  "migration_id": "MIG-2026-001",
  "module": "order-pricing",
  "legacy_repo": {"url": "https://<azure-devops>/_git/legacy-vb", "ref": "main", "paths": ["src/Order/", "src/Pricing/"]},
  "target_repo": {"url": "https://<azure-devops>/_git/new-springboot", "base_branch": "develop"},
  "sa_docs": ["docs/SA/訂單模組SA.docx", "docs/SA/計價規則.xlsx"],
  "standards": ["skills/java-coding-standard/SKILL.md"],
  "benchmark_ref": {"enabled": true, "human_migrated_path": "src/main/java/com/xxx/order/"},
  "azure_pbi_id": 1234
}
```

---

## 3. 每次執行的工作區結構（Step 0 建立）

```text
/work/migrations/<migration_id>/<run_id>/
├── legacy/                 # git clone 舊 VB.NET repo（唯讀參考）
├── target/                 # git clone 新 Spring Boot repo，開 feature/mig-<module> 分支
├── docs/                   # SA 文件轉成 Markdown 之後的版本
└── artifacts/              # 每一步的產出（之後 commit 到 target/docs/migration/<module>/）
    ├── 01_inventory.json
    ├── 02_doc_map.json
    ├── 03_business_rules.json
    ├── 04_characterization_tests.md
    ├── 05_design.md
    ├── 05_type_mapping.json
    ├── 06_impl_log.json
    ├── 07_traceability_matrix.csv
    ├── 07_review_report.md
    └── 08_scorecard.json
```

> 同一時間有多個 run 的話，每個 run 都要有自己的目錄（或獨立的容器 sandbox），**不能共用 working tree**。

---

## 4. Workflow 階段設計（SDLC 對應）

```mermaid
flowchart TD
    S0["0. Prepare Workspace (python)"] --> S1["1. Inventory & Dependency (python + agent)"]
    S1 --> S2["2. SA Doc Ingestion & Mapping (agent)"]
    S2 --> S3["3. Business Rule Extraction (Parallel: code / doc -> reconcile)"]
    S3 --> H1{{"HumanReview: SA confirms BR"}}
    H1 --> S4["4. Characterization Test Spec (agent)"]
    S4 --> S5["5. Target Design + Type Mapping (agent)"]
    S5 --> H2{{"HumanReview: Architect confirms design"}}
    H2 --> S6["6. Implement Loop per unit (OpenCode + build/test gate)"]
    S6 --> S7["7. Verify (Parallel reviewers + traceability + benchmark)"]
    S7 --> H3{{"HumanReview: Final approval"}}
    H3 --> S8["8. Commit, PR, Report, Update Azure DevOps (python)"]
```

下面每個階段都列出：**做什麼 / 執行者 / 產出 / 品質閘門（Benchmark）/ 閘門沒過怎麼辦**。

### Step 0 — Prepare Workspace（純 Python）
- **做什麼**：建立 run 目錄；clone 兩個 repo；在 target 開分支；把 SA 文件（docx/xlsx/pdf）轉成 Markdown；確認工具鏈（`java -version`、`mvn -v`；如果舊系統可以執行，也確認 `dotnet`/`msbuild`）。
- **產出**：工作區、`run_context.json`（commit SHA、文件 checksum、工具版本）。
- **閘門**：repo 都 clone 成功、指定路徑存在、Maven 可以 build 現有 target repo（baseline 必須是綠的）。
- **沒過**：`StepOutput(success=False, stop=True)` 直接終止，並回報原因。

### Step 1 — Inventory & Dependency Analysis（Python 解析 + Agent 補充）
- **做什麼**：
  - Python：列出範圍內的 `.vb`、`.vbproj`、`.config`、`.sql`、`.resx`、Forms，統計行數，用 regex 或 Roslyn 抓 class/method/SQL 呼叫/外部相依（COM、第三方 DLL、Stored Procedure）。
  - Agent：替每個檔案分類（UI / Business / Data Access / Utility / Dead code），並建議移轉順序（先 utility 與 model，再 service，最後 controller）。
- **產出**：`01_inventory.json`（檔案清單、分類、相依圖、移轉順序、外部相依清單）。
- **閘門（確定性）**：範圍內檔案 **100% 都有分類**；相依圖沒有遺漏的節點；外部相依都標出「Java 對應方案」或「待決定」。
- **沒過**：重試一次，還是不行就 `on_error=pause` 轉人工處理。

### Step 2 — SA 文件解析與對照（Agent，可選用 Knowledge/RAG）
- **做什麼**：把 SA 文件章節對應到 inventory 中的模組或 method；找出「文件有寫但程式沒有」以及「程式有做但文件沒寫」的落差。
- **產出**：`02_doc_map.json`（章節 ↔ 程式位置）、`gaps` 清單。
- **閘門**：每個 Business/Data Access 類別至少對應到 1 個文件章節，或明確標示「無文件」。
- **補充**：SA 文件很大的話，建議放進 Agno `Knowledge`（向量化）讓 Agent 用檢索的方式查，不要整份塞進 prompt。

### Step 3 — Business Rule 抽取（核心步驟，用 `Parallel`）
- **做什麼**：兩條線平行抽取，最後交叉比對：
  1. **Code-based Extractor Agent**：從 VB 程式碼抽出規則（條件判斷、計算公式、驗證、狀態轉換、例外處理、SQL 裡的 WHERE/CASE 邏輯）。
  2. **Doc-based Extractor Agent**：從 SA 文件抽出規則。
  3. **Reconciler Agent**：合併兩邊的結果，標示 `CONFIRMED`（兩邊一致）、`CODE_ONLY`、`DOC_ONLY`、`CONFLICT`。
- **BR 格式（強制使用 `output_schema` 的 Pydantic model）**：
  ```json
  {
    "id": "BR-PRICING-007",
    "title": "VIP 客戶滿 1000 打 9 折",
    "type": "calculation | validation | state_transition | authorization | data_rule",
    "description": "...",
    "given_when_then": "Given 客戶等級=VIP And 金額>=1000 When 計價 Then 折扣=10%",
    "source_code_refs": [{"file": "src/Pricing/PriceCalc.vb", "lines": "120-145"}],
    "source_doc_refs": [{"doc": "計價規則.xlsx", "section": "3.2"}],
    "status": "CONFIRMED | CODE_ONLY | DOC_ONLY | CONFLICT",
    "risk": "high | medium | low"
  }
  ```
- **產出**：`03_business_rules.json`
- **閘門**：
  - 確定性：每條 BR 都**必須有 `source_code_refs`**（不能是幻想出來的）；檢查引用的行號真的存在，而且那幾行包含相關關鍵字。
  - 確定性：inventory 中每個 business method 至少對應到 1 條 BR（覆蓋率）。
  - LLM 評審：描述清楚、可測試（rubric 評分 ≥ 7/10）。
  - Benchmark：如果已經有人工整理的 BR 清單，計算 **Recall / Precision**。
- **人工卡點 `H1`**：SA 或領域專家確認 `CONFLICT` 與 `DOC_ONLY` 的處理方式（以程式為準、以文件為準、或廢棄）。使用 `HumanReview(requires_user_input=True, user_input_schema=[...])` 收集決策。

### Step 4 — Characterization Test 規格（行為等價測試，**最容易被忽略、但最重要**）
- **做什麼**：替每條 BR 產生具體的測試案例（輸入 → 預期輸出），包含邊界值。這份規格是判斷「移轉後行為不變」的唯一依據。
  - 如果舊系統**可以執行**：寫一個小的 VB/.NET test harness（或直接呼叫舊 API/DB），把真實輸出錄下來當作 **Golden Master**。這是最強的驗證方式。
  - 如果舊系統**不能執行**：由 Agent 根據 BR 和程式碼推導預期值，**高風險 BR 一定要人工確認預期值**。
- **產出**：`04_characterization_tests.md` + `golden/*.json`（測試資料）
- **閘門**：每條 `CONFIRMED` BR 至少 1 個正向案例和 1 個邊界或反向案例；`risk=high` 的 BR 至少 3 個案例。

### Step 5 — Target Design（Agent + 架構規範 Skill）
- **做什麼**：
  - 套件與分層設計（Controller / Service / Repository / DTO / Entity），符合公司 Spring Boot 規範（寫成 `SKILL.md`）。
  - **VB.NET → Java 型別與語意對照表**（`05_type_mapping.json`，見 §5 陷阱清單）。
  - 資料存取策略（JPA / MyBatis / JdbcTemplate；Stored Procedure 要保留還是改寫）、交易邊界、例外處理策略、API contract（OpenAPI）。
  - 每個 VB class/method → Java class/method 的對照（作為追溯矩陣的骨架）。
- **產出**：`05_design.md`（包含 ADR 決策紀錄）、`05_type_mapping.json`、`05_class_mapping.json`
- **閘門**：
  - 確定性：每個 inventory 中的 business method 都有對應的 Java 目標；每條 BR 都指派到某個 Java class。
  - LLM 評審：依照架構 checklist 評分（分層正確、沒有循環相依、命名規範、交易邊界清楚）。
- **人工卡點 `H2`**：架構師確認設計。核准之後，設計就固定下來，後續實作不可以偏離（偏離要回到這一步）。

### Step 6 — Implement（`Loop`，逐 unit 呼叫 OpenCode）
- **做什麼**：依照 `05_class_mapping.json` 的順序，每次處理一個 unit：
  1. Python Step 組 prompt：該 unit 的 VB 原始碼 + 相關 BR + 設計片段 + 型別對照表 + 測試規格 + 上一輪失敗訊息。
  2. 呼叫 `opencode run`（工作目錄設在 run 根目錄，讓 OpenCode **同時看得到 `legacy/` 和 `target/`**，但只能改 `target/`）。
  3. Python Step 執行確定性閘門（見下面）。
  4. 沒過就把錯誤餵回去，`Loop(max_iterations=3~5)`；還是失敗就記錄並標記為需要人工處理。
- **產出**：target repo 的程式碼與測試、`06_impl_log.json`（每個 unit 的迭代次數、失敗原因、耗時、Token）。
- **閘門（全部確定性，依序執行）**：

  | 檢查 | 工具 | 門檻 |
  | :--- | :--- | :--- |
  | 編譯 | `mvn -q compile` | 必須通過 |
  | 單元測試 + Characterization Test | `mvn test`（JUnit 5） | 100% 通過 |
  | 程式碼風格 | Checkstyle / Spotless | 0 violation |
  | 靜態分析 | SpotBugs / PMD | 0 high |
  | 覆蓋率 | JaCoCo | 新程式碼 line ≥ 80%、branch ≥ 70%（依公司標準） |
  | 架構規則 | ArchUnit（例如 controller 不可以直接呼叫 repository） | 0 violation |
  | 範圍控制 | `git diff --name-only` | 只能改 `target/` 指定的路徑 |
  | 資安 | Secret 掃描（gitleaks）、相依套件檢查 | 0 finding |

### Step 7 — Verify（`Parallel` 多角度審查 + 追溯 + Benchmark）
- **做什麼**：
  1. **追溯矩陣（確定性）**：產出 `07_traceability_matrix.csv`：`BR-ID ↔ VB 位置 ↔ Java 位置 ↔ 測試案例 ↔ 測試結果`。可以要求 OpenCode 在 Java 程式碼註解或測試名稱標上 `BR-xxx`，再用 grep 自動建立矩陣。
  2. **平行審查 Agents**：
     - **語意等價審查員**：逐條比對 VB 與 Java 的邏輯（特別注意 §5 的陷阱）。
     - **規範審查員**：公司 Java 規範、Spring Boot best practice。
     - **資安與維運審查員**：SQL injection、log 有沒有洩漏個資、timeout、交易處理。
  3. **Benchmark 比對**（如果該模組已經有人工移轉的版本）：
     - 對人工版本執行同一份 characterization test → 兩邊結果一致才算等價。
     - 比較 BR 覆蓋、程式碼複雜度、行數、測試數量。
  4. **差異測試（Differential Testing，選用）**：舊系統可以執行時，用同一批輸入同時打舊系統與新系統，比對輸出。
- **產出**：`07_review_report.md`、`07_traceability_matrix.csv`
- **閘門**：追溯矩陣 100% 完整；沒有 `CRITICAL` 或 `HIGH` 審查意見未處理；Benchmark 等價率 ≥ 95%。
- **沒過**：用 `Condition` 判斷，把問題清單帶回 Step 6 重修（設定上限，避免無限迴圈）。

### Step 8 — Deliver（純 Python）
- **做什麼**：把 `artifacts/` 複製到 `target/docs/migration/<module>/`；commit；push；建立 PR（PR 描述附上 scorecard 摘要與追溯矩陣連結）；回寫 Azure DevOps PBI comment 和狀態；清理工作區。
- **人工卡點 `H3`**：放在 push/PR 之前（`HumanReview(requires_confirmation=True)`）。
- **產出**：PR 連結、`08_scorecard.json`（見 §6）。

---

## 5. VB.NET → Java 必須明確處理的語意陷阱（放進 `05_type_mapping.json` 和審查 Skill）

這些是 AI 移轉最常出錯、而且**編譯會過、測試沒寫到就不會發現**的地方，請整理成 `skills/vbnet-java-semantics/SKILL.md`，讓 OpenCode 和語意等價審查員都載入：

| VB.NET 行為 | 陷阱 | Java 建議處理 |
| :--- | :--- | :--- |
| `Math.Round(x)` 預設是**銀行家捨入（ToEven）** | Java `Math.round` 是四捨五入 | `BigDecimal.setScale(n, RoundingMode.HALF_EVEN)`，或依照 BR 決定 |
| `CInt()` / `CLng()` 也是銀行家捨入 | Java `(int)` 是截斷 | 明確寫 rounding |
| `Decimal` 型別 | 用 `double` 會有精度誤差 | 金額一律用 `BigDecimal` |
| `\` 整數除法、`Mod` 對負數的處理 | 結果可能和 Java 不同 | 寫邊界測試 |
| `Nothing` 對值型別代表預設值（0、False、`Date.MinValue`） | 直接翻成 `null` 會造成 NPE 或邏輯錯誤 | 依照型別對應預設值或 `Optional` |
| `DBNull.Value`、`IsDBNull` | 和 `Nothing` 不同 | Repository 層統一處理 |
| `Option Compare Text` 字串比較不分大小寫 | Java `equals` 會區分大小寫 | 檢查模組設定，必要時用 `equalsIgnoreCase` |
| `Mid` / `InStr` 是 1-based；陣列 `Dim a(5)` 有 6 個元素 | off-by-one | 寫邊界測試 |
| `IIf()` 兩邊都會被求值 | 翻成三元運算子之後副作用會不同 | 確認原本有沒有依賴副作用 |
| `On Error Resume Next` / `On Error GoTo` | 錯誤會被吞掉 | 明確定義例外策略，**不可以默默吞例外** |
| `ByRef` 參數 | Java 只有 pass-by-value | 改成回傳物件或 holder |
| `Date` / `DateTime` 與時區、`Now` | 時區與格式差異 | `LocalDateTime` / `ZonedDateTime`，統一時區 |
| 字串編碼（Big5 / MS950） | 中文亂碼、長度計算不一致（byte vs char） | 確認 DB 與檔案編碼，資料欄位長度驗證用 byte 還是 char 要一致 |
| `DataSet` / `DataTable` / ADO.NET | 沒有直接對應 | DTO + Repository；確認排序與 null 處理 |
| Stored Procedure / 動態 SQL 字串拼接 | SQL injection、DB 方言 | 參數化查詢；決定 SP 要保留還是改寫 |
| `Module` / `Shared` 全域狀態 | 多執行緒下不安全 | Spring Bean（singleton 無狀態）或明確的 scope |
| Session / ViewState（WebForms） | 沒有對應 | 重新設計狀態管理 |

---

## 6. Benchmark 與評分（Scorecard）

### 6.1 黃金基準集（Golden Benchmark）——善用你們「已經人工移轉中」的優勢
- 挑 2–3 個**已經人工移轉並上線驗證**的模組當作 benchmark。
- 每次修改 prompt、Skill 或模型之後，就對 benchmark 重跑整條 Workflow，比較分數有沒有退步（等於 AI 移轉流程本身的回歸測試）。
- 這可以包成另一個 Workflow 或 AgentOS 排程（`scheduler`）定期執行。

### 6.2 `08_scorecard.json` 欄位建議

```json
{
  "migration_id": "MIG-2026-001",
  "module": "order-pricing",
  "versions": {"workflow": "1.0.0", "model": "gpt-x", "skills_commit": "abc123"},
  "phase_scores": {
    "inventory_coverage": 1.0,
    "br_extraction": {"count": 42, "confirmed": 35, "conflict": 3, "recall_vs_benchmark": 0.93},
    "test_spec_coverage": 1.0,
    "design_review_score": 8.5,
    "build": "PASS",
    "unit_tests": {"passed": 118, "failed": 0},
    "characterization_equivalence": 0.97,
    "coverage": {"line": 0.86, "branch": 0.74},
    "static_analysis_high": 0,
    "traceability_completeness": 1.0,
    "review_findings": {"critical": 0, "high": 0, "medium": 4}
  },
  "efficiency": {"wall_clock_min": 47, "llm_tokens": 1830000, "impl_loop_iterations_avg": 1.8, "human_review_minutes": 35},
  "human_edits_after_ai": {"files_changed": 3, "lines_changed": 41}
}
```

### 6.3 LLM 評審的實作方式
- 方式 A（推薦）：在 Workflow 裡用一個專門的 **Judge Agent**，搭配 `output_schema`（Pydantic：`score: int`、`passed: bool`、`issues: list`），再由 Python Step 依照門檻判斷是否通過。
- 方式 B：`agno==3.2.1` 有 `from agno.eval.agent_as_judge import AgentAsJudgeEval`（參數包括 `criteria`、`scoring_strategy="numeric"|"binary"`、`threshold`、`db`），可以拿來做離線 benchmark 評估，結果會存進 DB，在 AgentOS UI 查看。

---

## 7. 對應到 Agno 元件（實作骨架）

### 7.1 建議目錄結構（放在公司的 Agno 平台 repo 中）

```text
migration/
├── workflow.py              # 組裝 Workflow（只負責串接 Step）
├── steps/                   # 每個階段一個檔案，純 Python executor
│   ├── s0_prepare.py
│   ├── s1_inventory.py
│   ├── ...
│   └── s8_deliver.py
├── agents/                  # Extractor / Reconciler / Designer / Reviewers / Judge
├── schemas.py               # BR、Design、Scorecard 的 Pydantic model（output_schema 使用）
├── gates.py                 # 所有確定性閘門（compile、test、jacoco 解析、traceability 檢查）
├── tools/
│   ├── git_tools.py         # clone / branch / commit / PR（Azure DevOps）
│   ├── maven_tools.py       # 執行 mvn 並解析 surefire / jacoco / checkstyle 報告
│   ├── doc_tools.py         # docx / xlsx / pdf 轉 Markdown
│   └── opencode_tools.py    # 沿用本 demo 的 OpenCodeTools
└── skills/
    ├── vbnet-java-semantics/SKILL.md
    ├── java-coding-standard/SKILL.md
    └── br-extraction-guide/SKILL.md
```

### 7.2 Workflow 骨架（已驗證的 API，依此擴充）

```python
from agno.workflow import Workflow, Step, Loop, Parallel, Condition, HumanReview, StepInput, StepOutput

migration_workflow = Workflow(
    id="vbnet-to-springboot-migration",
    name="VB.NET to Spring Boot Migration",
    db=db,                                   # 正式環境用 PostgresDb，才能跨 Pod resume 與 HumanReview
    steps=[
        Step(name="s0-prepare", executor=prepare_workspace),
        Step(name="s1-inventory", executor=build_inventory),
        Step(name="s2-doc-map", agent=doc_mapper_agent),
        Parallel(
            Step(name="s3a-br-from-code", agent=code_br_extractor),
            Step(name="s3b-br-from-doc", agent=doc_br_extractor),
            name="s3-br-extract",
        ),
        Step(
            name="s3c-br-reconcile",
            agent=br_reconciler,
            human_review=HumanReview(
                requires_output_review=True,
                output_review_message="請 SA 確認 CONFLICT / DOC_ONLY 規則的處理方式",
                on_reject="retry",
            ),
        ),
        Step(name="s3d-br-gate", executor=gate_business_rules),     # 確定性閘門
        Step(name="s4-test-spec", agent=test_spec_agent),
        Step(
            name="s5-design",
            agent=designer_agent,
            human_review=HumanReview(requires_output_review=True, output_review_message="請架構師確認設計", on_reject="retry"),
        ),
        Loop(
            name="s6-implement",
            max_iterations=5,
            end_condition=all_units_done_and_green,                  # 讀 06_impl_log.json 判斷
            steps=[
                Step(name="s6a-pick-unit", executor=pick_next_unit),
                Step(name="s6b-opencode", executor=run_opencode_for_unit),
                Step(name="s6c-build-gate", executor=maven_quality_gate),
            ],
        ),
        Parallel(
            Step(name="s7a-equivalence-review", agent=equivalence_reviewer),
            Step(name="s7b-standard-review", agent=standard_reviewer),
            Step(name="s7c-security-review", agent=security_reviewer),
            Step(name="s7d-traceability", executor=build_traceability_matrix),
            Step(name="s7e-benchmark", executor=run_benchmark_compare),
            name="s7-verify",
        ),
        Condition(
            name="s7-gate",
            evaluator=verify_passed,                                  # 讀報告判斷
            steps=[Step(name="s8-deliver", executor=deliver,
                        human_review=HumanReview(requires_confirmation=True,
                                                 confirmation_message="確認建立 PR？"))],
            else_steps=[Step(name="s7-fail-report", executor=report_failure)],
        ),
    ],
)
```

**已驗證的 API 重點（`agno==3.2.1`）**：
- `Step(name, agent=|team=|executor=, max_retries=3, skip_on_failure=False, human_review=HumanReview(...))`
- `HumanReview(requires_confirmation, confirmation_message, requires_user_input, user_input_schema, requires_output_review, output_review_message, on_reject="skip|cancel|else|retry", on_error="fail|skip|pause", timeout, on_timeout)`
- `Loop(steps, max_iterations, end_condition=Callable[[List[StepOutput]], bool])`
- `Parallel(*steps, name=...)`、`Condition(steps, evaluator=Callable[[StepInput], bool], else_steps=[...])`
- `StepOutput(content=..., success=bool, error=str, stop=bool)`；`stop=True` 會終止整個 Workflow。
- `StepInput`：`.input`、`.previous_step_content`、`.get_step_content("step-name")`、`.get_step_output("step-name")`、`.additional_data`
- 註冊：`AgentOS(workflows=[migration_workflow], ...)`，就會自動有 `POST /workflows/vbnet-to-springboot-migration/runs` 以及 continue/cancel 等 API。

> **實作注意**：`HumanReview` 的暫停與恢復需要 DB 持久化；HTTP 觸發長流程時，請使用 AgentOS 的背景執行，並透過 run 狀態 API 輪詢，不要讓 client 一直等待同步回應。上線前請先用 `/docs` 確認 continue/resume 端點的實際參數。

---

## 8. 其他你可能沒想到、但建議納入的項目

1. **Golden Master / Characterization Test**（§4 Step 4）：沒有這一步，就無法證明「行為等價」，只能證明「編譯得過」。
2. **用已經人工移轉的模組當 Benchmark**（§6.1）：這是你們比其他公司更有利的地方，也是說服老闆最有力的數據。
3. **追溯矩陣（Traceability Matrix）**：稽核、驗收、以及往後維護都會需要；而且可以全自動產生。
4. **可重跑與斷點續跑**：每一步的產出都寫成檔案，失敗時從失敗的那一步重跑，不需要從頭燒 Token。
5. **版本化一切**：Workflow 版本、prompt / Skill 的 commit、模型名稱都寫進 scorecard，分數變化才找得到原因。
6. **Token / 成本預算與上限**：每個 Step 設定 timeout 與 `Loop` 上限；記錄 Token 用量，作為後續 ROI 計算。
7. **Context 切分策略**：大型 VB 檔案（幾千行的 Form）要先切成 method 層級再送進模型；不要整個 repo 丟給 LLM。
8. **資料與程式碼外洩控管**：確認 LLM endpoint 是公司內部或核准的服務；SA 文件與程式碼不能送到未核准的外部模型；log 不要記錄機敏資料。
9. **範圍防護**：OpenCode 只能改 `target/` 的指定路徑（用 `git diff` 檢查），也不能修改測試來「讓測試通過」（檢查 characterization test 檔案有沒有被改動）。
10. **失敗分類（Failure Taxonomy）**：記錄每次失敗屬於「BR 漏抽」、「語意陷阱」、「設計偏離」、「環境問題」哪一種，用來持續改善 Skill。
11. **非功能需求**：效能（舊系統 SQL 的執行計畫、N+1 查詢）、交易一致性、批次作業，在 Step 5 設計時就要列為檢查項目。
12. **UI 層另外處理**：WinForms / WebForms 的畫面移轉建議另外規劃（前端技術不同）；PoC 先聚焦在 Business + Data Access 層。
13. **可觀測性**：在 AgentOS 開啟 tracing，demo 時可以展示每一步花了多少時間、呼叫了哪些工具。
14. **Demo 腳本**：準備一個「刻意埋了銀行家捨入陷阱」的 BR，現場展示語意等價審查員抓到問題、Loop 自動修正的過程，最能打動人。

---

## 9. 給實作者的建議里程碑

| 里程碑 | 內容 | 驗收 |
| :--- | :--- | :--- |
| M1 | Step 0–1 + 工作區 + artifacts 機制 + AgentOS 註冊 | API 觸發後產出 `01_inventory.json` |
| M2 | Step 2–3（BR 抽取 + 閘門 + HumanReview） | 對 benchmark 模組 BR recall ≥ 80% |
| M3 | Step 4–5（測試規格 + 設計 + HumanReview） | 設計通過架構師審查 |
| M4 | Step 6 Implement Loop + Maven 品質閘門 | 單一 unit 全自動綠燈 |
| M5 | Step 7–8 Verify + Scorecard + PR | 端到端產出 PR 與 scorecard |
| M6 | Benchmark 回歸 + Demo 腳本 | 對 2–3 個已移轉模組產出比較報告 |

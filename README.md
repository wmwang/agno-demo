# Agno AgentOS AI SDLC Demo: Azure DevOps PBI x OpenCode x PR Review

這是一個可直接攜帶、在任何電腦（**Mac / Linux / Windows**，含**公司內網離線倉庫環境**）快速安裝與展示的 **Agno AgentOS** Demo Repository。

展示如何透過 **Agno** 與 **AgentOS** 打造完整的 **AI SDLC** 自動化服務：
1. **PBI-to-OpenCode Team（動態多 Agent 協作 + 團隊 Skill）**：從 Azure DevOps 抓取 PBI -> 派送 OpenCode 實作 -> 跑測試 -> 回寫進度。
2. **Deterministic PBI Delivery Workflow（確定性流程引擎）**：`Fetch PBI` -> `OpenCode + Pytest 重試迴圈 (Loop, max 3)` -> `回寫 PBI`，固定步驟不浪費 LLM Token。
3. **Multi-Agent PR Review Gate（平行審查閘門）**：同一個 PR Diff 同時交給 **Code Quality**、**Security Auditor**、**Ops/SRE Readiness** 三位專家平行審查並產出報告。

---

## 1. 專案結構

```text
agno-demo/
├── pyproject.toml                  # 套件管理 (agno[os], fastapi, pytest...)
├── .env.example                    # LLM Endpoint / Azure DevOps / OpenCode / Telemetry 設定範本
├── demo_cli.py                     # CLI 展示腳本（支援 --list / --dry-run / full team）
├── skills/
│   └── pbi-delivery-sop/SKILL.md   # 團隊標準作業規範 Skill（由 Agno Skills 載入）
├── scripts/
│   ├── setup.sh                    # Mac / Linux 安裝腳本（支援 --pip / --with-opencode）
│   └── setup.ps1                   # Windows PowerShell 安裝腳本（支援 -UsePip / -WithOpenCode）
├── src/agno_demo/
│   ├── config.py                   # 支援 OpenAI / Azure OpenAI / 自訂 OPENAI_BASE_URL / Anthropic / Gemini
│   ├── agents.py                   # PBI Analyst, OpenCode Engineer, Delivery Team, PR Review Team
│   ├── workflows.py                # 確定性 PBI Delivery Workflow (Step + Loop)
│   ├── app.py                      # Agno AgentOS FastAPI 伺服器入口 (:7777)
│   └── tools/
│       ├── azure_devops.py         # Azure DevOps REST API v7.1 + Mock PBI Toolkit
│       ├── opencode_runner.py      # OpenCode CLI (opencode run) + Pytest 驗證 Toolkit
│       └── pr_review.py            # PR Diff 與審查回覆 Toolkit (含範例 PR #42, #43)
├── sample_workspace/               # 給 OpenCode 實作修改用的範例目標專案
└── tests/
    └── test_demo.py                # 工具、Workflow 與 AgentOS FastAPI 端點測試
```

---

## 2. 快速安裝（支援公司內網 / 無外網環境）

### Mac / Linux
```bash
git clone https://github.com/wmwang/agno-demo.git
cd agno-demo

# 有 uv 且可連 PyPI/鏡像：
./scripts/setup.sh

# 公司內網（使用本機已設定好的 pip 內部倉庫，不連外網）：
./scripts/setup.sh --pip
```

### Windows (PowerShell)
```powershell
git clone https://github.com/wmwang/agno-demo.git
cd agno-demo

# 有 uv：
.\scripts\setup.ps1

# 公司內網（使用本機已設定好的 pip 內部倉庫，不連外網）：
.\scripts\setup.ps1 -UsePip
```

> 若要同時透過內部 npm 倉庫安裝 OpenCode CLI，可加上 `--with-opencode`（Mac/Linux）或 `-WithOpenCode`（Windows）。

---

## 3. 驗證與 Demo 展示

### Step 1: 跑測試與無 LLM Key 的 Dry-Run
```bash
# Mac / Linux
OPENAI_API_KEY=sk-test .venv/bin/pytest -v
.venv/bin/python demo_cli.py --pbi 101 --dry-run

# Windows PowerShell
$env:OPENAI_API_KEY="sk-test"; .\.venv\Scripts\pytest.exe -v
.\.venv\Scripts\python.exe demo_cli.py --pbi 101 --dry-run
```

### Step 2: 設定 `.env` 中的 LLM Endpoint（內網可用）
編輯 `.env`（可選 OpenAI、Azure OpenAI 或任何內網 OpenAI-compatible Gateway）：
```env
MODEL_PROVIDER=openai
MODEL_ID=gpt-4o-mini
OPENAI_API_KEY=你的key
# 內網 LLM Gateway / Ollama / vLLM：
# OPENAI_BASE_URL=http://your-internal-llm-gateway/v1

AGNO_TELEMETRY=false
```

### Step 3: 啟動 AgentOS 服務
```bash
# Mac / Linux
.venv/bin/python -m agno_demo.app

# Windows
.\.venv\Scripts\python.exe -m agno_demo.app
```

啟動後可直接使用：
- **本地 Swagger UI（內網離線可用）**：`http://localhost:7777/docs`
- **完整 OpenAPI Spec**：`http://localhost:7777/openapi.json`
- **Agno Control Plane（需外網時）**：打開 `https://os.agno.com` -> Add Local OS -> `http://localhost:7777`

---

## 4. 三大展示場景（可在 `/docs` 或 UI 直接觸發）

| 場景 | AgentOS ID | 展示重點 |
| :--- | :--- | :--- |
| **1. PBI 自動實作團隊** | `teams/pbi-opencode-team` | 輸入 *"請處理 PBI #101"* -> 載入 `pbi-delivery-sop` Skill -> 抓 PBI -> 派送 OpenCode -> 跑 pytest -> 回寫 PBI 留言 |
| **2. 確定性 PBI Workflow** | `workflows/pbi-delivery-workflow` | 輸入 `"101"` -> 確定性 `Step` + `Loop`（測試失敗自動重試最多 3 次）-> 回寫 PBI |
| **3. Multi-Agent PR Review** | `teams/pr-review-team` | 輸入 *"請審查 PR #42"* -> Code Quality、Security Auditor（會抓出硬編碼密鑰）、Ops Reviewer（會抓出漏設 Timeout）平行審查並彙整報告 |

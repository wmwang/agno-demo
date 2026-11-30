# Agno AgentOS Demo: Azure DevOps PBI x OpenCode

這是一個可直接攜帶、在任何電腦上快速安裝與展示的 **Agno AgentOS** Demo Repository。
展示如何透過 **Agno** 建立多 Agent 協作團隊，並使用 **AgentOS** 將其封裝為標準 FastAPI 服務與 Control Plane，完成：

> **從 Azure DevOps 抓取 PBI 工單 -> 分析需求與驗收條件 -> 派送給 OpenCode 實作並跑測試 -> 回寫進度到 Azure DevOps**

---

## 1. Agno 與 AgentOS 核心概念

很多團隊剛接觸 Agno 時會混淆 **Agno SDK** 與 **AgentOS**，可以這樣理解：

| 層級 | 角色 | 在本 Demo 中的對應 |
| :--- | :--- | :--- |
| **Agno SDK** | 定義 Agent、Team、Tools、Memory 與 DB | `src/agno_demo/agents.py`、`src/agno_demo/tools/` |
| **AgentOS Runtime** | 把 Agents / Teams 自動封裝成 FastAPI REST API + Session 持久化 + Tracing | `src/agno_demo/app.py`（預設跑在 `http://localhost:7777`） |
| **AgentOS Control Plane** | 官方 Web UI（`https://os.agno.com`），連線到本地或雲端 AgentOS 進行對話、除錯、看 Session 與 Trace | 連線到 `http://localhost:7777` 即可即時操作 |

### 架構流程圖

```mermaid
flowchart LR
    U["User / AgentOS UI (os.agno.com)"] --> OS["AgentOS FastAPI Server (:7777)"]
    OS --> Team["PBI-to-OpenCode Delivery Team"]
    Team --> A1["Agent 1: Azure DevOps PBI Analyst"]
    Team --> A2["Agent 2: OpenCode Implementation Engineer"]
    A1 <--> ADO["Azure DevOps REST API / Mock PBI"]
    A2 <--> OC["OpenCode CLI (opencode run) / Mock"]
    OC <--> WS["Target Workspace (sample_workspace/)"]
```

---

## 2. 三分鐘快速安裝與啟動（任何電腦通用）

### 前置需求
- Python 3.11+（建議使用 [`uv`](https://docs.astral.sh/uv/)，一鍵管理環境與套件）
- （選用）LLM API Key：`OPENAI_API_KEY`、`ANTHROPIC_API_KEY` 或 `GOOGLE_API_KEY`
- （選用）真實連線才需要：Azure DevOps PAT 與 [`opencode`](https://opencode.ai) CLI

### Step 1: Clone 並安裝相依套件

```bash
git clone https://github.com/wmwang/agno-demo.git
cd agno-demo

# Mac / Linux 一鍵安裝：
./scripts/setup.sh

# 或手動使用 uv（Windows / Mac / Linux 皆可）：
uv sync --extra providers --extra dev
cp .env.example .env
```

### Step 2: 驗證環境（不需任何 API Key 即可跑通）

```bash
# 1. 執行單元與 AgentOS API 測試
OPENAI_API_KEY=sk-test uv run pytest -v

# 2. 執行無 LLM Key 的端到端流程 Dry-Run（使用內建 Mock PBI 與 Mock OpenCode）
uv run python demo_cli.py --list
uv run python demo_cli.py --pbi 101 --dry-run
```

---

## 3. Demo 展示方式

### 方式 A：啟動 AgentOS Server + 連接 `os.agno.com` Control Plane（最推薦團隊 Demo）

1. 在 `.env` 中填入任一 LLM API Key（例如 `OPENAI_API_KEY=sk-...`，或切換 `MODEL_PROVIDER=anthropic` / `google`）。
2. 啟動 AgentOS：
   ```bash
   uv run python -m agno_demo.app
   ```
3. 啟動後可打開以下端點：
   - Swagger API 文件：`http://localhost:7777/docs`
   - 系統健康檢查：`http://localhost:7777/health`
   - 已註冊的 Agents / Teams 設定：`http://localhost:7777/config`
4. **連接 Web Control Plane**：
   - 開啟 [https://os.agno.com](https://os.agno.com) 並登入
   - 點擊 **Add new OS** -> 選擇 **Local** -> 輸入 `http://localhost:7777`
   - 即可在瀏覽器中直接對 **PBI-to-OpenCode Delivery Team** 下達指令，例如：
     > *"請幫我查看目前有哪些 PBI，並挑出 PBI #101 交給 OpenCode 實作與驗證測試。"*

### 方式 B：命令列直接執行 Agno Team

```bash
uv run python demo_cli.py --pbi 101
```

---

## 4. 切換 Mock 模式 vs 真實 Azure DevOps + OpenCode

本專案透過 `.env` 中的 `DEMO_MODE` 控制運作模式（預設為 `auto`）：

| `DEMO_MODE` | Azure DevOps 行為 | OpenCode 行為 | 適用情境 |
| :--- | :--- | :--- | :--- |
| `auto`（預設） | 有設定 `AZURE_DEVOPS_PAT` 就打真實 API，否則用 Mock PBI (`101`, `102`, `103`) | 本機找得到 `opencode` 就真跑 `opencode run`，否則模擬執行 | 本機開發 / 漸進式串接 |
| `mock` | 永遠使用內建 Mock PBI | 永遠模擬 OpenCode 執行 | 簡報 / 上台 Demo（保證不翻車） |
| `live` | 強制要求真實 Azure DevOps 連線 | 強制要求本機已安裝 `opencode` CLI | 真實整合驗證 |

### 串接真實 Azure DevOps 與 OpenCode 設定範例

在 `.env` 中填入：

```env
DEMO_MODE=live
AZURE_DEVOPS_ORG=你的組織名稱
AZURE_DEVOPS_PROJECT=你的專案名稱
AZURE_DEVOPS_PAT=你的_Personal_Access_Token

OPENCODE_WORKSPACE=./sample_workspace
# 若要指定 OpenCode 使用的模型：
# OPENCODE_MODEL=anthropic/claude-sonnet-4-5
```

---

## 5. 專案結構

```text
agno-demo/
├── pyproject.toml                  # 套件與 uv 相依管理 (agno[os], fastapi, pytest...)
├── .env.example                    # 環境變數範本
├── demo_cli.py                     # CLI 展示腳本（支援 --list / --dry-run / full team）
├── scripts/setup.sh                # 一鍵安裝腳本
├── src/agno_demo/
│   ├── config.py                   # 環境設定與 Multi-Provider Model Factory
│   ├── agents.py                   # PBI Analyst, OpenCode Engineer 與 Delivery Team
│   ├── app.py                      # Agno AgentOS FastAPI 伺服器入口
│   └── tools/
│       ├── azure_devops.py         # Azure DevOps REST API v7.1 + Mock PBI Toolkit
│       └── opencode_runner.py      # OpenCode CLI (opencode run) + Pytest 驗證 Toolkit
├── sample_workspace/               # 給 OpenCode 實作修改用的範例目標專案
│   ├── app.py
│   └── tests/test_app.py
└── tests/
    └── test_demo.py                # 工具與 AgentOS FastAPI 端點測試
```

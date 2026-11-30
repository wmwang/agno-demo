# Agno & AgentOS 離線開發參考手冊（給工程師與內部 AI Agent 閱讀）

> 本文件彙整了 **Agno (`agno==3.2.1`)**、**AgentOS** 與 **OpenCode CLI** 的已驗證 API 寫法、架構觀念與企業內網注意事項，讓無法連外網的工程師與內部 AI Agent 能直接對照開發，不需猜測或查詢舊版文件。

---

## 1. 重要提醒：正確的套件與 Import 路徑（`agno==3.2.1`）

Agno 前身為 `phidata`，網路上很多舊範例會寫 `from phi.agent import Agent`，**在本專案中全部無效**。請一律使用 `agno`：

```python
# 核心元件
from agno.agent import Agent
from agno.team import Team
from agno.team.team import TeamMode          # coordinate | route | broadcast | tasks
from agno.os import AgentOS
from agno.tools import Toolkit
from agno.skills import Skills, LocalSkills

# 確定性 Workflow 元件
from agno.workflow import (
    Workflow,
    Step,
    Steps,
    Loop,
    Parallel,
    Condition,
    Router,
    HumanReview,
    StepInput,
    StepOutput,
)

# 資料庫（Agno 會自動建表）
from agno.db.sqlite import SqliteDb          # 單機 PoC / 本機檔案
# from agno.db.postgres import PostgresDb    # 正式環境 K8s 多 Pod 建議

# 模型（支援內網 Gateway 與 Azure OpenAI）
from agno.models.openai import OpenAIChat    # 支援 base_url= 指向內網 vLLM/LiteLLM/Ollama
from agno.models.azure import AzureOpenAI    # 支援 azure_endpoint=, azure_deployment=, api_version=
from agno.models.anthropic import Claude
from agno.models.google import Gemini
```

---

## 2. Agno 三層架構對照

| 層級 | 作用 | 本專案對應檔案 |
| :--- | :--- | :--- |
| **Agno SDK** | 定義 Agent、Team、Workflow、Tools、Skills、Memory | `src/agno_demo/agents.py`、`workflows.py`、`tools/`、`skills/` |
| **AgentOS Runtime** | 將上述元件自動封裝為標準 FastAPI REST API + 持久化 + Tracing | `src/agno_demo/app.py`（預設 `:7777`） |
| **Control Plane / API 消費端** | 觸發任務、查看狀態與歷史紀錄 | 本地 `/docs`（Swagger）、`/openapi.json`、或外網 `os.agno.com` |

---

## 3. AgentOS 自動生成的關鍵 API 端點

只要建立 `agent_os = AgentOS(agents=[...], teams=[...], workflows=[...], db=db)`，FastAPI 會自動提供超過 **100+ 支標準端點**：

- **系統檢查與規格**：
  - `GET /health`：健康檢查（K8s liveness/readiness probe）
  - `GET /info`：Runtime 資訊與元件數量
  - `GET /config`：列出已註冊的所有 `agents`、`teams`、`workflows`
  - `GET /docs`：互動式 Swagger UI（內網離線可用）
  - `GET /openapi.json`：完整 OpenAPI 3.x Spec
- **觸發與控制執行**：
  - `POST /agents/{agent_id}/runs`
  - `POST /teams/{team_id}/runs`
  - `POST /workflows/{workflow_id}/runs`
  - `POST /agents/{agent_id}/runs/{run_id}/cancel`
  - `POST /agents/{agent_id}/runs/{run_id}/continue` / `resume`（用於 `HumanReview` 暫停後恢復）
- **擴充自訂路由**：
  - 可傳入 `AgentOS(base_app=my_fastapi_app, ...)`，把公司既有的 Webhook / Auth Middleware 與 AgentOS 合併在同一個 FastAPI 服務。

---

## 4. Orchestration（編排）選擇指南

1. **`Team`（LLM 動態調度）**：適合探索性任務或自然語言對話。
   - `TeamMode.coordinate`（預設）：Leader 拆解任務分派給成員並彙整。
   - `TeamMode.route`：根據輸入路由給最適合的單一成員。
   - `TeamMode.broadcast`：所有成員同時收到相同輸入。
   - 也可設定 `delegate_to_all_members=True` 讓 Leader 一次指派給所有專家（如 `pr-review-team`）。
2. **`Workflow`（確定性流程，企業 AI SDLC 首選）**：
   - `Step` 可傳入 `agent=`、`team=` 或純 Python 函式 `executor=`（不消耗 LLM token）。
   - 支援 `Loop`（測試失敗重試迴圈）、`Parallel`（平行）、`Condition`（條件分支）、`HumanReview`（人工審核暫停卡點）。

---

## 5. Skills（團隊規範）寫法與載入位置

1. **Agno 層（給 Agent / Team 遵守的流程規範）**：
   - 放在 `skills/<skill-name>/SKILL.md`（需包含 YAML frontmatter 的 `name` 與 `description`）。
   - 用 `Skills(loaders=[LocalSkills("./skills")])` 傳入 `Agent(..., skills=...)` 或 `Team(..., skills=...)`。
2. **OpenCode 層（給 OpenCode 寫程式遵守的規範）**：
   - 放在目標專案的 `.agents/skills/<skill-name>/SKILL.md`（或 `.opencode/skills/`），`opencode run` 會自動掃描載入。

---

## 6. OpenCode CLI Headless 常用指令參考

`OpenCodeTools`（`src/agno_demo/tools/opencode_runner.py`）透過 subprocess 呼叫 OpenCode：

- `opencode run "<prompt>"`：非互動式執行單次任務並輸出到 stdout（CI/自動化核心指令）。
- `opencode run -m <provider/model> "<prompt>"`：指定模型（對應 `.env` 的 `OPENCODE_MODEL`）。
- `opencode run -c "<prompt>"`：接續上一次 session 繼續實作。
- `opencode serve` / `opencode run --attach http://localhost:4096 "<prompt>"`：常駐後端避免重複啟動開銷。

---

## 7. 資料庫與企業內網離線 Checklist

- **資料庫**：
  - PoC / 單機：`SqliteDb(db_file="agno_demo.db")`（免安裝、免維運）或 `db=None`（純無狀態 API）。
  - 正式環境 / 多 Pod：`PostgresDb(db_url="postgresql+psycopg://...")`，Agno 會自動建立所需資料表；若需 RAG 知識庫，在同一台 Postgres 啟用 `pgvector` 即可。
- **無外網環境必備設定**：
  1. 安裝時使用 `./scripts/setup.sh --pip`（Mac/Linux）或 `.\scripts\setup.ps1 -UsePip`（Windows），走本機設定的內部 PyPI 倉庫。
  2. `.env` 設定 `AGNO_TELEMETRY=false`。
  3. `.env` 設定內網 LLM Endpoint（`OPENAI_BASE_URL` 或 `AZURE_OPENAI_ENDPOINT`）。
  4. 展示與測試改用本地 `http://localhost:7777/docs`（不要依賴公網 `os.agno.com`）。

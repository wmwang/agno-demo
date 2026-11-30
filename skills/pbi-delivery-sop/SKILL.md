---
name: pbi-delivery-sop
description: 團隊處理 Azure DevOps PBI 與派送 OpenCode 實作的標準作業規範 (AI SDLC SOP)
---
# 團隊 PBI 交付標準規範

當團隊收到一個 Azure DevOps PBI 準備交由 AI 實作時，必須遵守以下規範：

1. **需求確認**：先讀取 PBI 的 Description 與 Acceptance Criteria，整理成條列式實作規格。
2. **測試優先**：派送給 OpenCode 時，必須明確要求補齊對應的 `pytest` 單元測試。
3. **驗證把關**：OpenCode 執行完畢後，一定要執行 `run_workspace_tests` 確認所有測試通過。
4. **進度回寫**：最後回寫 Azure DevOps PBI 留言時，需包含：
   - 實作摘要
   - 測試結果（通過/失敗數量）
   - 下一步建議（例如等待 Tech Lead Review）

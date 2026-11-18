---
name: local-llm-hermes-integration
description: 整合 llama.cpp、Ollama 與 LM Studio 本地模型環境，包含模型存放目錄結構、啟動推論伺服器、解決 64K Context 限制及無縫銜接 Hermes Agent 的完整技能。
---

# Local LLM & Hermes Integration Guide

本 Skill 提供在 Windows 環境下，使用 **llama.cpp**、**Ollama**、**LM Studio** 本地模型推論架構，並使 **Hermes Agent** 能夠成功對接本機模型進行自動化委派的完整規格與作業流程。

---

## 1. 核心模型儲存位置與結構 (Model Storage Locations)

不同本地推論引擎在 Windows 上的模型儲存位置各有規範：

| 引擎 | 模型檔案存放位置 | 說明 |
|---|---|---|
| **LM Studio (GGUF 核心檔)** | `C:\Users\user\.lmstudio\models\` | 實際 `.gguf` 權重存放目錄（例如 `lmstudio-community\gemma-4-12B-it-QAT-GGUF\`） |
| **LM Studio (Hub 元數據)** | `C:\Users\user\.lmstudio\hub\models\` | 存放 `model.yaml`、`manifest.json` 等配置檔 |
| **Ollama** | `C:\Users\user\.ollama\models\blobs\` | 原始分塊二進位檔案 |
| **llama.cpp** | 直接讀取上述任意目錄中的 `.gguf` 檔案 | 建議直接引用 `C:\Users\user\.lmstudio\models\...\*.gguf`，無須重複複製節省硬碟空間 |

---

## 2. 三大本機引擎啟動與 API 端點規範

### 引擎 A：Ollama (最自動化、背景常駐)

- **安裝位置**：`C:\Users\user\AppData\Local\Programs\Ollama\ollama.exe`
- **啟動背景服務**：
  ```powershell
  Start-Process "C:\Users\user\AppData\Local\Programs\Ollama\ollama.exe" -ArgumentList "serve" -WindowStyle Hidden
  ```
- **下載模型**：
  ```powershell
  ollama pull qwen2.5-coder:7b
  ```
- **API 端點**：
  - 原生端點：`http://127.0.0.1:11434`
  - OpenAI 相容端點：`http://127.0.0.1:11434/v1`

---

### 引擎 B：llama.cpp (CUDA 加速、最精確控制 Context)

- **執行檔位置**：`C:\Users\user\AppData\Local\llama-cpp\llama-server.exe`
- **直接載入 LM Studio 已下載的模型**：
  ```powershell
  $model = "C:\Users\user\.lmstudio\models\lmstudio-community\gemma-4-12B-it-QAT-GGUF\gemma-4-12B-it-QAT-Q4_0.gguf"
  
  C:\Users\user\AppData\Local\llama-cpp\llama-server.exe `
    --model $model `
    --port 1234 `
    --ctx-size 65536 `
    --n-gpu-layers 99 `
    --host 127.0.0.1
  ```
- **OpenAI 相容端點**：`http://127.0.0.1:1234/v1`

---

### 引擎 C：LM Studio (圖形介面 & 內建 Server)

- **操作步驟**：
  1. 開啟 LM Studio 應用程式。
  2. 載入模型（例如 `Gemma 4 12B QAT` 或 `Qwen3.5 9B`）。
  3. 在設定中將 **Context Length 調整至 64K (65,536)** 以上。
  4. 切換至 **Developer** 頁籤，點選 **Start Server**（預設 Port `1234`）。
- **OpenAI 相容端點**：`http://127.0.0.1:1234/v1`

---

## 3. 銜接 Hermes Agent 的必備配置 (Hermes Configuration)

Hermes 對本機模型有兩項嚴格要求：
1. **Context Window 必須 $\ge$ 64,000 tokens**（否則會回報 `below the minimum 64,000 required by Hermes Agent`）。
2. **Reasoning Effort**：本機開源模型通常不支援雲端推理等級指令，需移除或使用預設值。

### 步驟：將 Hermes 指向本機伺服器

#### 銜接 Ollama：
```powershell
$env:PATH += ";C:\Users\user\AppData\Local\hermes\bin"

# 1. 設定模型提供者與名稱
hermes config set model.provider "ollama"
hermes config set model.default "qwen2.5-coder:7b"
hermes config set model.base_url "http://127.0.0.1:11434/v1"

# 2. 突破 64K 上下文限制
hermes config set model.context_length 65536
hermes config set model.ollama_num_ctx 65536
```

#### 銜接 llama-server 或 LM Studio：
```powershell
$env:PATH += ";C:\Users\user\AppData\Local\hermes\bin"

# 1. 設定提供者為自訂/LM Studio
hermes config set model.provider "custom"
hermes config set model.base_url "http://127.0.0.1:1234/v1"
hermes config set model.default "gemma-4-12b-it-qat"

# 2. 設定上下文長度
hermes config set model.context_length 65536
```

---

## 4. 委派測試與驗證流程 (Verification)

在專案目錄下執行單次非互動查詢測試：

```powershell
cd D:\Fanying\20261004
hermes chat -q "List the files in this folder and summarize in 3 lines"
```

- **驗證指標**：
  - 命令是否順利呼叫 `search_files` 或 `list_files` 等工具。
  - 是否輸出三行摘要且正常結束進程（無崩潰或卡死）。
- **切回雲端快速備援**：
  ```powershell
  hermes config set model.provider "gemini"
  hermes config set model.default "gemini-flash-lite-latest"
  hermes config set model.base_url "https://generativelanguage.googleapis.com/v1beta"
  hermes config unset model.api_mode
  ```

# Sentinel AI ⚡
> *"AI should fail gracefully, not catastrophically."*

Sentinel AI is a resilient, offline-first AI infrastructure system built for **Code Fusion 2K26**. It evaluates live signal metrics (network state, latency, cloud reachability, task priority, battery levels) to dynamically decide per-task whether to route to a Cloud LLM (Anthropic Claude) or a Local Edge LLM (Ollama `llama3.2:3b`). 

If connectivity or local model resources fail, tasks persist in a lightweight SQLite priority queue and automatically drain/sync once connection is restored.

---

## 🏗️ Technical Stack

- **Backend**: FastAPI (Python 3.9)
- **Frontend**: React + Vite + Tailwind CSS v4
- **Local Edge LLM**: Ollama (`llama3.2:3b`) at `http://localhost:11434`
- **Cloud LLM**: Anthropic API (`claude-3-5-sonnet` / `claude-sonnet-4-6`)
- **Persistence & Queue**: SQLite (`backend/sentinel.db`) with priority scheduling (Critical > High > Normal > Low)

---

## ✨ 5 Key Advanced Features

1. **🎙️ Voice Commands (Web Speech API)**: Click the 🎤 mic button to issue voice commands using an extensible `COMMAND_MAP`:
   - Open sites: `"open youtube"`, `"open google"`, `"open gmail"`.
   - Control demo: `"force offline"`, `"force online"`, `"force degraded"`.
   - Actions: `"submit"`, `"clear"`. Unrecognized speech is populated into the task prompt box for user review.
2. **📄 Document Upload & Extraction**: Attach `.txt`, `.md`, or `.pdf` files. Extracted text is capped at 8,000 characters and prepended to prompt payloads.
3. **⚡ React Performance & Lag Optimization**: Memoized `TaskQueueView` and `TaskRow` components (`React.memo`) and shallow-compared task list state updates to prevent continuous re-render loops during 2s status polling.
4. **📡 Real Network Adapter Listeners**: Listens to browser `navigator.onLine` and `window` `online`/`offline` events for instant UI badge updates when Wi-Fi/ethernet disconnects.
5. **🔒 Ollama RAM Safety & Request Queueing**: Requests to Ollama include `"keep_alive": "2m"` (auto-unload after 2m inactivity) and are queued sequentially via `asyncio.Lock()` to prevent parallel model loading spikes in RAM.

---

## 🚦 Decision Engine Routing Matrix

| Connection State | Latency | Battery | Task Priority | Primary Route | Fallback Route | Failure Action |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **ONLINE** | < 300ms | > 20% | Any | **Cloud (Anthropic)** | Edge (Ollama) | Queue Offline |
| **ONLINE** | < 300ms | Low (< 20%) | Low | **Edge (Ollama)** | Cloud (Anthropic) | Queue Offline |
| **DEGRADED** | 300ms - 1500ms | Any | Critical | **Cloud (Anthropic)** | Edge (Ollama) | Queue Offline |
| **DEGRADED** | 300ms - 1500ms | Any | Non-Critical | **Edge (Ollama)** | Cloud (Anthropic) | Queue Offline |
| **OFFLINE** | Unreachable | Any | Any | **Edge (Ollama)** | None | **Queue Offline** |

---

## ⚡ Quickstart Setup (< 10 minutes)

### Prerequisites
- Python 3.9.x
- Node.js 18+ and `npm`
- [Ollama installed](https://ollama.com) on your system

---

### 1. Setup Local Edge LLM (Ollama)
Pull the default lightweight model used by Sentinel AI:
```bash
ollama pull llama3.2:3b
```
Ensure Ollama is running (`http://localhost:11434`).

---

### 2. Setup Backend (FastAPI)
```bash
cd backend

# Create & activate Python virtual environment
python3 -m venv ../venv
source ../venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Verify test suite
pytest

# Start backend server (runs at http://localhost:8000)
uvicorn app.main:app --reload --port 8000
```

---

### 3. Setup Frontend (React + Vite)
In a new terminal window:
```bash
cd frontend

# Install node modules
npm install

# Start Vite development server (runs at http://localhost:5173)
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## 🎬 Live Hackathon Demo Script (Rehearsal Guide)

Follow this 5-step interactive demonstration during judging:

1. **Online Mode & API Key Failover**:
   - Keep default state (**Online**).
   - Submit a task (e.g. *"Explain quantum computing in one sentence"*).
   - Notice Sentinel AI routes to Cloud, and seamlessly falls back to **Edge (Ollama)** if no Anthropic API key is configured.

2. **Degraded Connection Routing**:
   - Click **"Force Degraded"** in the Demo Mode bar.
   - Submit a **Normal Priority** task -> Routes to **Edge (Ollama)** to avoid high network latency.
   - Submit a **Critical Priority** task -> Forces **Cloud** attempt because critical urgency overrides latency constraints.

3. **Offline-First Instant Execution**:
   - Click **"Force Offline"** in the Demo Mode bar.
   - Submit a task -> Sentinel AI immediately executes on **Local Edge (Ollama)**. Status: `COMPLETED`, Route: `EDGE`. Zero cloud dependencies!

4. **Offline Resilience & Queue Persistence**:
   - Keep state **Offline** and stop Ollama (`pkill ollama` or quit app).
   - Submit a task -> Edge call fails, task persists to SQLite with status `QUEUED_OFFLINE`.

5. **Re-connection & Queue Sync**:
   - Restart Ollama (`ollama serve`).
   - Click **"Force Online"** or **"Reset"** in Demo Mode.
   - Click the **"🔄 Sync Now"** button in the header (or wait for auto-sync).
   - Watch the queued offline tasks drain and complete in priority order!

---

## 🧪 Running Tests

To run the complete test suite (23 unit & integration tests):
```bash
cd backend
../venv/bin/pytest -v
```

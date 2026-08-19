#!/usr/bin/env bash
# =============================================================================
# Sentinel AI — One-Command Startup Script
# Starts both the FastAPI backend and Vite frontend together.
# Usage:  ./start.sh
# =============================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_PYTHON="$SCRIPT_DIR/venv/bin/python3"
VENV_UVICORN="$SCRIPT_DIR/venv/bin/uvicorn"

# ── Colors ──────────────────────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
CYAN='\033[0;36m'; BOLD='\033[1m'; RESET='\033[0m'

echo ""
echo -e "${BOLD}${CYAN}⚡ Sentinel AI — Starting Services${RESET}"
echo -e "${CYAN}────────────────────────────────────${RESET}"

# ── Verify venv exists ───────────────────────────────────────────────────────
if [ ! -f "$VENV_UVICORN" ]; then
  echo -e "${RED}✗ venv not found at $SCRIPT_DIR/venv${RESET}"
  echo -e "  Run:  cd backend && python3 -m venv ../venv && source ../venv/bin/activate && pip install -r requirements.txt"
  exit 1
fi

# ── Kill any stale processes on ports 8000 / 5173 / 5174 ────────────────────
for PORT in 8000 5173 5174; do
  PID=$(lsof -ti tcp:$PORT 2>/dev/null || true)
  if [ -n "$PID" ]; then
    echo -e "${YELLOW}⚠ Killing stale process on port $PORT (PID $PID)${RESET}"
    kill -9 $PID 2>/dev/null || true
  fi
done
sleep 0.5

# ── Start Backend ─────────────────────────────────────────────────────────────
echo -e "\n${GREEN}▶ Starting FastAPI backend on http://127.0.0.1:8000${RESET}"
cd "$SCRIPT_DIR/backend"
"$VENV_UVICORN" app.main:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!
echo -e "  Backend PID: $BACKEND_PID"

# ── Wait for backend to be ready (up to 10s) ─────────────────────────────────
echo -ne "  Waiting for backend..."
for i in $(seq 1 20); do
  if curl -sf http://127.0.0.1:8000/health > /dev/null 2>&1; then
    echo -e " ${GREEN}ready!${RESET}"
    break
  fi
  sleep 0.5
  echo -n "."
  if [ $i -eq 20 ]; then
    echo -e " ${RED}timed out!${RESET}"
    echo -e "${RED}Backend did not start within 10s. Check logs above.${RESET}"
    kill $BACKEND_PID 2>/dev/null || true
    exit 1
  fi
done

# ── Start Frontend ────────────────────────────────────────────────────────────
echo -e "\n${GREEN}▶ Starting Vite frontend${RESET}"
cd "$SCRIPT_DIR/frontend"
npm run dev &
FRONTEND_PID=$!
echo -e "  Frontend PID: $FRONTEND_PID"

# ── Summary ───────────────────────────────────────────────────────────────────
echo ""
echo -e "${BOLD}${GREEN}✓ Sentinel AI is running!${RESET}"
echo -e "  Backend  →  ${CYAN}http://127.0.0.1:8000${RESET}  (API docs: ${CYAN}http://127.0.0.1:8000/docs${RESET})"
echo -e "  Frontend →  ${CYAN}http://localhost:5173${RESET}  (or 5174 if port busy)"
echo ""
echo -e "${YELLOW}  Press Ctrl+C to stop all services${RESET}"
echo ""

# ── Trap Ctrl+C to kill both processes cleanly ───────────────────────────────
cleanup() {
  echo -e "\n${YELLOW}Stopping Sentinel AI...${RESET}"
  kill $BACKEND_PID 2>/dev/null || true
  kill $FRONTEND_PID 2>/dev/null || true
  echo -e "${GREEN}Done.${RESET}"
  exit 0
}
trap cleanup INT TERM

# Wait for both to exit
wait $BACKEND_PID $FRONTEND_PID

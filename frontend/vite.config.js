import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { spawn } from 'child_process'
import http from 'http'
import path from 'path'


let backendProcess = null;

function checkBackendHealth() {
  return new Promise((resolve) => {
    const req = http.get('http://127.0.0.1:8000/health', { timeout: 800 }, (res) => {
      resolve(res.statusCode === 200);
    });
    req.on('error', () => resolve(false));
    req.on('timeout', () => { req.destroy(); resolve(false); });
  });
}

async function startBackendProcess() {
  const isHealthy = await checkBackendHealth();
  if (isHealthy) {
    console.log('\n[Vite Auto-Start] FastAPI backend is already running on http://127.0.0.1:8000\n');
    return;
  }

  console.log('\n[Vite Auto-Start] Backend is offline. Auto-spawning FastAPI uvicorn server...\n');
  const projectRoot = path.resolve(import.meta.dirname, '..');
  const backendDir = path.join(projectRoot, 'backend');
  const venvPython = path.join(projectRoot, 'venv', 'bin', 'python3');


  try {
    backendProcess = spawn(
      venvPython,
      ['-m', 'uvicorn', 'app.main:app', '--host', '0.0.0.0', '--port', '8000', '--reload'],
      {
        cwd: backendDir,
        stdio: 'inherit',
        shell: false,
      }
    );

    backendProcess.on('error', (err) => {
      console.error('[Vite Auto-Start] Failed to start backend:', err);
    });
  } catch (err) {
    console.error('[Vite Auto-Start] Spawn error:', err);
  }
}

function autoStartBackendPlugin() {
  return {
    name: 'auto-start-backend',
    configureServer(server) {
      startBackendProcess();

      // Dev middleware for UI "Restart Backend" button
      server.middlewares.use('/dev-api/restart-backend', async (req, res) => {
        if (req.method === 'POST' || req.method === 'GET') {
          console.log('\n[Vite Auto-Start] UI requested backend restart...\n');
          if (backendProcess) {
            try { backendProcess.kill('SIGTERM'); } catch (e) {}
            backendProcess = null;
          }
          await startBackendProcess();
          
          // Poll up to 5s for backend health
          let ok = false;
          for (let i = 0; i < 10; i++) {
            await new Promise((r) => setTimeout(r, 500));
            ok = await checkBackendHealth();
            if (ok) break;
          }

          res.statusCode = ok ? 200 : 500;
          res.setHeader('Content-Type', 'application/json');
          res.end(JSON.stringify({ status: ok ? 'ok' : 'error', healthy: ok }));
          return;
        }
        res.statusCode = 405;
        res.end();
      });
    },
  };
}

export default defineConfig({
  plugins: [react(), tailwindcss(), autoStartBackendPlugin()],
})
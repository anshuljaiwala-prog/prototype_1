@echo off
echo ========================================================
echo  STOCK MARKET MULTI-AGENT EXPERT SYSTEM & UI/UX SHELL
echo ========================================================
echo.
echo Starting Python FastAPI Backend on http://127.0.0.1:8000 ...
start "Expert System Backend (FastAPI)" cmd /k "cd backend && uvicorn web.server:app --host 127.0.0.1 --port 8000 --reload"

echo Waiting 3 seconds for backend initialization...
timeout /t 3 /nobreak > nul

echo Starting Frontend UI/UX Shell on http://localhost:5173 ...
start "UI/UX Shell (Vite)" cmd /k "cd frontend && pnpm dev"

echo.
echo ========================================================
echo Both services launched in separate console windows.
echo - Frontend: http://localhost:5173
echo - Backend:  http://127.0.0.1:8000
echo - API Docs: http://127.0.0.1:8000/docs
echo ========================================================

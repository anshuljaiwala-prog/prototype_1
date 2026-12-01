@echo off
echo ========================================================
echo  RUNNING LIVE PLAYTEST VERIFICATION
echo ========================================================

echo.
echo [1/2] Running Live Backend Playtest...
pushd backend
python -c "from fastapi.testclient import TestClient; from web.server import app; c = TestClient(app); eps = ['/', '/api/health', '/api/dashboard', '/api/environment', '/api/me', '/api/bots', '/api/portfolio', '/api/connections']; res = [(p, c.get(p).status_code) for p in eps]; print('\n'.join(f'GET {p} -> {s}' for p, s in res)); assert all(s == 200 for _, s in res), f'Failed: {res}'"
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Backend live playtest failed!
    popd
    exit /b 1
)
popd

echo.
echo [2/2] Running Frontend TypeScript Check (tsc --noEmit)...
pushd frontend
call npx tsc --noEmit
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Frontend TypeScript check failed!
    popd
    exit /b 1
)
popd

echo.
echo ========================================================
echo  LIVE PLAYTEST PASSED SUCCESSFULLY!
echo ========================================================
exit /b 0

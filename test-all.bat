@echo off
echo ========================================================
echo  RUNNING FULL-STACK VERIFICATION AND TEST SUITE (TDD)
echo ========================================================
echo.
echo [1/4] Running Automated Security Lint (20-Issue Guardrails)...
cd backend
python -m tests.test_security_lint
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Security Lint failed!
    exit /b %ERRORLEVEL%
)
cd ..

echo.
echo [2/4] Running OSINT Database and Agent Isolation Tests...
cd backend
python -m tests.test_osint_isolation
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] OSINT Isolation tests failed!
    exit /b %ERRORLEVEL%
)
cd ..

echo.
echo [3/4] Running Backend Python Expert System Tests...
cd backend
python test_system.py
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Backend tests failed!
    exit /b %ERRORLEVEL%
)
cd ..

echo.
echo [4/4] Running Frontend Vitest Suite (with API Diagnostic Inspector)...
cd frontend
call pnpm test
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Frontend tests failed!
    exit /b %ERRORLEVEL%
)
cd ..

echo.
echo ========================================================
echo  ALL BACKEND AND FRONTEND TESTS PASSED SUCCESSFULLY!
echo ========================================================

@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
if not defined PORT set "PORT=3000"
set "PYTHONUTF8=1"
set "PY=.venv\Scripts\python.exe"
set "interactive="
if "%~1"=="" set "interactive=yes"

where node.exe >nul 2>&1 || goto neednode
where npm.cmd >nul 2>&1 || goto neednode
node -e "process.exit(Number(process.versions.node.split('.')[0])>=24?0:1)" || goto neednode
if not exist "backend\app\main.py" goto missing
if not exist "package-lock.json" goto missing
if /i "%~1"=="install" goto install
if not exist "%PY%" goto bootstrap
"%PY%" -m scripts.verify_install >nul 2>&1
if errorlevel 1 goto bootstrap
call npm.cmd ls --depth=0 --include=dev >nul 2>&1
if not errorlevel 1 goto ready
:bootstrap
echo Installing the project dependencies...
call :setup
if errorlevel 1 goto failed

:ready
if defined interactive goto menu
if /i "%~1"=="start" goto launch
if /i "%~1"=="check" goto checks
if /i "%~1"=="test" goto tests
if /i "%~1"=="eval" goto evaluate
if /i "%~1"=="browser" goto browser
if /i "%~1"=="token" goto token
echo Usage: run.bat [start^|check^|test^|eval^|browser^|token^|install]
goto failed

:menu
echo.
echo ================ TWIGGY GENIE ================
echo   1. Start Genie and open the web app
echo   2. Run all checks - recommended before demo
echo   3. Integration tests including MCP and auth
echo   4. Evaluate all 40 sample requests
echo   5. Browser checkout test
echo   6. Create a test token for MCP Inspector
echo   7. Reinstall dependencies from package-lock
echo   0. Exit
echo ==============================================
choice /c 12345670 /n /m "Select an option: "
if errorlevel 8 goto done
if errorlevel 7 goto install
if errorlevel 6 goto token
if errorlevel 5 goto browser
if errorlevel 4 goto evaluate
if errorlevel 3 goto tests
if errorlevel 2 goto checks
if errorlevel 1 goto launch
goto done

:launch
call :selectport
echo Web app: %BASE%
echo MCP endpoint: %BASE%/mcp
echo Sign up with Bengaluru, veg and a budget of 1200.
echo Try "dosa", then "make it two", then "yes" to place a simulated order.
call :online
if errorlevel 1 goto serve
echo Genie is already running. Reusing the existing server.
start "" "%BASE%"
goto result

:serve
echo Keep this window open while using Genie. Press Ctrl+C to stop this server.
set "OPEN_BROWSER=1"
"%PY%" -m backend.app.main
goto result

:checks
set "errors=0"
echo [1/3] Integration tests
call npm.cmd test
if errorlevel 1 set /a errors+=1 >nul
echo [2/3] Sample intents
call :runeval
if errorlevel 1 set /a errors+=1 >nul
echo [3/3] Browser checkout
call :runbrowser
if errorlevel 1 set /a errors+=1 >nul
echo.
echo Check commands with errors: %errors% of 3
echo Review the eval score above separately. A completed eval can include missed tasks.
if not "%errors%"=="0" goto failed
goto success

:tests
call npm.cmd test
goto result

:evaluate
call :runeval
goto result

:runeval
echo Previous local result: 35/40 tasks passed, 0 detected constraint violations.
call npm.cmd run eval
exit /b %errorlevel%

:browser
call :runbrowser
goto result

:runbrowser
if not defined BROWSER_CHANNEL set "BROWSER_CHANNEL=msedge"
if not exist "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe" if exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" set "BROWSER_CHANNEL=chrome"
echo Headless browser: %BROWSER_CHANNEL%. Look for PLACED in the output.
call npm.cmd run browser
exit /b %errorlevel%

:token
call :selectport
call :online
if errorlevel 1 (
  echo Start Genie with option 1 first. Open run.bat again and choose option 6.
  goto failed
)
echo Streamable HTTP endpoint: %BASE%/mcp
echo Keep this test token private. It expires in 24 hours.
node -e "fetch(process.env.BASE+'/api/eval/token',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({city:'Bengaluru',diet:'veg',allergens:['peanut'],budget:500})}).then(r=>r.json()).then(x=>{if(!x.token)throw Error('Token creation failed');console.log('Authorization: Bearer '+x.token)})"
goto result

:selectport
set "BASE=http://127.0.0.1:%PORT%"
if not "%PORT%"=="3000" exit /b 0
node -e "fetch(process.env.BASE,{signal:AbortSignal.timeout(1500)}).then(r=>r.text()).then(html=>process.exit(!html.includes('/pages/app.js')?0:1)).catch(()=>process.exit(1))"
if errorlevel 1 exit /b 0
echo Port 3000 is occupied. Using port 3001 for FastAPI.
set "PORT=3001"
set "BASE=http://127.0.0.1:3001"
exit /b 0

:online
node -e "fetch(process.env.BASE,{signal:AbortSignal.timeout(2000),redirect:'error'}).then(r=>r.text()).then(html=>process.exit(html.includes('Genie')&&html.includes('/pages/app.js')?0:1)).catch(()=>process.exit(1))"
exit /b %errorlevel%

:install
call :setup
goto result

:setup
if exist "%PY%" goto packages
if exist "%LocalAppData%\Programs\Python\Python312\python.exe" (
  "%LocalAppData%\Programs\Python\Python312\python.exe" -m venv .venv
) else (
  python -m venv .venv
)
if not exist "%PY%" (
  echo Install Python 3.12 from https://python.org/ and reopen run.bat.
  exit /b 1
)
:packages
"%PY%" -m pip install -r backend\requirements.txt
if errorlevel 1 exit /b 1
call npm.cmd ci --include=dev --no-audit --no-fund
exit /b %errorlevel%

:neednode
echo Install Node.js 24.13 or newer with npm from https://nodejs.org/ and reopen this file.
goto failed

:missing
echo Keep run.bat in the project root beside package-lock.json.
goto failed

:result
if errorlevel 1 goto failed
:success
echo Command completed.
if not defined interactive goto done
pause
goto menu

:failed
echo Command failed. Check the message above.
if defined interactive pause
popd
exit /b 1

:done
popd
exit /b 0

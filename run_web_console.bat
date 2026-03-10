@echo off
setlocal enableextensions

set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%.") do set "ROOT_DIR=%%~fI"
set "WEB_DIR=%ROOT_DIR%web"

if not exist "%WEB_DIR%" (
    echo [run-web-console] Unable to locate web directory at "%WEB_DIR%".
    exit /b 1
)

set "NODE_DIR=%ProgramFiles%\nodejs"
if exist "%NODE_DIR%\npm.cmd" (
    set "PATH=%NODE_DIR%;%PATH%"
) else (
    if defined ProgramFiles(x86) (
        set "NODE_DIR_X86=%ProgramFiles(x86)%\nodejs"
        if exist "%NODE_DIR_X86%\npm.cmd" (
            set "PATH=%NODE_DIR_X86%;%PATH%"
        )
    )
)

where npm >nul 2>&1
if errorlevel 1 (
    echo [run-web-console] npm is not available on PATH. Install Node.js or update PATH before rerunning.
    exit /b 1
)

pushd "%WEB_DIR%" >nul
if not exist node_modules (
    echo [run-web-console] Installing npm dependencies...
    call npm.cmd install
    if errorlevel 1 (
        echo [run-web-console] npm install failed. Resolve the issue and rerun the script.
        popd >nul
        exit /b 1
    )
)

echo [run-web-console] Launching Vite dev server...
call npm.cmd run dev
set "EXIT_CODE=%ERRORLEVEL%"
popd >nul

if not "%EXIT_CODE%"=="0" (
    echo [run-web-console] npm run dev exited with code %EXIT_CODE%.
)
pause
exit /b %EXIT_CODE%

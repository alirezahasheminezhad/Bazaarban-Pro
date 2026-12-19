@echo off
chcp 65001 >nul
title Bazaarban Pro setup
cd /d "%~dp0"
call :main
echo.
if errorlevel 1 (echo ===== STOPPED WITH AN ERROR - read the lines above =====) else (echo ===== DONE =====)
pause
exit /b

:main
set OWNER=alirezahasheminezhad
set REPO=Bazaarban-Pro
call :addpath

echo [0/6] Checking and installing tools (winget)
where winget >nul 2>nul || (echo winget not found. Install "App Installer" from the Microsoft Store: https://apps.microsoft.com/detail/9nblggh4nns1 & exit /b 1)
call :need git Git.Git
call :need gh GitHub.cli
call :need node OpenJS.NodeJS.LTS
call :addpath
where git >nul 2>nul || (echo git still not found - close this window and run setup.cmd again & exit /b 1)
where gh  >nul 2>nul || (echo gh still not found - close this window and run setup.cmd again & exit /b 1)
where node >nul 2>nul || (echo node still not found - close this window and run setup.cmd again & exit /b 1)

echo [1/6] GitHub login (a browser opens)
gh auth status >nul 2>nul || gh auth login --web --git-protocol https --scopes repo,workflow || exit /b 1
gh auth status 2>&1 | findstr /c:"workflow" >nul || gh auth refresh --scopes repo,workflow || exit /b 1
gh auth setup-git

echo [2/6] Create the repo and push
git config user.name >nul 2>nul || git config --global user.name "%OWNER%"
git config user.email >nul 2>nul || git config --global user.email "%OWNER%@users.noreply.github.com"
if not exist .git git init -b main
git add .
git commit -m "Bazaarban Pro" >nul 2>nul
gh repo view %OWNER%/%REPO% >nul 2>nul || gh repo create %OWNER%/%REPO% --public --source=. --remote=origin
git remote get-url origin >nul 2>nul || git remote add origin https://github.com/%OWNER%/%REPO%.git
git push -u origin main --force || exit /b 1
gh api -X POST repos/%OWNER%/%REPO%/pages -f "source[branch]=main" -f "source[path]=/" >nul 2>nul

echo [3/6] Cloudflare login (a browser opens: https://dash.cloudflare.com/sign-up if you have no account)
call npx --yes wrangler login || exit /b 1

echo [4/6] Agmarknet Worker
pushd worker-agmarknet
call npx --yes wrangler deploy > "%~dp0deploy1.log" 2>&1
type "%~dp0deploy1.log"
popd
set "WORKER_URL="
for /f "tokens=*" %%u in ('findstr /i "workers.dev" "%~dp0deploy1.log"') do set "WORKER_URL=%%u"
for /f "tokens=* delims= " %%a in ("%WORKER_URL%") do set "WORKER_URL=%%a"
if /i not "%WORKER_URL:~0,8%"=="https://" set /p WORKER_URL=Could not detect the Worker URL. Paste it here: 
gh variable set AGMARKNET_WORKER_URL --body "%WORKER_URL%" --repo %OWNER%/%REPO%
echo.
echo Free data.gov.in key: register at https://data.gov.in/user/register then My Account ^> API key
set "DATAGOV_API_KEY="
set /p DATAGOV_API_KEY=Paste the key and press Enter (empty = add it later): 
if not "%DATAGOV_API_KEY%"=="" (pushd worker-agmarknet & echo %DATAGOV_API_KEY%| call npx wrangler secret put DATAGOV_API_KEY & popd)

echo [5/6] Optional faster trigger (GitHub already runs the update every 15 minutes by itself)
echo Create a token: https://github.com/settings/personal-access-tokens/new
echo   Repository access = Only select repositories = %REPO% ; Permissions ^> Repository ^> Actions = Read and write
set "GH_TOKEN_IN="
set /p GH_TOKEN_IN=Paste the token (empty = skip): 
if not "%GH_TOKEN_IN%"=="" (
  pushd worker-cron
  call npx --yes wrangler deploy
  echo %GH_TOKEN_IN%| call npx wrangler secret put GH_DISPATCH_TOKEN
  popd
  echo Then open https://console.cron-job.org/signup , create a cronjob with the Worker URL printed above, every 15 minutes.
)
set "GH_TOKEN_IN="

echo [6/6] First run
gh workflow run update-prices.yml --repo %OWNER%/%REPO%
echo Site: https://%OWNER%.github.io/%REPO%/
exit /b 0

:need
where %1 >nul 2>nul && exit /b 0
echo Installing %2 ...
winget install --id %2 -e --silent --accept-package-agreements --accept-source-agreements
exit /b 0

:addpath
set "PATH=%PATH%;%ProgramFiles%\GitHub CLI;%ProgramFiles%\Git\cmd;%ProgramFiles%\nodejs;%APPDATA%\npm;%LOCALAPPDATA%\Programs\Git\cmd"
exit /b 0

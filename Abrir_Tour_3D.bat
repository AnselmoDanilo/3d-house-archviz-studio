@echo off
chcp 65001 >nul
title Estúdio 3D Interativo — Iniciando...
cd /d "%~dp0"

echo ========================================================
echo   Casa 01 — Estúdio Interativo 2D/3D (Three.js WebGL)
echo ========================================================
echo.

powershell -NoProfile -Command "try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:5173' -UseBasicParsing -TimeoutSec 2; exit 0 } catch { exit 1 }"
if %errorlevel%==0 (
    echo [OK] Servidor 3D ja esta ativo! Abrindo no navegador...
    start "" "http://127.0.0.1:5173/"
    exit /b 0
)

echo [INFO] Iniciando servidor local do Estúdio 3D...
start "Servidor Estudio 3D (Nao feche enquanto usar o Tour)" /min cmd /k "cd /d "%~dp0viewer" && npm run dev"

echo [INFO] Aguardando servidor ficar pronto...
set /a tries=0
:waitloop
set /a tries+=1
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:5173' -UseBasicParsing -TimeoutSec 1; exit 0 } catch { exit 1 }"
if %errorlevel%==0 (
    echo [OK] Estúdio 3D pronto! Abrindo navegador...
    start "" "http://127.0.0.1:5173/"
    exit /b 0
)
if %tries% geq 15 (
    echo [AVISO] Demorou mais que o esperado. Tentando abrir http://127.0.0.1:5173/ mesmo assim...
    start "" "http://127.0.0.1:5173/"
    exit /b 0
)
timeout /t 1 /nobreak >nul
goto waitloop

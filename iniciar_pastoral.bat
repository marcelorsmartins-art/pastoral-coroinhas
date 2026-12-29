@echo off
title Pastoral dos Coroinhas
cd /d "%~dp0"

set "PY=C:\Users\ADM\AppData\Local\Python\pythoncore-3.15-64\python.exe"
if not exist "%PY%" set "PY=python"

echo ============================================
echo  Pastoral dos Coroinhas - Sistema de Escalas
echo ============================================
echo.
echo Iniciando... O navegador abrira automaticamente.
echo Para encerrar o sistema, feche esta janela.
echo.

"%PY%" -m streamlit run app.py --browser.gatherUsageStats false %*

if errorlevel 1 (
    echo.
    echo [ERRO] Nao foi possivel iniciar o sistema.
    echo Verifique se o Python e o Streamlit estao instalados.
    pause
)

@echo off
setlocal
title Baixador de YouTube v3.1
cd /d "%~dp0"

set "PYTHON_CMD="
where py >nul 2>nul && set "PYTHON_CMD=py"
if not defined PYTHON_CMD where python >nul 2>nul && set "PYTHON_CMD=python"

if not defined PYTHON_CMD (
  echo Nao encontrei Python neste computador.
  echo Instale o Python e marque "Add python.exe to PATH".
  pause
  exit /b 1
)

%PYTHON_CMD% app.py
if errorlevel 1 (
  echo.
  echo O programa fechou com erro.
  pause
)

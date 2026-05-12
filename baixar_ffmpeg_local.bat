@echo off
setlocal
cd /d "%~dp0"
title Baixar FFmpeg local para o Baixador de YouTube v3.0

echo Baixando FFmpeg local...
if exist ffmpeg_temp rd /s /q ffmpeg_temp
mkdir ffmpeg_temp

powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip' -OutFile 'ffmpeg_temp\ffmpeg.zip'"
if errorlevel 1 (
    echo Falha ao baixar o FFmpeg.
    pause
    exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath 'ffmpeg_temp\ffmpeg.zip' -DestinationPath 'ffmpeg_temp\extraido' -Force"
if errorlevel 1 (
    echo Falha ao extrair o FFmpeg.
    pause
    exit /b 1
)

for /d %%D in (ffmpeg_temp\extraido\*) do (
    if exist "%%D\bin\ffmpeg.exe" (
        if exist ffmpeg rd /s /q ffmpeg
        mkdir ffmpeg
        xcopy /e /i /y "%%D\bin" "ffmpeg\bin" >nul
    )
)

if exist "ffmpeg\bin\ffmpeg.exe" (
    echo FFmpeg instalado em "%cd%\ffmpeg\bin\ffmpeg.exe"
) else (
    echo Nao foi possivel localizar o ffmpeg.exe apos a extracao.
)

if exist ffmpeg_temp rd /s /q ffmpeg_temp
pause

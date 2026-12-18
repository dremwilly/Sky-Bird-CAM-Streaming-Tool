@echo off
rem RTSP-Gateway fuer die Sky Bird CAM starten.
rem Voraussetzung: mediamtx.exe und ffmpeg.exe erreichbar (siehe ANLEITUNG.md).
cd /d %~dp0
echo Starte MediaMTX ... RTSP-Adresse: rtsp://%%COMPUTERNAME%%:8554/birdcam
mediamtx.exe mediamtx.yml
pause

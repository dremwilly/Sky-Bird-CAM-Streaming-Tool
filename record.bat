@echo offecho Eigne IP Eintragen
cd /d %~dp0
echo Kamera per App wecken. Aufnahme mit Ton, Abbruch mit Strg+C.
python skybird_live.py --out aufnahme.h264 --audio --ip 192.168.xxx.xxx
pause

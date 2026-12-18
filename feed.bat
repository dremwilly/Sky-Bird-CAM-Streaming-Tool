@echo offecho Eigne IP Eintragen
cd /d %~dp0
python skybird_live.py --rtsp rtsp://localhost:%RTSP_PORT%/%MTX_PATH% --audio --ip 192.168.xxx.xxx --stream 10

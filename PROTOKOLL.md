# Sky Bird CAM – Protokoll-Referenz (per Netzwerkanalyse ermittelt)

Kamera der Firma Sky Phoenix Technology, App „Sky Bird CAM“.
Technisch eine **VStarcam-Kamera mit PPPP-P2P-Protokoll (CS2 Network)**.
Wer mehr Details bzw. auch einen Wireshark LUA Dissector verwenden will, empfehle ich die sehr detaillierte [Beschreibung des Protokolls](https://github.com/magicus/pppp-dissector/blob/main/PPPP.md)

Diese wurde auch als Grundlage für die Abläufe verwendet. Vielen Dank dafür an [magicus](https://github.com/magicus)

## Identität (Bsp.)
- P2P-UID (lokal):      `VSTH-124189-FUKUV`  (Präfix **VSTH** → VStarcam)
- Cloud-/Weck-ID:       `ZHTFB0000478XOXD`
- WLAN-Chip-Hersteller: Shenzhen Phaten Tech. LTD (MAC 34:A6:EF)
- Video:                H.264 High, 2304×1296, 15 fps, ~1 Mbit/s

## Obfuskation (kein echtes Krypto)
XOR mit fester 256-Byte-Tabelle; Schlüssel wird auf 4 Byte reduziert.
PSK für Präfix VSTH = `vstarcam2018`. Jedes UDP-Paket beginnt (entschlüsselt)
mit Magic `F1`. Referenz-Implementierung: `pppp.py` (enc/dec).

## Ablauf
1. **Discovery:** UDP-Broadcast `F1 30 00 00` (verschleiert) auf Port **32108**.
2. Kamera antwortet `F1 41` (PUNCH) und `F1 42` (P2P_RDY, enthält UID).
   Jeweils spiegeln (zurücksenden).
3. **Keep-Alive:** Kamera sendet `F1 E0` (ALIVE) → mit `F1 E1` antworten.
4. **Befehle/Antworten:** DRW-Nachrichten `F1 D0`, innen `D1 <ch> <seqHi> <seqLo> …`.
   Kanal 0 = Steuerung/Antworten, Kanal 1 = Video, Kanal 2 = Audio.
   Jede empfangene DRW mit `F1 D1 | D1 <ch> 00 01 <seqHi> <seqLo>` bestätigen.
5. **Verbindung schließen:** `F1 F0`.

## Anmeldung
Jeder CGI-Aufruf trägt die Parameter:
```
loginuse=admin&user=admin&pwd=888888&userId=<DEINE-USERID>&loginpas=<DEIN-TOKEN>
```
`loginpas` ist ein **gerätefestes Token** (über Sitzungen hinweg konstant),
`userId` eine gerätespezifische Kennung; `pwd=888888` ist das Werkspasswort.
Antwort der Kamera bei Erfolg: `result= 0`.

> **Hinweis:** `<DEIN-TOKEN>` und `<DEINE-USERID>` sind hier aus Sicherheits-
> gründen nicht eingetragen. Für die eigene Kamera müssen hier die Werte des
> jeweiligen Geräts stehen. Wie man Token, userId und Geräte-ID (UID) aus einem
> Netzwerk-Mitschnitt ausliest, steht in `ANLEITUNG.md`, Abschnitt
> „Zugangsdaten der eigenen Kamera ermitteln". Im Client `skybird_live.py`
> werden diese Werte oben im Konfigurationsblock gesetzt.

## Video starten
Auf Kanal 0 senden (als HTTP-GET in der DRW verpackt):
```
GET /livestream.cgi?streamid=10&substream=1&<auth>
GET /trans_cmd_string.cgi?cmd=2106&command=8&<auth>
```
`streamid=10` = Hauptstream (2K), `streamid=16` = Substream.
Videobilder kommen auf Kanal 1, jedes mit 32-Byte-Kopf (Magic `55 AA`),
danach rohe H.264-NALs (Startcode `00 00 00 01`). Zum Abspielen die 55AA-Köpfe
entfernen (siehe `extract_h264` in `skybird_live.py`).


## Audio (Ton)
- Aktivierung: erst Video starten, dann `GET /audiostream.cgi?streamid=7` (mehrfach).
  Stop: `audiostream.cgi?streamid=16`.
- Audio kommt auf **Kanal 1 gemischt mit Video**, unterschieden durch das Typ-Byte
  an Offset 4 des 55AA-Kopfes:
    0x00/0x01/0x03 = H.264-Video, **0x07 = Audio**, 0x63/0x64 = Zeitleiste.
- Format: **G.711 A-law (PCMA), 8000 Hz, mono**, 320-Byte-Bloecke (40 ms).
  (Stille-Byte 0xD5 = A-law-Signatur; mit 0xFF waere es mu-law.)
- Im Gateway wird A-law zu AAC gewandelt, damit alle Player Ton bekommen.

## Nützliche Steuerbefehle (trans_cmd_string.cgi?cmd=…&command=…)
| cmd  | command | Bedeutung |
|------|---------|-----------|
| 2106 | 8       | Videostream starten |
| 2109 | 2       | Licht-/Sirenenstatus abfragen |
| 2123 | 3       | Bewegungs-/Personenerkennung |
| 2126 | 1       | Erkennungs-Empfindlichkeit |
| 2131 | 1       | Geräte-Aktivzeit |
| 8000 | 0       | Audio-Einstellungen |
| 4109 | 0       | OSD / 12h-Zeitformat |

Weitere klassische VStarcam-CGIs funktionieren ebenfalls, z. B.
`get_status.cgi`, `get_params.cgi`, `get_camera_params.cgi`,
`get_factory_param.cgi`, `decoder_control.cgi` (Schwenk/Neige),
`camera_control.cgi` (Bild spiegeln, IR), `snapshot.cgi`.

## Dateien in diesem Ordner
- `README.md`          – Einrichtung
- `PROTOKOLL.md`       – Diese Datei - Protokollbeschreibung und Info´s
- `pppp.py`            – Obfuskations-Tabelle + enc/dec
- `skybird_live.py`    – vollständiger Client (Datei / stdout / ffplay / Befehl)
- `mediamtx.yml`, `feed-sub.bat`,  `feed.bat`, `start_gateway.bat` – RTSP-Gateway
- `record.bat`         – reine Aufnahme


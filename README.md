# Sky Bird CAM - Streaming Tool
Sky Bird CAM – lokales RTSP-Gateway.

Aus Frust, weil die Sky Bird CAM APP (iOS) so grottenschlecht ist, und ich die Streams auch auf meiner NAS sichern wollte, musste eine alternative Software her. 
Diese greift ohne Cloud direkt im Heimnetz auf die Kamera zu, und stellt Bild **und Ton** als normales **RTSP** bereit, das VLC, Home Assistant, Frigate, Synology usw. einbinden.


```
Kamera ──PPPP/UDP──> skybird_live.py ──H.264──> ffmpeg ──RTSP──> MediaMTX ──> VLC / Home Assistant / …
```

## 1. Voraussetzungen (einmalig)

1. **Python 3** – https://www.python.org/downloads/  (bei der Installation „Add python to PATH“ ankreuzen)
2. **ffmpeg** – entweder per `winget install Gyan.FFmpeg` in der Eingabeaufforderung,
   oder von https://www.gyan.dev/ffmpeg/builds/ (ffmpeg-release-essentials.zip);
   `ffmpeg.exe` muss im PATH liegen oder in diesem Ordner.
3. **MediaMTX** – https://github.com/bluenviron/mediamtx/releases
   Datei `mediamtx_v1.22.1_windows_amd64.zip` herunterladen, `mediamtx.exe`
   in den Ordner der Projektdateien entpacken. (oder woanders lokal speichern und Pfad setzten)
4. **Vorher** Punkt 6 beachten um sich die Daten der eigenen Kamera aus den Netzwerkprotokollen zu holen.   

Prüfen, dass alles gefunden wird:
```
python --version
ffmpeg -version
```

## 2. Gateway starten

Kamera kurz per App wecken (Akku-Kameras schlafen sonst), dann:
```
start_gateway.bat
```
![CMD Line](Assets/MediaMTX_Console_BirdCam.png)
Das Fenster offen lassen. Der Stream läuft unter:

| Zweck | URL |
|-------|-----|
| Hauptstream 2K | `rtsp://<PC-IP>:8554/birdcam` |
| Substream klein | `rtsp://<PC-IP>:8554/birdcam-sub` |

`<PC-IP>` ist die Adresse dieses Rechners (z. B. 192.168.1.50). Im selben Rechner
geht auch `rtsp://localhost:8554/birdcam`.

**On-Demand:** Der Stream wird erst gestartet, wenn ein Client die URL öffnet, und nach 10 s ohne Zuschauer wieder gestoppt. 
Das schont den Kamera-Akku.

### In VLC testen
`Medien → Netzwerkstream öffnen →` die obige URL einfügen.

![VLC](Assets/VLC_BirdCam.png)

### In Home Assistant
Integration **Generic Camera** oder **go2rtc/WebRTC**, Stream-URL = `rtsp://<PC-IP>:8554/birdcam`.

## 3. Nur aufnehmen (ohne Gateway)
```
record.bat
```
schreibt `aufnahme.h264` und den Ton nach `aufnahme.alaw` (G.711 A-law, 8 kHz).
Beenden mit Strg+C. Zusammenfuegen z. B.:
```
ffmpeg -r 15 -i aufnahme.h264 -f alaw -ar 8000 -ac 1 -i aufnahme.alaw -c:v copy -c:a aac aufnahme.mp4
```

## 4. Einen Steuerbefehl senden
```
python skybird_live.py --cmd "2109 2"
```
Liste der Befehle siehe `PROTOKOLL.md`.

## 5. Wenn es nicht läuft

- **„keine Verbindung (Kamera schlaeft?)“** → Kamera per App wecken und erneut öffnen.
- **Windows-Firewall** fragt beim ersten Start nach → für `python` und `mediamtx`
  im **privaten** Netz erlauben.
- **Kein Bild in VLC** → zuerst `record.bat` testen. Kommt dort Video an, liegt es
  an ffmpeg/MediaMTX; prüfe, ob beide im PATH sind.
- **„cannot run executable found relative to current directory“** → ist in
  `mediamtx.yml` bereits durch `cmd /C feed.bat` geloest; tritt nur auf, wenn die
  Konfiguration von Hand geaendert wurde.
- **Falsche IP** → Kamera-IP in `feed.bat` / `feed-sub.bat` hinter `--ip` anpassen.
- **Passwort/Token geändert** → `--token` und ggf. `--pass` in den `.bat`-Dateien anpassen.

## 6. Zugangsdaten der eigenen Kamera ermitteln

Der Client `skybird_live.py` enthält oben einen Konfigurationsblock:

```python
CAM_IP    = "192.168.xxx.xxx"
USER      = "admin"
PASSWORD  = "888888"
TOKEN     = "..."            # loginpas, geraetefest
USERID    = "..."
DEVICE_ID = "VSTH-...-..."   # P2P-UID; "" = erste antwortende Kamera
```

`CAM_IP` steht in der Geräteliste des Routers. `USER`/`PASSWORD` sind ab Werk
`admin`/`888888`. `TOKEN`, `USERID` und `DEVICE_ID` sind gerätespezifisch und
lassen sich aus einem kurzen Netzwerkmitschnitt ablesen, während die App mit
der Kamera spricht:

1. Am mobile Gerät (iOS/Android) kurz **WLAN aus / Mobilfunk an** – so läuft die App über den
   Relay-Server im Internet, und der Verkehr passiert den Internet Router (z.B. FritzBox).
2. Auf dem Router dann die Aufzeichnung starten. Bei Fritz Boxen ist das z.B. unter `http://fritz.box/#/cap`
   bzw. 192.168.xxx.xxx/#/cap zu finden. Bitte die Aufzeichnung auf der **Internet-Schnittstelle** starten. 
   Falls der eigene Router solche Aufzeichnungen nicht unterstützt, WireShark installieren, und entsprechen einrichten. Die benötigten Daten werden als Klartext übertragen.
   Am besten den Datenstrom über die IP Adressen filtern.
4. In der App das Livebild der Kamera öffnen, ca. 15 s laufen lassen, stoppen.
5. Die Mitschnittdatei sichern.

Im Mitschnitt stehen die Werte im Klartext (die PPPP-Verschleierung ist nur ein einfaches XOR, siehe `PROTOKOLL.md`). 

Gesucht werden:

- `loginpas=<wert>` → **TOKEN**
- `userId=<wert>` → **USERID**
- der P2P-Name der Kamera, z. B. `VSTH-314369-FUTUV` → **DEVICE_ID**

> **Tipp:** Diese Analyse kann jeder, einmalig, einfach selber durchführen.
> Es genügt ein Mitschnitt. Dann mit einem Editor / Viewer suchen nach Token, UserId und UID.

Die ermittelten Werte oben im Konfigurationsblock eintragen – fertig. Für eine
zweite Kamera eine Kopie des Ordners mit eigenem Konfigurationsblock anlegen
und in `feed.bat` einen anderen MediaMTX-Pfad verwenden.

## 7. Dauerbetrieb / Autostart
`start_gateway.bat` als Aufgabe im Windows-Aufgabenplaner bei Anmeldung starten.
Für ständig laufenden Betrieb (Kamera bleibt wach) in `mediamtx.yml`
`runOnDemand` entfernen und stattdessen `feed.bat` dauerhaft laufen lassen
(mit `--loop`), das in MediaMTX publiziert.

## Sicherheitshinweis
Die Mitschnitt-Dateien (`*.eth`) und Logs enthalten Geräte-ID und Zugangsdaten im
(entschlüsselbaren) Klartext. Nicht weitergeben!
Das Werkspasswort `888888` nach Möglichkeit in der App ändern und danach in den `.bat`-Dateien eintragen.
Ich habe bei meiner Kamerafirmware keine Option gefunden das Default admin Passwort zu ändern!

### Proportionale 1:1-Übertragung

Die 3D-Pipeline verwendet jetzt ein kinematisches Retargeting statt die menschlichen Winkel direkt als NAO-Winkel zu behandeln.

Ablauf:

```text
3D-Landmarks
→ normalisierte Körpersegmentrichtungen
→ NAO-Gelenkorientierungen
→ NAO-Gelenkgrenzen
→ zeitliche Glättung
→ ALMotion
```

Die menschlichen und NAO-Gliedmaßen dürfen dadurch unterschiedliche Längen haben. Übertragen werden Bewegungsrichtung und Gelenkorientierung, nicht absolute Koordinaten. Das ist die sinnvolle Bedeutung von proportionaler 1:1-Übertragung bei unterschiedlichen Körperproportionen.

Ausführung auf Python 3:

```bash
cd src/3D
python 2_coordinates_to_nao_joints.py
```

Ausführung mit Python 2.7/NAOqi als Einzeldatei. Tragen Sie die Playback-NAOs in `PLAYBACK_ROBOT_IPS` in `3_nao_make_moves.py` ein; Port und IP-Adressen werden nicht aus Umgebungsvariablen gelesen:

```bash
python 3_nao_make_moves.py
```

Beim vollständigen Ablauf übernimmt der Player stattdessen die Roboterliste aus `ROBOT_IPS` in `src/nao-video-record.py`; `RECORDING_ROBOT_POSITION` wählt dort die Aufnahme-NAO-Position (beginnend bei 1). Den vollständigen Ablauf mit derselben 3D-Pipeline startest du aus dem Projektordner so:

```powershell
$env:NAO_PYTHON3 = "$PWD\.venv314\Scripts\python.exe"
& .\venv27\Scripts\python.exe .\src\3D\nao-video-record.py
```

Für ein bereits aufgenommenes Video bleibt die separate Verarbeitung möglich:

```powershell
$env:NAO_VIDEO_PATH = 'C:\Pfad\zum\video.avi'
& .\.venv314\Scripts\python.exe .\src\3D\1_detect_points.py
& .\.venv314\Scripts\python.exe .\src\3D\2_coordinates_to_nao_joints.py
```

Vor dem echten Roboterlauf:

1. mit Choregraphe oder angehobenen Roboterfüßen testen;
2. prüfen, ob links/rechts und Vorwärtsrichtung korrekt sind;
3. Gelenkgrenzen für das konkrete NAO-Modell validieren;
4. zunächst `setAngles` mit niedriger Geschwindigkeit verwenden;
5. eine Not-Aus-Möglichkeit bereithalten.

Die monokulare MediaPipe-Z-Tiefe bleibt eine Schätzung. Eine geometrisch exakte 1:1-Reproduktion ist mit der eingebauten RGB-Kamera nicht garantierbar.

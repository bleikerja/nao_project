# 2D-Aufnahme- und Bewegungsablauf

## Vollständiger Ablauf mit NAO-Aufnahme

Der Einstieg `nao-video-record.py` in diesem Ordner verwendet denselben Sprachdialog, die Bildausschnitt-Prüfung, Aufnahme und SFTP-Übertragung wie der 3D-Einstieg. Danach wird das aufgenommene Video mit YOLO-Pose analysiert, in NAO-Gelenkwinkel umgerechnet und nach deiner Sprachbestätigung auf den konfigurierten Playback-NAOs abgespielt.

Voraussetzungen:

- Start-Interpreter: Python 2.7 mit NAOqi SDK und Paramiko.
- Analyse-Interpreter: Python 3.9 oder neuer mit `ultralytics`, `pandas`, `opencv-python` und `numpy`.
- Modell `src/yolov8n-pose.pt` und Konfiguration `src/nao_angle_limits.json`.
- Für den Framing-Dialog zusätzlich die 3D-Analysepakete und `models/pose_landmarker_full.task`.

Die 2D-Pakete in `.venv314` installieren (im Projektordner):

```powershell
& .\.venv314\Scripts\python.exe -m pip install ultralytics pandas opencv-python numpy
```

Für den vollständigen Ablauf trägst du alle NAO-Adressen in `ROBOT_IPS` in `src/nao-video-record.py` ein. Mit `RECORDING_ROBOT_POSITION` (beginnend bei 1) wählst du den NAO, der die Aufnahme macht; dieselbe zentrale Liste wird für Playback verwendet. Wenn du `C_nao_make_moves.py` direkt startest, nutzt es stattdessen seine lokale `PLAYBACK_ROBOT_IPS`-Liste. Die Wiedergabe startet auf allen gelisteten Robotern parallel; die Startzeit kann durch Netzwerkverzögerungen leicht abweichen.

Aus PowerShell im Projektordner:

```powershell
$env:NAO_PYTHON3 = "$PWD\.venv314\Scripts\python.exe"
& .\venv27\Scripts\python.exe .\src\2D\nao-video-record.py
```

Zugangsdaten für SSH können wie beim 3D-Ablauf im PowerShell-Fenster über `NAO_SSH_PORT`, `NAO_USER` und `NAO_PASSWORD` gesetzt werden. Der Ablauf spricht aktuell Englisch; bestätige Playback nur, wenn der Bewegungsbereich frei ist.

## Bereits aufgezeichnetes Video analysieren

Die Analyse kann unabhängig von einer Roboteraufnahme mit einem vorhandenen Video getestet werden:

```powershell
& .\.venv314\Scripts\python.exe .\src\2D\A_detect_points.py 'C:\Pfad\zum\video.avi'
& .\.venv314\Scripts\python.exe .\src\2D\B_coordinates_to_angle.py
```

Die Erkennung schreibt `generated/roboter_bewegungsdaten.csv`, die Winkelberechnung `generated/nao_angles.csv`. Das Starten von `C_nao_make_moves.py` bewegt anschließend die NAOs in `PLAYBACK_ROBOT_IPS`; teste es nur mit sicherer Umgebung und funktionsfähigem Stopp.
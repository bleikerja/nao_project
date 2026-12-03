### Ablaufdiagramm des Programms

1. `src/nao-video-record.py` nimmt ein Video mit der NAO-Kamera auf; alternativ kann derselbe Ablauf über `src/3D/nao-video-record.py` oder `src/2D/nao-video-record.py` gestartet werden.
2. Der gewählte Einstieg lädt das Video auf den Computer und startet entweder die 3D- oder 2D-Verarbeitung.
3. Nach der Analyse kann die passende Playback-Datei die Bewegung auf den eingetragenen NAOs abspielen.

### 3D-Hinweis

Die eingebaute NAO-Kamera ist eine normale RGB-Kamera und misst keine Tiefe. Das Projekt verwendet deshalb MediaPipe Pose als monokulares 3D-Pose-Lifting-Modell. Die Spalten `_X`, `_Y` und `_Z` in `generated/roboter_bewegungsdaten_3d.csv` sind eine relative 3D-Schätzung in Metern, bezogen auf den menschlichen Körper, keine absoluten Tiefenmessungen.

Der bisherige YOLO-Wert in `_Z` war nur eine Konfidenz. Er wird im neuen 3D-Skript nicht mehr als Tiefe verwendet; die Konfidenz steht in einer separaten `_visibility`-Spalte.

Für die 3D-Verarbeitung werden auf dem Rechner, der das Video verarbeitet, benötigt:

```bash
pip install mediapipe opencv-python numpy
```

Ausführung aus `src/3D`:

```bash
python 1_detect_points.py
python 2_coordinates_to_nao_joints.py
```

Die Verarbeitung sollte auf einem PC erfolgen. Der NAO liefert das Video und erhält danach die retargetierten Winkel. Vor der Ausführung am Roboter müssen zusätzlich Kamera-/Körperkoordinatensystem, Gelenkgrenzen, Spiegelung und Glättung kalibriert werden.

### Interaktive Aufnahme mit dem NAO

Alle drei Aufnahme-Einstiege verwenden denselben Aufnahme-, Framing-, Download- und Sprachdialog. `src/nao-video-record.py` startet standardmäßig die 3D-Pipeline; die beiden Dateien in `src/3D` und `src/2D` wählen die jeweilige Analyse aus. Der Start-Interpreter benötigt Python 2.7 mit NAOqi und Paramiko. Die Python-3-Umgebung braucht für 3D `mediapipe`, `opencv-python` und `numpy`; das Pose-Modell muss unter `models/pose_landmarker_full.task` liegen.

Für 2D werden zusätzlich `ultralytics`, `pandas`, `opencv-python` und `numpy` benötigt. Das Modell `src/yolov8n-pose.pt` und die Winkelgrenzen `src/nao_angle_limits.json` müssen vorhanden sein. Für den vollständigen Ablauf trägst du alle NAO-Adressen in `ROBOT_IPS` in `src/nao-video-record.py` ein und wählst mit `RECORDING_ROBOT_POSITION` (beginnend bei 1), welcher NAO aufnimmt. Dieselbe zentrale Liste wird dann für Playback verwendet. Startest du `src/3D/3_nao_make_moves.py` oder `src/2D/C_nao_make_moves.py` direkt, gelten stattdessen die jeweiligen lokalen `PLAYBACK_ROBOT_IPS`.

Die zusätzlichen 2D-Pakete lassen sich in der verwendeten Python-3-Umgebung installieren:

```powershell
& .\.venv314\Scripts\python.exe -m pip install ultralytics pandas opencv-python numpy
```

In PowerShell aus dem Projektverzeichnis starten (Zugangsdaten bei Bedarf anpassen):

```powershell
$env:NAO_SSH_PORT = "22"
$env:NAO_USER = "nao"
$env:NAO_PASSWORD = "your robot password"
$env:NAO_PYTHON3 = "C:\path\to\python.exe"
& .\venv27\Scripts\python.exe .\src\3D\nao-video-record.py
# Für die 2D-Pipeline stattdessen:
& .\venv27\Scripts\python.exe .\src\2D\nao-video-record.py
```

Wenn `NAO_PYTHON3` nicht gesetzt ist, wird unter Windows `py -3` für die Analyse verwendet. Der Computer muss den NAO sowohl über NAOqi als auch per SSH erreichen können; die Aufnahme wird nach `example-data` heruntergeladen. Für Tests mit bereits aufgezeichneten Videos können die Analyse-Stufen separat gestartet werden; die passenden Befehle stehen in `src/3D/README.md` und `src/2D/README.md`.

Antworten Sie auf Englisch mit `yes` oder `no`. Der NAO prüft zunächst den Bildausschnitt. Wenn der ganze Körper samt Platz über dem Kopf nicht sichtbar ist, fragt er, ob er zurückfahren darf; bestätigen Sie das nur, wenn der Weg hinter ihm frei ist. Danach wählen Sie `ten seconds`, `twenty seconds`, `thirty seconds` oder `sixty seconds`. Führen Sie die gewünschte Bewegung während der Aufnahme aus. Nach der Analyse fragt der NAO, ob er die Bewegung abspielen soll. Derzeit werden Kopf- und Armbewegungen retargetet; Beinbewegungen sind standardmäßig deaktiviert.

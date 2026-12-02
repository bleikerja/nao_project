### Ablaufdiagramm des Programms

1. `nao-video-record.py` nimmt ein Video mit der NAO-Kamera auf.
2. `src/3D/1_detect_points.py` erkennt die Person und schreibt relative 3D-Landmarks.
3. `src/3D/2_coordinates_to_nao_joints.py` berechnet Winkel aus den 3D-Punkten.
4. Die Winkel werden anschließend auf die NAO-Gelenke retargetiert.

### 3D-Hinweis

Die eingebaute NAO-Kamera ist eine normale RGB-Kamera und misst keine Tiefe. Das Projekt verwendet deshalb MediaPipe Pose als monokulares 3D-Pose-Lifting-Modell. Die Spalten `_X`, `_Y` und `_Z` in `generated/roboter_bewegungsdaten_3d.csv` sind eine relative 3D-Schätzung in Metern, bezogen auf den menschlichen Körper, keine absoluten Tiefenmessungen.

Der bisherige YOLO-Wert in `_Z` war nur eine Konfidenz. Er wird im neuen 3D-Skript nicht mehr als Tiefe verwendet; die Konfidenz steht in einer separaten `_visibility`-Spalte.

Installation auf dem Rechner, der das Video verarbeitet:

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

`src/nao-video-record.py` steuert den vollständigen Ablauf. Auf dem Computer, der mit dem Roboter verbunden ist, benötigt der Start-Interpreter Python 2.7 mit NAOqi und Paramiko. Für die Videoanalyse wird zusätzlich Python 3 mit `mediapipe`, `opencv-python` und `numpy` benötigt. Das Pose-Modell muss unter `models/pose_landmarker_full.task` liegen.

Die Aufnahme-NAO-Adresse wird in `src/nao-video-record.py` bei `ROBOT_IP` und `PORT` eingetragen. Die Playback-NAOs werden als Liste `PLAYBACK_ROBOT_IPS` in `src/3D/3_nao_make_moves.py` eingetragen; jede Adresse in dieser Liste erhält dieselbe Bewegung.

In PowerShell aus dem Projektverzeichnis starten (Zugangsdaten bei Bedarf anpassen):

```powershell
$env:NAO_SSH_PORT = "22"
$env:NAO_USER = "nao"
$env:NAO_PASSWORD = "your robot password"
$env:NAO_PYTHON3 = "C:\path\to\python.exe"
.\venv27\Scripts\python.exe .\src\nao-video-record.py
```

Wenn `NAO_PYTHON3` nicht gesetzt ist, wird unter Windows `py -3` für die Analyse verwendet. Der Computer muss den NAO sowohl über NAOqi als auch per SSH erreichen können; die Aufnahme wird nach `example-data` heruntergeladen.

Antworten Sie auf Englisch mit `yes` oder `no`. Der NAO prüft zunächst den Bildausschnitt. Wenn der ganze Körper samt Platz über dem Kopf nicht sichtbar ist, fragt er, ob er zurückfahren darf; bestätigen Sie das nur, wenn der Weg hinter ihm frei ist. Danach wählen Sie `ten seconds`, `twenty seconds`, `thirty seconds` oder `sixty seconds`. Führen Sie die gewünschte Bewegung während der Aufnahme aus. Nach der Analyse fragt der NAO, ob er die Bewegung abspielen soll. Derzeit werden Kopf- und Armbewegungen retargetet; Beinbewegungen sind standardmäßig deaktiviert.

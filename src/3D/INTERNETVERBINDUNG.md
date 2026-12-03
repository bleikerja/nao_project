# NAOs sicher über das Internet verbinden

Diese Anleitung beschreibt den Zugriff vom Computer auf einen NAO, wenn Computer und Roboter nicht im selben lokalen Netzwerk sind. Wenn du nur das LAN-Kabel durch WLAN ersetzen möchtest und beide Geräte am selben Router angemeldet sind, genügt normalerweise das lokale WLAN; dafür ist kein Internet-VPN nötig. Für den Zugriff aus einem anderen Netzwerk soll die Verbindung über ein **VPN** laufen. Eine direkte Freigabe der Roboterports ins öffentliche Internet ist nicht sicher und wird nicht empfohlen.

## Verbindungsprinzip

Der NAO muss nicht selbst direkt mit dem Internet erreichbar sein. Verbinde ihn am Standort des Roboters mit dem WLAN oder LAN eines Routers. Dieser Router oder ein anderes Gerät im Roboternetz stellt einen VPN-Zugang bereit. Der Computer verbindet sich mit diesem VPN und erreicht den NAO dann über dessen private LAN-Adresse oder eine intern geroutete VPN-Adresse:

```text
Computer (VPN-Client) ── verschlüsselter VPN-Tunnel ── Router/Gateway am NAO-Standort ── NAO
```

Für die Aufnahme und Wiedergabe benötigt das Programm diese TCP-Verbindungen:

- **9559 (NAOqi):** Steuerung und Wiedergabe der Bewegung.
- **22 (SSH/SFTP):** Zugriff auf die Aufnahme und Übertragung des Videos zum Computer. Falls SSH auf einem anderen Port konfiguriert ist, muss dieser verwendet werden.

## 1. VPN am Standort des Roboters einrichten

1. Richte auf dem Router oder einem dauerhaft laufenden Gateway **im selben Netzwerk wie der NAO** einen VPN-Server bzw. einen sicheren Remote-Zugang ein. Verwende eine vom Router unterstützte VPN-Lösung und folge dessen Herstelleranleitung.
2. Richte auf dem Computer den passenden VPN-Client ein und verbinde ihn mit diesem VPN.
3. Stelle sicher, dass der VPN-Client eine Route zum Netzwerk des NAO erhält. Bei einem Router-VPN ist üblicherweise die bereits zugewiesene private LAN-IP des Roboters erreichbar. Bei mehreren Robotern müssen alle benötigten Roboternetze geroutet werden.
4. Verwende für den NAO eine feste IP-Adresse oder eine DHCP-Reservierung, damit sich seine Adresse nicht unerwartet ändert. Bei Robotern an verschiedenen Standorten braucht jeder Standort einen passenden VPN-Zugang bzw. eine Route.

Die genaue Einrichtung hängt vom Router und dessen Firmware ab. Wenn der Router keinen VPN-Zugang unterstützt, kann ein dafür vorgesehenes Gateway im Roboternetz verwendet werden. **Leite stattdessen nicht die Ports 9559 oder 22 vom Internet direkt an den NAO weiter.**

## 2. Zugriff im VPN begrenzen

- Beschränke die VPN-Zugänge auf vertrauenswürdige Geräte und Benutzer.
- Erlaube in der Firewall den Zugriff auf TCP 9559 und TCP 22 nur von den benötigten VPN-Clients bzw. dem VPN-Subnetz zum NAO.
- Behandle Port 9559 als internen Steuerkanal und verwende ihn nur innerhalb des geschützten VPNs, nicht offen im Internet.
- Vermeide eine öffentliche Portfreigabe, UPnP-Freigabe oder direkte Internetverbindung zu diesen Roboterports.
- Ändere, falls auf dem NAO noch die Standard-Zugangsdaten gelten, das SSH-Passwort. Das Aufnahmeskript verwendet sonst standardmäßig Benutzer und Passwort `nao`; setze für abweichende Zugangsdaten vor dem Start `NAO_USER` und `NAO_PASSWORD` wie unten gezeigt.
- Der Videoclip wird auf den Computer übertragen. Achte darauf, dass Aufnahme und Speicherung nur mit Zustimmung der gefilmten Personen erfolgen.

## 3. Erreichbarkeit testen

Verbinde zuerst den Computer mit dem VPN. Prüfe danach in PowerShell, ob beide benötigten Ports auf der **privaten, über das VPN erreichbaren Adresse** des Roboters antworten. Ersetze die Beispieladresse durch die tatsächliche NAO-Adresse:

```powershell
Test-NetConnection 192.168.200.74 -Port 9559
Test-NetConnection 192.168.200.74 -Port 22
```

Bei beiden Prüfungen sollte `TcpTestSucceeded` den Wert `True` anzeigen. Ein erfolgreicher TCP-Test bestätigt nur, dass ein Dienst an diesem Port erreichbar ist; er bestätigt nicht die NAOqi-Funktion, Zugangsdaten oder die Videoaufnahme. Wenn ein Port fehlschlägt, prüfe zuerst VPN-Verbindung, Route, IP-Adresse und Firewall. Teste nicht durch eine öffentliche Portfreigabe.

## 4. Adressen im Projekt eintragen

Trage die über das VPN erreichbare Adresse des **Aufnahme-NAO** in `src\nao-video-record.py` bei `ROBOT_IP` ein. Der NAOqi-Port steht dort bei `PORT` und ist normalerweise `9559`:

```python
ROBOT_IP = "192.168.200.74"  # durch die private, über VPN erreichbare NAO-IP ersetzen
PORT = 9559
```

Trage in `src\3D\3_nao_make_moves.py` alle NAOs ein, die dieselbe Bewegung ausführen sollen. Wenn auch der Aufnahme-NAO die Bewegung ausführen soll, muss seine Adresse ebenfalls in der Liste stehen:

```python
PLAYBACK_ROBOT_IPS = ["192.168.200.74", "192.168.200.75"]
PORT = 9559
```

Die vorhandene Adresse `127.0.0.1` bezeichnet den eigenen Computer und ist nur passend, wenn dort ein lokaler Simulator läuft. Verwende für echte Roboter deren erreichbare private LAN- oder VPN-Adresse, nicht die öffentliche IP-Adresse des Internet-Routers.

Für den SSH-Zugang kann der Port sowie der Benutzer und das Passwort für das PowerShell-Fenster gesetzt werden:

```powershell
$env:NAO_SSH_PORT = "22"
$env:NAO_USER = "nao"
$env:NAO_PASSWORD = "HIER_DAS_NAO_PASSWORT_EINTRAGEN"
```

Das Aufnahmeprogramm liest diese Werte beim Start. Lege echte Passwörter nicht in einer geteilten Datei oder einem Commit ab.

## 5. Programm starten

Wenn VPN verbunden ist, beide Porttests erfolgreich sind und die Adressen in den Skripten stimmen, starte den Ablauf wie gewohnt aus dem Projektordner. `NAO_PYTHON3` muss auf die Python-3-Umgebung mit den Videoanalyse-Paketen zeigen:

```powershell
$env:NAO_PYTHON3 = "$PWD\.venv314\Scripts\python.exe"
& "$PWD\venv27\Scripts\python.exe" .\src\nao-video-record.py
```

Falls die Python-2.7-Umgebung anders heißt oder an einem anderen Ort liegt, passe nur den Interpreterpfad an. Für einzelne Schritte gilt dasselbe: Der Computer muss beim Zugriff auf den Roboter mit dem VPN verbunden sein.

## Sicherheit und Bewegungstest

VPN-Verbindungen können Verzögerungen oder kurze Aussetzer haben. Das Skript startet die Playback-Aufrufe parallel, garantiert aber keine exakt gleichzeitige Bewegung. Teste zunächst mit einem Roboter, niedriger Geschwindigkeit und freiem Bewegungsbereich. Halte eine Möglichkeit bereit, die Roboterbewegung sicher anzuhalten. Bei Verbindungsproblemen während der Wiedergabe nicht wiederholt starten, ohne zuerst den Zustand aller Roboter zu prüfen.
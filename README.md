# Bahn frei – Trainingsplaner

Persönliche Trainingspläne wie bei Sworkit: Profil (Ziel, Level, Ausrüstung, Zeit) → 4-Wochen-Plan, Schnell-Workouts, eigene Workouts und eigene Übungen, Intervall-Timer mit Ansagen und Verlauf.

Die App läuft als installierbare Web-App unter **https://enviroimmo.github.io/training/** und gleicht ihre Daten zwischen Tablet und PC über OneDrive ab. Eine zweite Fassung läuft als Claude-Artefakt.

## Einrichtung (einmalig)

1. **GitHub Pages einschalten:** Im Repository **Settings → Pages**, unter *Build and deployment* Source **Deploy from a branch**, Branch **main**, Ordner **/ (root)** → **Save**. Nach 1–2 Minuten ist die App unter der Adresse oben erreichbar.
2. **Microsoft Entra:** Eigene App-Registrierung **„Trainings-App“** (nur Mandant enviro.immo), Plattform **Single-Page-Anwendung** mit der Umleitungs-URI `https://enviroimmo.github.io/training/`, API-Berechtigungen Microsoft Graph (delegiert) **Files.ReadWrite**, **offline_access**, **User.Read** mit Administratorzustimmung. Kein Geheimnis nötig. Die Anwendungs-ID steht in `config.js`. Die Begehungs-App hat ihre eigene Registrierung, beide Apps sind unabhängig.
3. **Installieren:**
   - **Windows (Edge oder Chrome):** Adresse öffnen, in der Adressleiste auf „App installieren“ klicken.
   - **Android-Tablet (Chrome):** Adresse öffnen, Menü **⋮ → App installieren**.
4. In der App oben rechts auf **„OneDrive verbinden“** tippen und mit dem enviro.immo-Konto anmelden. Auf beiden Geräten dasselbe Konto verwenden.
5. **Daten aus der Claude-Fassung übernehmen:** Dort im **Verlauf** auf **„Daten kopieren“** tippen, dann hier im **Verlauf** unter **„Abgleich und Sicherung“** auf **„Aus der Claude-Fassung einfügen“** tippen, einfügen und **„Übernehmen“**.

## So funktioniert der Abgleich

- Alle Daten liegen zuerst auf dem Gerät, die App läuft auch ohne Internet.
- Mit Internet gleicht die App nach jeder Änderung, beim Öffnen und alle zwei Minuten mit der Datei `Trainings-App/bahnfrei-daten.json` in deinem OneDrive ab (bitte nicht von Hand ändern).
- Ändern PC und Tablet verschiedene Dinge, bleiben beide Änderungen erhalten. Bei demselben Workout gewinnt die zuletzt gespeicherte Fassung. Gelöschtes bleibt gelöscht.
- Den Status siehst du oben rechts. Antippen startet einen Abgleich oder die Anmeldung.
- Microsoft begrenzt die Anmeldung solcher Web-Apps auf 24 Stunden. Die App erneuert sie selbst, sobald sie mit Internet geöffnet wird (kurz zu Microsoft und zurück, ohne Eingabe). Bei der ersten Anmeldung „Angemeldet bleiben?“ mit **Ja** beantworten.
- **Sicherung:** Im Verlauf unter „Abgleich und Sicherung“ als Datei herunterladen und wieder einlesen. Beim Einlesen wird zusammengeführt, nichts überschrieben.

## Stimme

Auswahl, Tempo und Tonhöhe unter **Heute → Stimme & Ansagen**.

- **Azure-Stimme (empfohlen):** natürliche Stimmen aus der eigenen Azure-Speech-Ressource (Tarif Free F0). Unter „Azure-Stimme“ Schlüssel 1 und Region (z. B. `westeurope`) eintragen, „Verbinden“, Stimme wählen. Der Schlüssel wird nur einmal eingetragen: Über den OneDrive-Abgleich bekommen die anderen Geräte Schlüssel, Region und Stimme automatisch (Feld `azure` in `bahnfrei-daten.json`). In die Sicherungsdatei und ins Repository kommt er nicht. Jede Ansage wird einmal von Azure geholt und im Gerät gespeichert (Cache `bfvoice-1`), beim Start eines Workouts werden seine Ansagen vorab geholt; danach geht es auch offline. Ist eine Ansage nach 2,5 s nicht da, spricht einmal die Gerätestimme.
- **Gerätestimme:** Web Speech des Browsers. Am natürlichsten klingen die mit ★ markierten, unter Windows in Edge zum Beispiel „Katja“ oder „Conrad“ (Online, Natural).

## Aufbau

| Pfad | Inhalt |
| --- | --- |
| `src/app.html` | die App (beide Fassungen) |
| `src/azure.js` | Azure-Stimmen: Einrichtung, Stimmenliste, Abruf, Zwischenspeicher, Wiedergabe |
| `src/sync.js` | Export/Import, Zusammenführen, OneDrive-Anmeldung (PKCE) und -Abgleich, Installieren, Bereich „Abgleich und Sicherung“ |
| `static/` | Service Worker, Manifest, Symbole, Vorlage für `config.js` |
| `build.py` | baut `index.html`, `sw.js`, `manifest.webmanifest`, `icons/` (installierbare App) und `build/artifact.html` (Claude-Fassung) |
| `config.js` | OneDrive-Registrierung der laufenden App (wird beim Bauen nicht überschrieben) |
| `tests/` | Browser-Tests mit Playwright |

```bash
python3 build.py
python3 tests/test_pwa.py          # Start, offline, Anmeldung, Abgleich zweier Geräte, Übernahme
python3 tests/artifact_run.py      # Claude-Fassung: Timer, Speichern, Verlauf
python3 tests/artifact_rounds.py   # eigene Workouts mit Übungszeit je Runde
python3 tests/test_azure.py        # Azure-Stimme (Azure simuliert)
python3 tests/gen_check.py         # Plan-Generator über alle Profile
```

Jeder Push auf `main` ist sofort online (GitHub Pages). Die App holt die neue Version beim nächsten Start mit Internet.

# Hinweise für Claude

- Nutzer: Manuel Hein (enviro.immo). Oberfläche, Texte und Antworten auf Deutsch; Code-Kommentare auf Englisch.
- Quelle der Wahrheit ist `src/` (und `static/`). `index.html`, `sw.js`, `manifest.webmanifest`, `icons/` im Wurzelordner und `build/` erzeugt `python3 build.py`; nie von Hand ändern. `config.js` ist die Einrichtung der laufenden App und bleibt erhalten.
- Ablauf jeder Änderung: in `src/` ändern → `python3 build.py` → Tests (`python3 tests/test_pwa.py`, `python3 tests/artifact_run.py`, `python3 tests/artifact_rounds.py`, `python3 tests/test_azure.py`, `python3 tests/gen_check.py`) → direkt auf `main` committen und pushen. Ein Push ist sofort online (GitHub Pages aus `main`, Wurzelordner).
- Die Claude-Fassung (`build/artifact.html`) wird als Artefakt veröffentlicht (Slug `042a9127-d7b9-4a37-8113-17f2f261c394`, Fähigkeiten db, user, ui, tts).
- Datenkompatibilität: nur ergänzen, keine Schlüssel umbenennen. localStorage-Schlüssel beginnen mit `bahnfrei.` (gleicher Ursprung wie die Begehungs-App unter enviroimmo.github.io). Ids von Übungen bleiben fest (gespeicherte Workouts verweisen darauf).
- Anmeldung: eigene Entra-Registrierung „Trainings-App“ (Client-ID in `config.js`), getrennt von der Begehungs-App.
- Azure-Stimme (`src/azure.js`, nur installierbare App): Schlüssel, Region und Stimme in `bahnfrei.azure`, über die OneDrive-Datei (Feld `azure`, neuere `upd` gewinnt, Entfernen als `removed`) auf alle Geräte; nie in die Sicherungsdatei; Ansagen im Cache `bfvoice-1`. Ansagetexte zentral in `phrase()`.
- Abgleich: eine Datei `Trainings-App/bahnfrei-daten.json` in OneDrive; je Eintrag gewinnt das neuere `upd`, Löschungen als Grabsteine in `tomb`, Profil und Plan über `meta`. Hochladen mit If-Match (eTag).

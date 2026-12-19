# Etap 1 — uruchomienie na Windows (CPU, bez Dockera)

> Instalujemy tylko darmowe zależności. `faster-whisper` przy pierwszym uruchomieniu pobierze darmowy model z internetu.

## 1. Przygotowanie środowiska

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Alternatywa CMD:

```bat
py -3.11 -m venv .venv
.\.venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
```

FFmpeg musi być w `PATH` (potrzebny m.in. do pracy z MKV/MOV przez biblioteki audio). Sprawdzenie:

```powershell
ffmpeg -version
```

## 2. Konfiguracja

```powershell
Copy-Item config.example.yaml config.yaml
```

Domyślnie język jest wykrywany automatycznie (`language.mode: auto`). Nie ustawiamy polskiego na siłę. Aby wymusić język:

```yaml
language:
  mode: manual
  manual_code: en   # np. en, pl, es, de
```

## 3. Uruchomienie

Najprościej (PowerShell z katalogu repo):

```powershell
.\scripts\run_pipeline.ps1 -Input "C:\Videos\prezentacja.mp4"
```

Folder z wieloma plikami:

```powershell
.\scripts\run_pipeline.ps1 -Input "C:\Videos\podcasty" -TopK 3 -MinSeconds 20 -MaxSeconds 45
```

Bez kopiowania plików do `work/input_imported` (użyj oryginalnych ścieżek):

```powershell
.\scripts\run_pipeline.ps1 -Input "C:\Videos\prezentacja.mp4" -NoCopy
```

Wymuszenie języka angielskiego z wiersza poleceń:

```powershell
.\scripts\run_pipeline.ps1 -Input "C:\Videos\prezentacja.mp4" -Language en
```

Model szybki (mniej dokładny) na słabszym CPU:

```powershell
.\scripts\run_pipeline.ps1 -Input "C:\Videos\prezentacja.mp4" -Model tiny -ComputeType int8
```

Bezpośrednio przez Python:

```powershell
$env:PYTHONPATH=".\src"
python .\scripts\transcribe_local.py --config config.yaml --input "C:\Videos\prezentacja.mp4"
```

## 4. Wyniki

Dla każdego pliku w `output/<nazwa_pliku>/` powstaną:

- `<nazwa>.srt` — napisy,
- `<nazwa>.json` — transkrypcja z timestampami segmentów i słów (gdy Whisper je zwróci) oraz wykrytym językiem,
- `<nazwa>.highlights.json` — propozycje ciekawych fragmentów (start/end/duration/score).

W `output/manifest.json` jest zbiorczy raport plus błędy.

## 5. Testy

```powershell
$env:PYTHONPATH=".\src"
python -m unittest discover -s tests -v
```

## 6. Częste błędy

- **`Config file not found`** — skopiuj `config.example.yaml` do `config.yaml`.
- **`Input path not found`** — zła ścieżka w `--input` lub `paths.input_dir` w `config.yaml`.
- **`Unsupported file type`** — obsługiwane są tylko `.mp4`, `.mov`, `.mkv`.
- **`No module named faster_whisper`** — zainstaluj zależności z `requirements.txt`.
- **`language.mode is 'manual' but language.manual_code is empty`** — ustaw kod języka lub wróć do `auto`.
- **Model download** — pierwsze uruchomienie wymaga internetu; potem model jest lokalny.

Transkrypcja domyślnie prosi faster-whisper o `word_timestamps=True`. JSON zachowuje dotychczasowe pola segmentów (`start`, `end`, `text`) i dodaje opcjonalną tablicę `words` z `start`, `end`, `text` oraz `probability`. Jeśli backend nie zwróci słów, pole `words` jest pomijane, więc starszy format pozostaje poprawny. Testy używają mocka faster-whisper — nie potwierdzają jakości ani szybkości rzeczywistej transkrypcji.

Etap 1 nie pobiera z Twitcha i nie publikuje na TikToku.

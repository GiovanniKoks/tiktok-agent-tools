# tiktok-agent-tools

Zestaw darmowych narzędzi (Windows, CPU) do przygotowywania krótkich filmów TikTok 9:16 bez watermarków.

## Cel
- Wyszukiwanie/import legalnych materiałów źródłowych.
- Wybór ciekawych fragmentów (hook w pierwszych 1–3 s).
- Montaż pionowy 9:16 z napisami.
- Przygotowanie paczki publikacyjnej (wideo + opis + hashtagi + raport).
- Obsługa kampanii z różnych platform (np. Whop i inne) — bez ograniczenia do jednego kraju/języka.

## Priorytety projektu
- **Windows + CPU** (bez wymagania GPU).
- **Brak Dockera**.
- **Brak watermarków**.
- **Brak płatnych abonamentów/usług**.
- Tylko materiały, do których masz prawa lub wyraźną zgodę.

## Etap 1
Działa import lokalnych plików `.mp4`, `.mov`, `.mkv`, automatyczne wykrywanie języka (lub ręczne ustawienie), transkrypcja przez `faster-whisper` na CPU (`int8`), zapis plików `SRT`/`JSON` oraz propozycje ciekawych fragmentów z konfigurowalną długością klipów.

Szczegóły uruchomienia: [`docs/ETAP1_WINDOWS.md`](docs/ETAP1_WINDOWS.md).

## Etap 2 (ta wersja)
`AI Clip Finder` czyta transkrypcję JSON z Etapu 1 (z znacznikami czasu) i wybiera najlepsze krótkie fragmenty. Obecnie używa deterministycznej heurystyki tekstowej z opcjonalnymi sygnałami audio (cisza/głośność), z jawnie opisanym interfejsem na przyszły lokalny model AI. Nie rozpoznaje emocji z obrazu, mimiki ani twarzy.

Szczegóły i przykłady: [`docs/ETAP2_WINDOWS.md`](docs/ETAP2_WINDOWS.md).

## Integracje open source
Decyzja i plan integracji Open Clipper, PySceneDetect oraz ocena Cutroom/ClippyMe: [docs/OPEN_SOURCE_INTEGRATION.md](docs/OPEN_SOURCE_INTEGRATION.md). Integracje pozostają opcjonalne; obecny pipeline działa niezależnie.

## Etap 3
Renderer FFmpeg generuje klipy 9:16, obsługuje trim i opcjonalne napisy SRT/ASS. Dostępne jest też opcjonalne wykrywanie granic scen. Szczegóły: [docs/ETAP3_RENDER_WINDOWS.md](docs/ETAP3_RENDER_WINDOWS.md).

## Etap 4
Dodano opcjonalne wykrywanie twarzy YuNet/OpenCV i planowanie kadru 9:16 wokół twarzy. Nie jest to jeszcze śledzenie aktywnego mówcy ani płynny crop w całym filmie. Szczegóły: [docs/ETAP4_FACE_FRAMING.md](docs/ETAP4_FACE_FRAMING.md).

## Smart Zoom (w budowie)\nModuł `render.zoom` planuje stabilne okna kadru 9:16 na podstawie punktów zainteresowania ze znacznikami czasu, z kontrolowanym przybliżeniem i wygładzaniem ruchu. To warstwa planowania — nie wykrywa jeszcze samodzielnie obiektów w gameplayu i nie jest jeszcze podłączona do renderera FFmpeg. Szczegóły: [docs/SMART_ZOOM.md](docs/SMART_ZOOM.md).\n

## Struktura (plan)
```text
.
├─ config.example.yaml
├─ requirements.txt
├─ README.md
├─ .gitignore
├─ docs/                 # workflow, checklista prawna, raporty
├─ scripts/              # entrypointy (PowerShell/Python)
│  ├─ transcribe_local.py
│  ├─ find_clips.py
│  ├─ run_pipeline.ps1
│  ├─ run_pipeline.bat
│  ├─ run_clip_finder.ps1
│  └─ run_clip_finder.bat
├─ src/
│  └─ tiktok_agent_tools/
│     ├─ config.py
│     ├─ ingest/         # import lokalnych materiałów
│     ├─ transcribe/     # transkrypcja i napisy (SRT/JSON)
│     ├─ highlights/     # wybór fragmentów (Etap 1: propozycje)
│     ├─ clip_finder/    # AI Clip Finder (Etap 2: heurystyka + seam pod model)
│     ├─ render/         # render 9:16 + napisy (Etap 3)
│     ├─ metadata/       # opis, hashtagi, hook (Etap 4)
│     └─ qa/              # kontrola jakości (Etap 5)
├─ tests/                # testy jednostkowe etapów i fixtures JSON
├─ templates/            # szablony opisów/hashtagów
└─ work/                 # pliki robocze (ignorowane)
```

## Wymagania (darmowe)
- Windows 10/11
- Python 3.11+ (zalecane)
- FFmpeg (osobna binarka, zainstalowana lokalnie i dostępna w `PATH`) — to nie to samo co pakiet `ffmpeg-python` z `requirements.txt` (to tylko wrapper Pythona)
- (opcjonalnie) yt-dlp do pobierania **tylko dozwolonych** materiałów
- Przy pierwszym uruchomieniu `faster-whisper` pobierze model automatycznie (darmowy) — potrzebne jednorazowe połączenie z internetem i miejsce na dysku

### Instalacja FFmpeg (Windows) i dodanie do PATH
1. Pobierz darmowy build FFmpeg dla Windows (np. wydanie „essentials”).
2. Rozpakuj archiwum, np. do `C:\ffmpeg`.
3. Dodaj folder `bin` do zmiennej środowiskowej `PATH` (np. `C:\ffmpeg\bin`):
   - `Start` → wpisz „Zmienne środowiskowe” → „Edytuj zmienne środowiskowe systemu” → „Zmienne środowiskowe” → w sekcji `Path` dodaj `C:\ffmpeg\bin`.
4. Otwórz **nowe** okno terminala i sprawdź:
   ```powershell
   ffmpeg -version
   ```

## Szybki start (Windows / PowerShell / CMD)
> Etap 1 wymaga zależności z `requirements.txt`.

1. Sklonuj repo i wejdź do folderu.
2. Utwórz środowisko:
   ```powershell
   py -3.11 -m venv .venv
   ```
3. Aktywuj środowisko (wybierz jedną opcję):
   - **PowerShell (zalecane, z obejściem ExecutionPolicy tylko dla tej sesji):**
     ```powershell
     Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
     .\.venv\Scripts\Activate.ps1
     ```
   - **CMD (alternatywa):**
     ```bat
     .\.venv\Scripts\activate.bat
     ```
4. Zainstaluj zależności:
   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```
5. Skopiuj konfigurację:
   ```powershell
   Copy-Item config.example.yaml config.yaml
   ```
6. Uruchom pipeline:
   ```powershell
   .\scripts\run_pipeline.ps1 -Input "C:\Videos\prezentacja.mp4"
   ```
7. Znajdź najlepsze fragmenty z wygenerowanej transkrypcji JSON:
   ```powershell
   .\scripts\run_clip_finder.ps1 -Transcript ".\work\output\transkrypcja.json" -TopK 3
   ```

## Język (auto-detect + ręczne ustawienie)
- **Jedyne źródło ustawień języka:** sekcja `language` w `config.yaml`.
- **Domyślnie:** `language.mode: auto` — język jest wykrywany automatycznie na podstawie materiału i wymagań konkretnej kampanii.
- **Ręcznie:** użytkownik lub wymagania kampanii mogą ustawić `language.mode: manual` i podać kod w `language.manual_code` (np. `en`, `pl`, `es`, `de`).
- **Zakres (`language.apply_to`):** transkrypcja, napisy, opisy/metadane i teksty w filmie.
- System obsługuje kampanie z różnych platform (np. Whop i inne) i nie jest ograniczony do jednego języka ani kraju.

## Plan pipeline (kolejne etapy)
1. **[x] Ingest + Transcribe** – import `.mp4/.mov/.mkv`, transkrypcja CPU do SRT/JSON, propozycje fragmentów.
2. **[x] AI Clip Finder** – wybór fragmentów z transkrypcji ze znacznikami czasu, deduplikacja, uzasadnienia, język z pliku.
3. [ ] **Render** – eksport pionowy 1080x1920, napisy, normalizacja audio.
4. [ ] **Metadata** – opis, hashtagi, hook, raport paczki.
5. [ ] **QA** – kontrola techniczna i checklista przed publikacją.

## Zasady legalności i jakości (obowiązkowe)
- Używaj wyłącznie materiałów: własnych, na licencji pozwalającej na reuse, lub z pisemną/wyraźną zgodą.
- Nie usuwaj cudzych znaków wodnych; nie dodawaj własnych watermarków.
- Zapisuj źródło i licencję/zgodę w raporcie do każdego klipu.
- Przed publikacją sprawdź: prawa, jakość audio/wideo, czytelność napisów, brak wrażliwych treści.
- Publikuj tylko, gdy masz wymagane uprawnienia do konta/kampanii.

## Status
- [x] Etap 0: struktura + pliki bazowe
- [x] Etap 1: import + transkrypcja + propozycje fragmentów
- [x] Etap 2: AI Clip Finder (heurystyka tekstowa/audio, deduplikacja, interfejs pod model lokalny)
- [x] Etap 3: render 9:16
- [ ] Etap 4: metadane
- [x] Etap 5: podstawowe QA techniczne (ffprobe)


## Etap 5 — techniczne QA klipu

Po renderowaniu można sprawdzić lokalnie wymiary, kodeki, czas trwania i obecność audio przez FFprobe:

```powershell
python scripts/qa_clip.py --input ".\\work\\output\\clip.mp4" --expected-duration 30 --require-audio
```

Domyślnie oczekiwany jest H.264, 1080x1920 i poprawny czas trwania. Ten test nie ocenia treści, czytelności napisów, jakości obrazu ani praw do materiału — te elementy nadal wymagają osobnej kontroli.

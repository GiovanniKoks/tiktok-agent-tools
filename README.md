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

## Smart Zoom (planowanie kadru)
Moduł `render.zoom` planuje stabilne okna kadru 9:16 na podstawie punktów zainteresowania ze znacznikami czasu, z kontrolowanym przybliżeniem i wygładzaniem ruchu. To warstwa planowania — nie wykrywa jeszcze samodzielnie obiektów w gameplayu i nie jest jeszcze podłączona do renderera FFmpeg. Szczegóły: [docs/SMART_ZOOM.md](docs/SMART_ZOOM.md).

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

## Plan pipeline i rzeczywisty zakres
1. **[x] Import i transkrypcja** – lokalne pliki, transkrypcja CPU oraz eksport SRT/JSON; dostępne są także znaczniki czasu słów, jeśli model je zwróci.
2. **[x] AI Clip Finder (heurystyczny)** – propozycje fragmentów na podstawie transkrypcji i opcjonalnych sygnałów audio, deduplikacja oraz uzasadnienia. To nie jest jeszcze model generatywny analizujący obraz ani pełne rozumienie kontekstu.
3. **[x] Renderer bazowy** – FFmpeg, eksport 9:16, przycinanie oraz opcjonalne napisy SRT/ASS. Funkcja `word_segments_to_ass` generuje napisy ASS z czasami poszczególnych słów (Karaoke), zachowując przerwy w wypowiedzi; plik ASS można przekazać rendererowi. Automatyczne tworzenie ASS bezpośrednio z transkrypcji JSON przez CLI nie jest jeszcze podłączone, a końcową synchronizację trzeba zweryfikować na wyrenderowanym materiale.
4. **[~] Metadane klipu** – w PR #13 rozwijane są tytuł, podsumowanie i poziom pewności oparte na transkrypcji. Obecna metoda jest ekstrakcyjna i zachowawcza, nie jest pełnym generowaniem marketingowego copy ani automatycznym tłumaczeniem.
5. **[x] Podstawowe QA techniczne** – kontrola parametrów pliku przez FFprobe. Nie zastępuje oceny treści, praw, czytelności napisów ani jakości montażu.
6. **[ ] Automatyczne dzielenie historii** – nie jest jeszcze zaimplementowane. Pojedynczy klip ma być domyślny; podział na Part 1/Part 2 tylko dla dłuższej, spójnej historii, gdy oba fragmenty mają sensowną wartość samodzielną.

## Zasady legalności i jakości (obowiązkowe)
- Używaj wyłącznie materiałów: własnych, na licencji pozwalającej na reuse, lub z pisemną/wyraźną zgodą.
- Nie usuwaj cudzych znaków wodnych; nie dodawaj własnych watermarków.
- Zapisuj źródło i licencję/zgodę w raporcie do każdego klipu.
- Przed publikacją sprawdź: prawa, jakość audio/wideo, czytelność napisów, brak wrażliwych treści.
- Publikuj tylko, gdy masz wymagane uprawnienia do konta/kampanii.

## Status projektu
- [x] Fundament projektu i konfiguracja
- [x] Import oraz transkrypcja lokalna
- [x] Heurystyczny Clip Finder
- [x] Podstawowy renderer 9:16 i obsługa napisów
- [x] Podstawowe QA techniczne FFprobe
- [~] Metadane klipów — rozwój w PR #13; funkcjonalność pozostaje ekstrakcyjna i wymaga dalszej walidacji
- [ ] Konserwatywne wykrywanie historii nadających się do podziału na części

Status oznacza dostępność bazowego modułu, a nie gotowość kompletnego, bezobsługowego pipeline'u publikacyjnego. Integracje między etapami i wynik końcowy nadal wymagają testów.



## Etap 5 — techniczne QA klipu

Po renderowaniu można sprawdzić lokalnie wymiary, kodeki, czas trwania i obecność audio przez FFprobe:

```powershell
python scripts/qa_clip.py --input ".\\work\\output\\clip.mp4" --expected-duration 30 --require-audio
```

Domyślnie oczekiwany jest H.264, 1080x1920 i poprawny czas trwania. Ten test nie ocenia treści, czytelności napisów, jakości obrazu ani praw do materiału — te elementy nadal wymagają osobnej kontroli.

# ZENTRYX AI — tiktok-agent-tools

**ZENTRYX AI** to rozwijany, lokalny asystent do przerabiania długich nagrań na krótkie materiały wideo (TikTok, Reels, Shorts). Ma pomóc przejść od surowego nagrania do wybranych fragmentów, pionowego klipu z napisami i materiałów tekstowych do publikacji — bez obowiązkowego płatnego API, chmury ani GPU.

Projekt jest budowany przede wszystkim pod Windows i słabsze komputery z CPU. Nazwa repozytorium pozostała techniczna; docelowym produktem jest ZENTRYX AI.

## Do czego ma służyć ZENTRYX AI

Użytkownik wskazuje własne nagranie lub materiał, do którego ma prawa. ZENTRYX analizuje transkrypcję, proponuje fragmenty, pomaga przygotować pionowy montaż i generuje dane potrzebne do publikacji. Docelowy przepływ wygląda tak:

1. **Import materiału** — przyjęcie lokalnego pliku wideo.
2. **Transkrypcja** — rozpoznanie mowy, języka i znaczników czasu; eksport tekstu do JSON/SRT.
3. **AI Clip Finder** — wyszukanie samodzielnych, ciekawych momentów: mocnego początku, pytania z odpowiedzią, puenty, zaskoczenia, konfliktu, humoru lub rozwiązania historii. Wynik zawiera punktację i uzasadnienie, żeby można było ocenić wybór.
4. **Kadrowanie 9:16** — przygotowanie pionowego obrazu. Docelowo kadr ma podążać za istotną osobą lub elementem zamiast zawsze ucinać środek obrazu.
5. **Napisy** — dodanie SRT/ASS, w tym napisów karaoke podświetlających aktualnie wypowiadane słowo, jeśli transkrypcja ma timestampy słów.
6. **Render** — wycięcie wskazanego fragmentu i eksport MP4 w formacie pionowym.
7. **Metadane** — przygotowanie tytułu, podsumowania, hooka i propozycji tekstu/hashtagów na podstawie treści klipu.
8. **Kontrola jakości** — sprawdzenie parametrów pliku i przygotowanie materiału do ręcznej weryfikacji przed publikacją.

To jest docelowy kierunek produktu, a nie deklaracja, że wszystkie kroki są już w pełni zautomatyzowane. Aktualny stan i ograniczenia poszczególnych modułów opisano niżej.

## Smart Zoom i inteligentne kadrowanie

Smart Zoom ma rozwiązać problem poziomych nagrań przerabianych na pionowe 9:16. Zamiast trzymać kadr na środku, system ma utrzymywać ważny obiekt w polu widzenia, płynnie przesuwać kadr i przybliżać obraz, kiedy ma to sens.

W repozytorium istnieje już **planner Smart Zoom**: przyjmuje punkty zainteresowania z pozycją, czasem, pewnością detekcji i ważnością, a następnie wylicza stabilne okna kadru z limitem zoomu i wygładzaniem ruchu. Jest też opcjonalny moduł śledzenia twarzy YuNet/OpenCV w całym filmie i animowanego cropu w rendererze FFmpeg. Downloader pobiera przypięty model i weryfikuje SHA-256.

**Smart Zoom ma już opcjonalną integrację face tracking z rendererem FFmpeg.** YuNet wykrywa twarz, Lucas–Kanade śledzi jej pozycję między detekcjami, a renderer płynnie przesuwa pionowy kadr. Zoom pozostaje stały w obrębie klipu; nie jest to rozpoznawanie aktywnego mówcy ani detekcja obiektów gameplayowych. Szczegóły: [docs/SMART_ZOOM.md](docs/SMART_ZOOM.md) i [docs/ETAP4_FACE_FRAMING.md](docs/ETAP4_FACE_FRAMING.md).

## Czym ZENTRYX nie jest (jeszcze)

- Nie jest obecnie bezobsługowym botem, który sam pobiera dowolne filmy z internetu i publikuje je na TikToku.
- Nie publikuje automatycznie na kontach społecznościowych ani nie przechowuje haseł/sesji.
- Clip Finder używa obecnie heurystyk tekstowych, a nie pełnego modelu rozumiejącego obraz, głos i kontekst.
- Nie ma jeszcze kompletnego śledzenia aktywnego mówcy ani obiektów w czasie.
- Propozycje metadanych wymagają sprawdzenia; nie są gwarancją viralowego wyniku.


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
Renderer FFmpeg generuje klipy 9:16, obsługuje trim i opcjonalne napisy SRT/ASS. Dostępne jest też opcjonalne wykrywanie granic scen. Szczegóły: [docs/ETAP3_RENDER_WINDOWS.md](docs/ETAP3_RENDER_WINDOWS.md). Zintegrowane uruchomienie renderera po transkrypcji i Clip Finder opisano w [docs/ZENTRYX_PIPELINE_WINDOWS.md](docs/ZENTRYX_PIPELINE_WINDOWS.md).

## Etap 4
Dodano opcjonalne śledzenie twarzy YuNet + Lucas–Kanade optical flow oraz płynne przesuwanie kadru 9:16 w FFmpeg. Poziom zoomu jest stały w obrębie klipu. Nie jest to śledzenie aktywnego mówcy. Model można pobrać i zweryfikować poleceniem `python scripts/download_face_model.py`. Szczegóły: [docs/ETAP4_FACE_FRAMING.md](docs/ETAP4_FACE_FRAMING.md).

## Smart Zoom (planowanie kadru)
Moduł `render.zoom` planuje stabilne okna kadru 9:16 na podstawie punktów zainteresowania ze znacznikami czasu, z kontrolowanym przybliżeniem i wygładzaniem ruchu. W pipeline jest już podłączony do opcjonalnego trackera twarzy i renderera FFmpeg. Automatyczne wykrywanie celownika, przeciwników i zdarzeń gameplayowych pozostaje poza zakresem obecnego trackera. Szczegóły: [docs/SMART_ZOOM.md](docs/SMART_ZOOM.md).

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
│     ├─ clip_finder/    # AI Clip Finder i metadata.py dla tytułów/podsumowań
│     ├─ render/         # render 9:16 + napisy (Etap 3)
│     └─ qa/             # kontrola jakości (Etap 5)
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

## Aplikacja desktopowa Windows (nowość)

Możesz uruchomić ZENTRYX w prostym oknie zamiast wpisywać komendy ręcznie. Po instalacji Python 3.11+ i FFmpeg kliknij dwukrotnie `ZENTRYX_START.bat`, wybierz film i ustaw liczbę oraz długość klipów. Szczegóły: [docs/ZENTRYX_DESKTOP.md](docs/ZENTRYX_DESKTOP.md).

**Opcjonalne inteligentne kadrowanie:** zainstaluj `python -m pip install -r requirements-face.txt`, pobierz model YuNet ONNX z OpenCV Zoo i wskaż go w polu „Model twarzy”. ZENTRYX śledzi wtedy twarz i przesuwa pionowy kadr za osobą. Bez modelu działa standardowe kadrowanie centralne. Instrukcja: [docs/ETAP4_FACE_FRAMING.md](docs/ETAP4_FACE_FRAMING.md).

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
6. Uruchom pełny pipeline (transkrypcja → Clip Finder → render 9:16 → QA):
   ```powershell
   .\scripts\run_pipeline.ps1 -Input "C:\Videos\prezentacja.mp4"
   ```
   Wyniki znajdziesz w `output/<nazwa_wideo>/clips/`, a raport zbiorczy w `output/zentryx_manifest.json`. Dokumentacja: [`docs/ZENTRYX_PIPELINE_WINDOWS.md`](docs/ZENTRYX_PIPELINE_WINDOWS.md).

   Jeśli chcesz tylko wygenerować transkrypcję i propozycje bez renderowania, dodaj `-SkipRender`.
   `-Overwrite` pozwala zastąpić istniejące pliki wynikowe.

## Język (auto-detect + ręczne ustawienie)
- **Jedyne źródło ustawień języka:** sekcja `language` w `config.yaml`.
- **Domyślnie:** `language.mode: auto` — język jest wykrywany automatycznie na podstawie materiału i wymagań konkretnej kampanii.
- **Ręcznie:** użytkownik lub wymagania kampanii mogą ustawić `language.mode: manual` i podać kod w `language.manual_code` (np. `en`, `pl`, `es`, `de`).
- **Zakres (`language.apply_to`):** transkrypcja, napisy, opisy/metadane i teksty w filmie.
- System obsługuje kampanie z różnych platform (np. Whop i inne) i nie jest ograniczony do jednego języka ani kraju.

## Plan pipeline i rzeczywisty zakres
1. **[x] Import i transkrypcja** – lokalne pliki, transkrypcja CPU oraz eksport SRT/JSON; dostępne są także znaczniki czasu słów, jeśli model je zwróci.
2. **[x] AI Clip Finder (heurystyczny)** – propozycje fragmentów na podstawie transkrypcji i opcjonalnych sygnałów audio, deduplikacja oraz uzasadnienia. To nie jest jeszcze model generatywny analizujący obraz ani pełne rozumienie kontekstu.
3. **[x] Renderer bazowy** – FFmpeg, eksport 9:16, przycinanie oraz opcjonalne napisy SRT/ASS. Renderer CLI obsługuje `--word-captions-json`: generuje plik ASS karaoke bezpośrednio z timestampów słów w JSON transkrypcji Etapu 1, przycina je do zakresu klipu i wypala napisy w MP4. Plik `.ass` jest zapisywany obok wyniku MP4; końcową synchronizację i wygląd trzeba zweryfikować na wyrenderowanym materiale.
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

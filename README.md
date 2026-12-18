# tiktok-agent-tools

Zestaw darmowych narzędzi (Windows, CPU) do przygotowywania krótkich filmów TikTok 9:16 bez watermarków.

## Cel
- Wyszukiwanie/import legalnych materiałów źródłowych.
- Wybór ciekawych fragmentów (hook w pierwszych 1–3 s).
- Montaż pionowy 9:16 z napisami.
- Przygotowanie paczki publikacyjnej (wideo + opis + hashtagi + raport).

## Priorytety projektu
- **Windows + CPU** (bez wymagania GPU).
- **Brak Dockera**.
- **Brak watermarków**.
- **Brak płatnych abonamentów/usług**.
- Tylko materiały, do których masz prawa lub wyraźną zgodę.

## Etap 0 (ta wersja)
Podstawowa struktura repo i pliki konfiguracyjne. Kolejne etapy dodadzą skrypty pipeline.

## Struktura (plan)
```text
.
├─ config.example.yaml
├─ requirements.txt
├─ README.md
├─ .gitignore
├─ docs/                 # workflow, checklista prawna, raporty
├─ scripts/              # entrypointy (PowerShell/Python)
├─ src/
│  └─ tiktok_agent_tools/
│     ├─ ingest/         # import/pobranie dozwolonych materiałów
│     ├─ transcribe/     # transkrypcja i napisy (SRT/JSON)
│     ├─ highlights/     # wybór fragmentów
│     ├─ render/         # render 9:16 + napisy (FFmpeg)
│     ├─ metadata/       # opis, hashtagi, hook
│     └─ qa/              # kontrola jakości
├─ templates/            # szablony opisów/hashtagów
└─ work/                 # pliki robocze (ignorowane)
```

## Wymagania (darmowe)
- Windows 10/11
- Python 3.11+ (zalecane)
- FFmpeg (zainstalowany lokalnie i dostępny w `PATH`)
- (opcjonalnie) yt-dlp do pobierania **tylko dozwolonych** materiałów

## Szybki start (Windows / PowerShell)
> Etap 0 nie uruchamia jeszcze pipeline. Poniżej przygotowanie środowiska.

1. Sklonuj repo i wejdź do folderu.
2. Utwórz środowisko:
   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```
3. Skopiuj konfigurację:
   ```powershell
   Copy-Item config.example.yaml config.yaml
   ```
4. Uzupełnij `config.yaml` (ścieżki, styl napisów, foldery).

## Plan pipeline (kolejne etapy)
1. **Ingest** – import lokalnego pliku lub pobranie dozwolonego źródła.
2. **Transcribe** – transkrypcja lokalnie (CPU) do SRT/JSON.
3. **Highlights** – wybór 2–3 fragmentów o największym potencjale.
4. **Render** – eksport pionowy 1080x1920, napisy, normalizacja audio.
5. **Metadata** – opis, hashtagi, hook, raport paczki.
6. **QA** – kontrola techniczna i checklista przed publikacją.

## Zasady legalności i jakości (obowiązkowe)
- Używaj wyłącznie materiałów: własnych, na licencji pozwalającej na reuse, lub z pisemną/wyraźną zgodą.
- Nie usuwaj cudzych znaków wodnych; nie dodawaj własnych watermarków.
- Zapisuj źródło i licencję/zgodę w raporcie do każdego klipu.
- Przed publikacją sprawdź: prawa, jakość audio/wideo, czytelność napisów, brak wrażliwych treści.
- Publikuj tylko, gdy masz wymagane uprawnienia do konta/kampanii.

## Status
- [x] Etap 0: struktura + pliki bazowe
- [ ] Etap 1: ingest + transkrypcja
- [ ] Etap 2: wybór fragmentów
- [ ] Etap 3: render 9:16
- [ ] Etap 4: metadane
- [ ] Etap 5: QA i raportowanie

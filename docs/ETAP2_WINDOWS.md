# Etap 2 — AI Clip Finder (Windows, CPU)

Moduł wybiera najlepsze krótkie fragmenty z **transkrypcji z Etapu 1**. Nie transkrybuje nagrania, nie renderuje wideo, nie pobiera z Twitcha i nie publikuje na TikToku.

## Co działa

- Czyta `*.json` z Etapu 1 (`segments` z `start`, `end`, `text`) oraz pole `language`.
- Buduje wypowiedzi z pełnych zdań i okien 15–60 s (wartości konfigurowalne).
- Ocenia okna heurystycznie: hook, pytania, kontrast, zaskoczenie, historia, kontrowersja, humor, emocja **w tekście**.
- Wyjaśnia wybór w polu `reason`; szczegóły są dostępne w Pythonie jako `score_breakdown`.
- Odrzuca nakładające się i niemal identyczne fragmenty (progi `overlap_ratio`, `similarity_threshold`).
- Wybiera granice klipu na naturalnych granicach wypowiedzi; okna kończące się w połowie zdania dostają karę.
- Opcjonalnie wykorzystuje sygnały audio z pliku JSON: ciszę i głośność.
- Język jest czytany z transkrypcji; `--language` pozwala go nadpisać. Nie ma domyślnego języka polskiego.
- Zachowuje kompatybilność z Etapem 1 (`tiktok_agent_tools.highlights`, CLI transkrypcji, config.yaml).

## Co jest heurystyką, a co nie

Kategorie `hook`, `humor`, `emotion`, `surprise`, `story`, `controversy` są **heurystykami tekstowymi** opartymi na interpunkcji, słowach sygnałowych i strukturze wypowiedzi. Moduł:

- nie analizuje obrazu, twarzy ani mimiki,
- nie twierdzi, że rozpoznaje emocje z wideo,
- nie uruchamia jeszcze żadnego modelu AI; ma przygotowany interfejs (`ClipScorer`), żeby później podpiąć lokalny model CPU,
- traktuje dane audio jako dodatkowy sygnał tylko wtedy, gdy zostanie dostarczony plik JSON.

## Uruchomienie

Wymagania: Python 3.11+, zależności z `requirements.txt`. Do samego wyszukiwania klipów nie są potrzebne `faster-whisper` ani FFmpeg — wystarczy plik transkrypcji JSON.

### PowerShell

```powershell
$env:PYTHONPATH = ".\src"
python .\scripts\find_clips.py `
  --transcript ".\work\output\transkrypcja.json" `
  --audio-signals ".\work\output\audio_signals.json" `
  --output ".\output\clip_finder\candidates.json" `
  --min-seconds 15 --max-seconds 60 --top-k 3
```

Można też użyć launchera z mapowaniem flag PowerShell:

```powershell
.\scripts\run_clip_finder.ps1 -Transcript ".\work\output\transkrypcja.json" -TopK 3
```

### CMD

```bat
set PYTHONPATH=.\src
python .\scripts\find_clips.py --transcript .\work\output\transkrypcja.json --output .\output\clip_finder\candidates.json
```

### Opcje CLI

| Flaga | Znaczenie |
|---|---|
| `--transcript` | Wymagany plik JSON z transkrypcją (Etap 1). |
| `--audio-signals` | Opcjonalny JSON z ciszą i głośnością. |
| `--output` | Ścieżka wyniku JSON (domyślnie `output/clip_finder/candidates.json`). |
| `--config` | Opcjonalny `config.yaml`; czyta `highlights.min_seconds`, `highlights.max_seconds`, `highlights.target_clips_per_day`. |
| `--min-seconds`, `--max-seconds` | Nadpisują zakres długości klipu. |
| `--top-k` | Maksymalna liczba propozycji. |
| `--language` | Nadpisuje język z transkrypcji, np. `en`, `es`, `de`. |

Flagi z launchera PowerShell: `-Transcript`, `-AudioSignals`, `-Output`, `-Config`, `-MinSeconds`, `-MaxSeconds`, `-TopK`, `-Language`.

## Format wejściowy

Transkrypcja z Etapu 1 jest akceptowana bez zmian:

```json
{
  "source_file": "C:/Videos/nagranie.mp4",
  "language": "en",
  "segments": [
    {"start": 0.0, "end": 4.2, "text": "Welcome back."},
    {"start": 4.4, "end": 9.1, "text": "Why did it fail?"}
  ]
}
```

Opcjonalne sygnały audio:

```json
{
  "silences": [
    {"start": 13.0, "end": 13.2}
  ],
  "volume": [
    {"time": 10.0, "level": 0.88}
  ]
}
```

`level` najwygodniej podawać w zakresie `0..1`. Wartości powyżej `1` są traktowane jako przybliżone dB i normalizowane do `0..1`.

## Format wyjściowy

Top-level: `source_file`, `language`, `count`, `settings`, `audio_signals_used`, `candidates`.

Każdy wiersz `candidates` ma **dokładnie** te pola:

```json
{
  "start": 6.2,
  "end": 38.0,
  "duration": 31.8,
  "score": 8.4,
  "category": "controversy",
  "hook": "Why do so many teams get this wrong?",
  "reason": "pytanie na starcie (heurystyka); dominujący heurystyczny sygnał: controversy",
  "transcript": "Why do so many teams get this wrong? ...",
  "language": "en"
}
```

`score` jest w zakresie `0..10`. `start`, `end` i `duration` są w sekundach.

## Konfiguracja

Moduł nie dodaje nowej sekcji konfiguracyjnej — wykorzystuje istniejącą sekcję `highlights`:

- `target_clips_per_day` → `top_k`,
- `min_seconds`, `max_seconds` → zakres długości okien.

Dzięki temu Etap 1 i Etap 2 współdzielą jedno źródło ustawień. Flagi CLI zawsze nadpisują wartości z configu.

## Interfejs pod przyszły model lokalny

Obecny scorer można zastąpić własną implementacją bez zmiany reszty kodu:

```python
from tiktok_agent_tools.clip_finder import ClipFinder, FinderSettings, ScoreResult

class MyLocalModel:
    def score(self, window, language, audio, settings):
        # window: CandidateWindow, audio: AudioSignals, settings: FinderSettings
        return ScoreResult(
            score=8.0,
            category="hook",
            reason="lokalny model",
            reasons=["lokalny model"],
            contributions=[],
        )

finder = ClipFinder(settings=FinderSettings(), scorer=MyLocalModel())
candidates = finder.find(segments, language="en")
```

To jest tylko seam architektoniczny — żaden model nie jest jeszcze ładowany ani wymagany.

## Testy

```powershell
$env:PYTHONPATH = ".\src"
python -m unittest discover -s tests -v
```

Testy Etapu 2 używają przykładowej transkrypcji i sygnałów audio z `tests/fixtures/`; nie wymagają plików wideo, FFmpeg ani `faster-whisper`. Pokrywają m.in. zakres długości, granice zdań, deduplikację, wpływ audio, dokładny kontrakt JSON, nadpisanie języka oraz kompatybilność z API Etapu 1.

## Poza zakresem tego etapu

- render 9:16 i napisy,
- pobieranie materiałów z Twitcha/YouTube,
- publikacja na TikToku,
- automatyczne wyciąganie ciszy/głośności z pliku audio (trzeba dostarczyć JSON),
- rozpoznawanie obrazu, emocji z twarzy ani mimiki,
- podłączenie rzeczywistego lokalnego modelu AI.

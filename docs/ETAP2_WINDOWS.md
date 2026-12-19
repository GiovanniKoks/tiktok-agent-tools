# Etap 2 — AI Clip Finder (Windows, CPU)

Moduł wybiera najlepsze krótkie fragmenty z **transkrypcji z Etapu 1**. Nie transkrybuje nagrania, nie renderuje wideo, nie pobiera z Twitcha i nie publikuje na TikToku.

## Co działa

- Czyta `*.json` z Etapu 1 (`segments` z `start`, `end`, `text`) oraz pole `language`.
- Buduje wypowiedzi z pełnych zdań i tworzy okna 15–60 s (wartości konfigurowalne). Jeśli transkrypcja zawiera tablice `words` z faster-whisper, używa rzeczywistych timestampów słów do wyznaczania granic zdań. Dla starszych JSON-ów bez `words` zachowuje proporcjonalne szacowanie czasu i oznacza je przez `timestamps_approximate: true`.
- Ocenia okna heurystycznie: hook z payoffem, pytanie z odpowiedzią, puentę, rozwiązanie historii, kontrast, zaskoczenie, konflikt, humor i reakcję **w tekście**.
- Wyjaśnia wybór w polach `reason`, `reasons` i `score_breakdown` (rozbicie punktacji); wynik JSON zawiera też `audio_signals_used` oraz `timestamps_approximate`.
- Odrzuca nakładające się i niemal identyczne fragmenty (progi `overlap_ratio`, `similarity_threshold`).
- Sprawdza granice względem poprzedniej i następnej wypowiedzi; kara za rozpoczęcie lub zakończenie w połowie myśli.
- Opcjonalnie wykorzystuje sygnały audio z pliku JSON: ciszę i głośność, w tym wzrost głośności blisko końca jako możliwą reakcję (bez rozpoznawania śmiechu z audio).
- Nie premiuje samych słów `amazing`, `shocking` ani `wait`; bez konkretu dostają karę.
- Język jest czytany z transkrypcji; `--language` pozwala go nadpisać. Nie ma domyślnego języka polskiego.
- Zachowuje kompatybilność z Etapem 1 (`tiktok_agent_tools.highlights`, CLI transkrypcji, config.yaml).

## Co jest heurystyką, a co nie

Kategorie `hook`, `humor`, `emotion`, `surprise`, `story`, `controversy` są **heurystykami tekstowymi** opartymi na strukturze wypowiedzi, interpunkcji i słowach sygnałowych. Moduł:

- nie analizuje obrazu, twarzy ani mimiki,
- nie twierdzi, że rozpoznaje emocje z wideo,
- nie uruchamia jeszcze żadnego modelu AI; ma przygotowany interfejs (`ClipScorer`), żeby później podpiąć lokalny model CPU,
- traktuje dane audio jako dodatkowy sygnał tylko wtedy, gdy zostanie dostarczony plik JSON,
- sygnał `audio_reaction` oznacza tylko wzrost głośności przy końcu klipu, nie dowód śmiechu ani emocji. Sygnały głośności mają małą wagę i są neutralną informacją o dynamice.

## Sygnały jakości (heurystyki)

- **Hook:** pytanie samo w sobie nie jest hookiem. Potrzebny jest czytelny temat/stawka i konkretny rozwój albo payoff w klipie.
- **Puenta/rozwiązanie:** odpowiedź, rozwiązanie historii i krótka puenta są oceniane osobno. Samo słowo `won`, `worked` lub `finally` nie wystarcza do uznania rozwiązania.
- **Samodzielność:** kara za zaczynanie od `he`, `it`, `that` bez wprowadzenia tematu i za kontynuowanie otwartego zdania.
- **Hype:** `amazing`, `shocking`, `incredible` bez liczby, wyniku albo sygnału audio dostają karę; `wait` bez zwrotu akcji też.
- **Kategorie:** wymagają odrębnych sygnałów tekstowych; słabe sygnały nie powinny wymuszać kategorii. Humor i emocja pozostają heurystykami tekstowymi, a nie rozpoznaniem z głosu/twarzy.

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

`level` najwygodniej podawać w zakresie `0..1`. Wartości powyżej `1` są traktowane jako przybliżone dB i normalizowane do `0..1`. Pola `silences` i `volume` muszą być listami; każdy wpis musi zawierać wymagane wartości liczbowe. Błędne wpisy, niepoprawne zakresy ciszy i ujemne timestampy powodują czytelny błąd wejścia zamiast cichego pominięcia. Transkrypcje również nie mogą zawierać ujemnych timestampów. Ustawienia numeryczne muszą być skończone (NaN i nieskończoności są odrzucane).

## Format wyjściowy

Top-level: `source_file`, `language`, `count`, `settings`, `audio_signals_used`, `candidates`.

Każdy wiersz `candidates` zawiera następujące pola:

```json
{
  "start": 6.2,
  "end": 38.0,
  "duration": 31.8,
  "score": 8.4,
  "category": "controversy",
  "hook": "Why do so many teams get this wrong?",
  "reason": "pytanie z rozwiązaniem w klipie; dominujący heurystyczny sygnał: controversy",
  "transcript": "Why do so many teams get this wrong? ...",
  "language": "en",
  "reasons": ["pytanie z odpowiedzią", "wyjaśnienie w klipie"],
  "score_breakdown": {"hook_question": 0.25, "answer_in_clip": 0.65, "resolution": 0.7},
  "audio_signals_used": false,
  "timestamps_approximate": false
}
```

`score` jest w zakresie `0..10`. `start`, `end` i `duration` są w sekundach. `score_breakdown` pokazuje wkład sygnałów do wyniku; `reasons` zawiera pozytywne uzasadnienia. `audio_signals_used` informuje, czy podano sygnały audio, a `timestamps_approximate` ostrzega, gdy czas części wypowiedzi został oszacowany z segmentu Whisper.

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

Testy Etapu 2 używają przykładowej transkrypcji i syntetycznych sygnałów audio z `tests/fixtures/`; obejmują też regresje kontekstu, dokładnych i przybliżonych timestampów, walidacji word-level timingów, pytań bez payoffu, słów-wytrych i kategorii. nie wymagają plików wideo, FFmpeg ani `faster-whisper`. Pokrywają m.in. zakres długości, granice zdań, deduplikację, wpływ audio, dokładny kontrakt JSON, nadpisanie języka oraz kompatybilność z API Etapu 1.

## Poza zakresem tego etapu

- render 9:16 i napisy,
- pobieranie materiałów z Twitcha/YouTube,
- publikacja na TikToku,
- automatyczne wyciąganie ciszy/głośności z pliku audio (trzeba dostarczyć JSON),
- rozpoznawanie obrazu, emocji z twarzy ani mimiki,
- podłączenie rzeczywistego lokalnego modelu AI.

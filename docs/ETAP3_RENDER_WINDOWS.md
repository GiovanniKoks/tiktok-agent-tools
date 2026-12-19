# Etap 3 — CPU render 9:16 (Windows)

Etap 3 dodaje lokalny renderer oparty o binarkę FFmpeg. Nie wymaga GPU, Dockera, konta ani płatnego API.

## Co robi

- wycina zakres `start..end` wskazany przez Clip Finder,
- skaluje obraz tak, aby wypełnił pionowe płótno 9:16, a następnie centruje kadr,
- opcjonalnie wypala napisy z pliku SRT/ASS lub generuje słowo-po-słowie ASS bezpośrednio z JSON transkrypcji Etapu 1,
- skaluje obraz filtrem Lanczos, wymusza kwadratowe piksele i koduje MP4 przez `libx264` (`medium`, CRF 18 domyślnie) oraz AAC,
- nie nadpisuje istniejącego pliku bez jawnego `--overwrite`.

To jest bazowy renderer. Automatyczne śledzenie twarzy, inteligentne kadrowanie mówcy, zoomy i automatyczne usuwanie ciszy nie są jeszcze zaimplementowane. Napisy karaoke słowo po słowie można już wygenerować z timestampów faster-whisper.

## Wymagania

- Python 3.11+ i zależności repozytorium,
- FFmpeg z obsługą `libx264` oraz filtra `subtitles` (zwykle dostarczanego przez build z FFmpeg/libass),
- FFmpeg dodany do zmiennej `PATH`.

Sprawdź instalację:

```powershell
ffmpeg -version
ffmpeg -filters | findstr subtitles
```

## Uruchomienie

```powershell
$env:PYTHONPATH = ".\src"
python .\scripts\render_clip.py `
  --input ".\work\input_imported\stream.mp4" `
  --output ".\output\clips\clip_01.mp4" `
  --start 125.4 `
  --end 158.7 `
  --subtitles ".\output\stream\stream.srt"
```

Bez napisów pomiń opcje napisów. Zamiast `--subtitles` możesz użyć `--word-captions-json` i wskazać JSON z Etapu 1. Domyślny format to 1080x1920. Na słabszym CPU można wybrać `--width 720 --height 1280`; można też przyspieszyć kodowanie przez `--preset ultrafast` kosztem większego pliku. Domyślnie używa CRF 18 i presetu `medium`, żeby ograniczyć artefakty kompresji. Jeszcze lepszą jakość uzyskasz przez `--crf 16` (większy plik i wolniejszy render); CRF 20–23 oznacza mniejsze pliki kosztem jakości. Lanczos poprawia jakość skalowania, ale nie odzyska szczegółów, których nie ma w źródle — nagranie 480p/720p nadal może wyglądać miękko po powiększeniu do 1080x1920. Unikaj `--preset ultrafast`, jeśli priorytetem jest jakość.

## Ograniczenia

Kadrowanie jest centralne i nie wykrywa twarzy ani aktywnego mówcy. Jeśli źródło jest poziome, ważne elementy przy krawędziach mogą zostać ucięte — przed publikacją obejrzyj klip. Wypalanie napisów wymaga filtra `subtitles` w zainstalowanym FFmpeg. Testy renderera mockują uruchomienie FFmpeg; nie są benchmarkiem i nie potwierdzają poprawności konkretnego builda FFmpeg ani jakości renderu na rzeczywistym filmie.

## Testy

```powershell
$env:PYTHONPATH = ".\src"
python -m unittest discover -s tests -v
```


## Opcjonalne wykrywanie granic scen

Zintegrowano adapter PySceneDetect (BSD-3-Clause) do lokalnego wykrywania zmian ujęć. Nie ocenia on, czy scena jest ciekawa — dostarcza wyłącznie przedziały czasu, które późniejszy etap QA/kadrowania może wykorzystać. Nie jest wymagany do renderowania.

Instalacja dodatku:

```powershell
pip install -r requirements-scenes.txt
```

Przykład użycia z poziomu Pythona:

```python
from tiktok_agent_tools.render import detect_scenes

for scene in detect_scenes("input.mp4"):
    print(scene.to_dict())
```

Wykrywanie scen może zwiększyć czas analizy; na słabszym CPU traktuj je jako opcję. Adapter ma testy jednostkowe z mockiem biblioteki — rzeczywiste tempo i trafność trzeba sprawdzić na własnym nagraniu.

## Napisy podświetlające aktualnie wypowiadane słowo

Transkrypcja Etapu 1 zapisuje opcjonalne timestampy słów z faster-whisper. Można z nich wygenerować plik ASS z animacją karaoke (bieżące słowo jest podświetlane), bez zgadywania czasu słów z samych timestampów całych segmentów.

```python
import json
from pathlib import Path
from tiktok_agent_tools.render import word_segments_to_ass

data = json.loads(Path("output/transcript.json").read_text(encoding="utf-8"))
ass = word_segments_to_ass(
    data["segments"],
    clip_start=125.4,
    clip_end=158.7,
    width=1080,
    height=1920,
)
Path("output/clip.ass").write_text(ass, encoding="utf-8")
```

Następnie przekaż plik ASS do renderera przez `--subtitles output/clip.ass`. Zakresy słów są przycinane do klipu i przesuwane na jego lokalną oś czasu. Segmenty bez timestampów słów są pomijane — nie tworzymy pozornie dokładnych timingów. Jeśli w wybranym zakresie nie ma żadnych poprawnych timestampów słów, CLI przerwie pracę z czytelnym błędem zamiast renderować klip bez napisów. Styl bazowy jest czytelny i można go później rozbudować o różne presety napisów.

# Etap 3 — CPU render 9:16 (Windows)

Etap 3 dodaje lokalny renderer oparty o binarkę FFmpeg. Nie wymaga GPU, Dockera, konta ani płatnego API.

## Co robi

- wycina zakres `start..end` wskazany przez Clip Finder,
- skaluje obraz tak, aby wypełnił pionowe płótno 9:16, a następnie centruje kadr,
- opcjonalnie wypala napisy z pliku SRT,
- koduje MP4 przez `libx264` (`veryfast`, CRF 23 domyślnie) i AAC,
- nie nadpisuje istniejącego pliku bez jawnego `--overwrite`.

To jest bazowy renderer. Automatyczne śledzenie twarzy, inteligentne kadrowanie mówcy, animowane napisy słowo po słowie, zoomy i automatyczne usuwanie ciszy nie są jeszcze zaimplementowane.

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

Bez napisów pomiń `--subtitles`. Domyślny format to 1080x1920. Na słabszym CPU można wybrać `--width 720 --height 1280`; można też przyspieszyć kodowanie przez `--preset ultrafast` kosztem większego pliku. Niższy CRF daje lepszą jakość i większy plik.

## Ograniczenia

Kadrowanie jest centralne i nie wykrywa twarzy ani aktywnego mówcy. Jeśli źródło jest poziome, ważne elementy przy krawędziach mogą zostać ucięte — przed publikacją obejrzyj klip. Wypalanie napisów wymaga filtra `subtitles` w zainstalowanym FFmpeg. Testy renderera mockują uruchomienie FFmpeg; nie są benchmarkiem i nie potwierdzają poprawności konkretnego builda FFmpeg ani jakości renderu na rzeczywistym filmie.

## Testy

```powershell
$env:PYTHONPATH = ".\src"
python -m unittest discover -s tests -v
```

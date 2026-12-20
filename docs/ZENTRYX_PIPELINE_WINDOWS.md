# Uruchamianie pełnego pipeline'u ZENTRYX AI (Windows)

`run_pipeline.ps1` i `run_pipeline.bat` uruchamiają teraz jeden zintegrowany przepływ:

1. Import plików `.mp4`, `.mov`, `.mkv` do katalogu roboczego (bez modyfikowania oryginałów).
2. Transkrypcja przez faster-whisper na CPU oraz zapis JSON/SRT.
3. Wyszukanie maksymalnie `top_k` propozycji przez Clip Finder.
4. Zapis punktacji, kategorii, hooka, tytułu i podsumowania w pliku candidates JSON.
5. Render wybranych fragmentów do pionowego MP4 9:16.
6. Napisy karaoke ASS zsynchronizowane ze słowami, jeśli Whisper zwrócił timestampy słów; w przeciwnym razie napisy SRT.
7. Kontrola techniczna MP4 przez FFprobe i raport końcowy.

## Uruchomienie

PowerShell:
```powershell
Copy-Item config.example.yaml config.yaml
.\scripts\run_pipeline.ps1 -Input "C:\Videos\stream.mp4"
```

CMD:
```bat
copy config.example.yaml config.yaml
scripts\run_pipeline.bat --input "C:\Videos\stream.mp4"
```

Python bez wrappera:
```powershell
$env:PYTHONPATH = ".\src"
python .\scripts\run_zentryx.py --config .\config.yaml --input "C:\Videos\stream.mp4"
```

## Wyniki

Dla pliku `stream.mp4` domyślny katalog wyjściowy to:

```text
output/
├─ zentryx_manifest.json
└─ stream/
   ├─ stream.json
   ├─ stream.srt
   ├─ stream.candidates.json
   └─ clips/
      ├─ clip_01_0120s.mp4
      ├─ clip_01_0120s.ass
      └─ ...
```

`zentryx_manifest.json` zawiera ścieżki do źródeł i wyników, ustawienia, propozycje klipów oraz wyniki QA. Kod wyjścia `0` oznacza, że etapy zakończyły się bez zgłoszonych błędów i QA nie zgłosiło problemów. Kod `1` oznacza błąd przetwarzania pliku lub niezaliczone QA; `2` oznacza błąd konfiguracji/wejścia.

## Przydatne opcje

- `-SkipRender` / `--skip-render` — transkrypcja i wybór fragmentów bez eksportu MP4.
- `-SkipTranscription` / `--skip-transcription` — użyj istniejących plików JSON/SRT w `output/<nazwa_wideo>/`; najpierw trzeba wykonać zwykły przebieg.
- `-Overwrite` / `--overwrite` — pozwól zastąpić istniejące pliki MP4/ASS.
- `-TopK 5` — wygeneruj do pięciu propozycji.
- `-MinSeconds 20 -MaxSeconds 45` — ogranicz długość propozycji.
- `-Preset medium -Crf 18` — jakość enkodowania H.264; niższy CRF oznacza większy plik i zwykle lepszą jakość.
- `-Width 1080 -Height 1920` — rozdzielczość wyjściowa.

Przykład ponownego renderowania z zapisanej transkrypcji:
```powershell
.\scripts\run_pipeline.ps1 -Input "C:\Videos\stream.mp4" -SkipTranscription -Overwrite
```

## Ograniczenia, których nie ukrywamy

- Clip Finder nadal używa heurystyk tekstowych, nie generatywnego modelu rozumiejącego cały obraz i dźwięk.
- Render bazowy centruje crop 9:16; planner Smart Zoom i detekcja twarzy nie są jeszcze podłączone do końcowego renderera.
- CRF 18, Lanczos i preset medium ograniczają straty enkodowania i poprawiają skalowanie, ale nie odtworzą szczegółów utraconych w słabym źródle.
- QA sprawdza metadane techniczne pliku, nie ocenia subiektywnej jakości obrazu, poprawności wyboru klipu ani czytelności napisów.
- Przed publikacją obejrzyj każdy klip i upewnij się, że masz prawa do materiału.
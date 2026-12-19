# ZENTRYX Desktop — Windows

## Uruchomienie
1. Zainstaluj Python 3.11+ oraz FFmpeg i dodaj FFmpeg do PATH.
2. Pobierz i rozpakuj repozytorium.
3. Kliknij dwukrotnie ZENTRYX_START.bat.
4. Launcher utworzy środowisko .venv i zainstaluje zależności.
5. W oknie wybierz film, ustaw liczbę i długość klipów, po czym kliknij ANALIZUJ I TWÓRZ KLIPY.

GUI uruchamia istniejący pipeline: transkrypcję, wybór fragmentów, render 9:16 i techniczne QA. Log procesu jest widoczny w oknie, a pliki trafiają do wskazanego folderu.\n\nOpcjonalnie zainstaluj `python -m pip install -r requirements-face.txt`, pobierz model YuNet ONNX z OpenCV Zoo i wskaż go w polu „Model twarzy”. Wtedy ZENTRYX uruchomi śledzenie twarzy i dynamiczne kadrowanie. Bez modelu pozostaje centralny crop.

## Uwagi
- Pierwsza transkrypcja może potrwać dłużej; faster-whisper pobiera model przy pierwszym użyciu.
- Do pobrania modelu wymagane jest połączenie z internetem.
- GUI działa lokalnie — pliki wideo nie są wysyłane do zewnętrznego serwisu.
- To desktopowy interfejs do pipeline, nie autonomiczny agent chmurowy.

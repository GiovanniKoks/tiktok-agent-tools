# ZENTRYX Desktop — Windows

## Interfejs

Aplikacja desktopowa korzysta z PySide6 (Qt Widgets) i ma nowoczesny, ciemny układ typu studio: boczny pasek etapów, miękkie karty z delikatnymi cieniami, zaokrąglone pola, przewijany obszar roboczy, animowane reakcje przycisków i pulsujący status podczas pracy. Interfejs używa lokalnego Qt; nie wymaga usług chmurowych.

Warstwa GUI uruchamia istniejący pipeline jako osobny proces. Nie zmienia logiki analizy, argumentów pipeline'u ani formatu plików wynikowych. Logi procesu są przekazywane do konsoli w oknie, błędy z manifestu są pokazywane w statusie, a użytkownik może zatrzymać analizę lub otworzyć folder wynikowy. Główny obszar można przewijać, więc przycisk uruchamiania i panel logów pozostają dostępne również przy mniejszej wysokości okna.

## Uruchomienie

1. Zainstaluj Python 3.11+ oraz FFmpeg i dodaj FFmpeg do PATH.
2. Pobierz i rozpakuj repozytorium.
3. Kliknij dwukrotnie `ZENTRYX_START.bat`.
4. Launcher utworzy środowisko `.venv`, zainstaluje zależności pipeline'u i PySide6.
5. Odpowiedz **Y**, aby opcjonalnie zainstalować OpenCV i pobrać zweryfikowany model YuNet, albo **N**, aby używać centralnego kadru.
6. W oknie wybierz film, ustaw liczbę i długość klipów, po czym kliknij **URUCHOM ANALIZĘ**.

Możesz też uruchomić GUI ręcznie po instalacji zależności:

```powershell
.venv\Scripts\python.exe scripts\zentryx_qt_gui.py
```

GUI automatycznie wybierze model z `models/face_detection_yunet_2023mar.onnx`, jeśli został pobrany. Możesz też wskazać inny plik ONNX w polu modelu twarzy.

## Zależności

- `requirements.txt` zawiera zależności silnika pipeline'u.
- `requirements-ui.txt` zawiera PySide6 dla aplikacji desktopowej.
- FFmpeg jest osobnym programem systemowym i musi być dostępny w PATH.
- `requirements-face.txt` zawiera opcjonalne OpenCV dla śledzenia twarzy.

## Uwagi

- Pierwsza transkrypcja może potrwać dłużej; faster-whisper pobiera model przy pierwszym użyciu.
- Pobranie YuNet wymaga połączenia z internetem. Plik jest sprawdzany przez SHA-256.
- GUI działa lokalnie — pliki wideo nie są wysyłane do zewnętrznego serwisu.
- PySide6 zwiększa rozmiar instalacji desktopowej, ale nie zmienia wymagań obliczeniowych samego pipeline'u.
- To desktopowy interfejs do pipeline, nie autonomiczny agent chmurowy.

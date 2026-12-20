# ZENTRYX Desktop — Windows

## Interfejs

Aplikacja ma ciemny, nowoczesny układ typu studio: boczny pasek pokazuje etapy pipeline'u, a główny obszar grupuje wybór materiału, ustawienia klipów, kadrowanie i dziennik pracy. Kolory i style są zbudowane na standardowym Tkinter/ttk (motyw `clam`), bez dodatkowych pakietów UI.

Interfejs zachowuje lokalne przetwarzanie i dotychczasowe funkcje. Zmiana wyglądu nie zmienia argumentów pipeline'u ani formatu plików wynikowych. Status pracy, postęp, komunikaty i log pozostają widoczne w głównym oknie.

## Uruchomienie

1. Zainstaluj Python 3.11+ oraz FFmpeg i dodaj FFmpeg do PATH.
2. Pobierz i rozpakuj repozytorium.
3. Kliknij dwukrotnie `ZENTRYX_START.bat`.
4. Launcher utworzy środowisko .venv i zainstaluje podstawowe zależności.
5. Odpowiedz **Y**, aby opcjonalnie zainstalować OpenCV i pobrać zweryfikowany model YuNet, albo **N**, aby używać centralnego kadru.
6. W oknie wybierz film, ustaw liczbę i długość klipów, po czym kliknij **URUCHOM ANALIZĘ**.

GUI automatycznie wybierze model z `models/face_detection_yunet_2023mar.onnx`, jeśli został pobrany. Możesz też wskazać inny plik ONNX w polu modelu twarzy.

GUI uruchamia pipeline: transkrypcję, wybór fragmentów, render 9:16 i techniczne QA. Log procesu jest widoczny w oknie, a pliki trafiają do wskazanego folderu.

## Uwagi

- Pierwsza transkrypcja może potrwać dłużej; faster-whisper pobiera model przy pierwszym użyciu.
- Pobranie YuNet wymaga połączenia z internetem. Plik jest sprawdzany przez SHA-256.
- GUI działa lokalnie — pliki wideo nie są wysyłane do zewnętrznego serwisu.
- Interfejs korzysta wyłącznie ze standardowych bibliotek Pythona; nie dodano zależności UI.
- To desktopowy interfejs do pipeline, nie autonomiczny agent chmurowy.

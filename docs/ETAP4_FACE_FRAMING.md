# Etap 4 — śledzenie twarzy i dynamiczne kadrowanie 9:16

ZENTRYX może opcjonalnie śledzić położenie twarzy w całym filmie i przesuwać pionowy kadr za osobą. YuNet wykrywa twarz okresowo, a Lucas–Kanade optical flow śledzi jej ruch pomiędzy detekcjami. Plan kadru jest wygładzany i przekazywany do FFmpeg jako zmienny w czasie filtr crop.

## Automatyczna instalacja (Windows)

Uruchom `ZENTRYX_START.bat` i odpowiedz **Y**, gdy launcher zapyta o opcjonalne śledzenie twarzy. Zainstaluje wtedy OpenCV, pobierze model YuNet i sprawdzi jego SHA-256. Jeśli wybierzesz **N**, podstawowe ZENTRYX nadal będzie działać z centralnym kadrem.

Możesz też wykonać to ręcznie:

```powershell
python -m pip install -r requirements-face.txt
python scripts/download_face_model.py
```

Model trafia do `models/face_detection_yunet_2023mar.onnx`. Downloader używa przypiętej rewizji OpenCV Zoo i sprawdza rozmiar oraz SHA-256 przed atomowym zapisaniem pliku. Nieprawidłowy lub niekompletny plik nie zastąpi istniejącego modelu.

Model YuNet jest udostępniany w OpenCV Zoo na licencji MIT; zachowaj informację licencyjną i atrybucję z repozytorium źródłowego. Źródła: [model YuNet w OpenCV Zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) oraz [licencja](https://github.com/opencv/opencv_zoo/blob/main/models/face_detection_yunet/LICENSE).

## Użycie z CLI

```powershell
python scripts/run_zentryx.py --input "C:\Videos\material.mp4" --face-model "models\face_detection_yunet_2023mar.onnx" --top-k 15
```

W aplikacji desktopowej launcher automatycznie wybierze pobrany model. Możesz też wskazać inny plik ONNX w polu **Model twarzy (opcjonalnie)**. Bez modelu ZENTRYX działa jak wcześniej, używając centralnego kadru.

## Jak działa pipeline

1. Próbkuje film co 0,5 sekundy.
2. YuNet wykrywa twarze co kilka próbek.
3. Optical flow śledzi punkty wewnątrz wybranego obszaru twarzy pomiędzy detekcjami.
4. Planner wygładza pozycję kadru i wyznacza stały rozmiar przybliżenia dla klipu.
5. FFmpeg interpoluje pozycję crop klatka po klatce i skaluje obraz do ustawionej rozdzielczości. W tej wersji ruch kadru jest dynamiczny, a poziom zoomu pozostaje stały w obrębie pojedynczego klipu.
6. Jeśli nie ma detekcji dla danego klipu, pipeline wraca do centralnego kadru i kontynuuje render.

## Ograniczenia i walidacja

- To śledzenie twarzy, nie rozpoznawanie osoby ani aktywnego mówcy.
- Przy wielu osobach tracker wybiera początkowo twarz o najwyższym confidence, a później najbliższą poprzedniej pozycji. Nie gwarantuje to śledzenia właściwego rozmówcy w każdej scenie.
- Ruch kamery, zasłonięcie twarzy i szybkie cięcia mogą powodować utratę śledzenia. Po utracie punktów tracker resetuje cel i próbuje wykryć twarz ponownie.
- YuNet ma ograniczony zakres wielkości twarzy; bardzo małe lub odległe twarze mogą nie zostać wykryte.
- Testy jednostkowe obejmują planowanie i składnię filtra; wydajność i jakość na docelowym komputerze należy potwierdzić na materiale źródłowym.

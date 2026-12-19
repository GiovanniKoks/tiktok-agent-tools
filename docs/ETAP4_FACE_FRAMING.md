# Etap 4 — śledzenie twarzy i dynamiczne kadrowanie 9:16

ZENTRYX może opcjonalnie śledzić położenie twarzy w całym filmie i przesuwać pionowy kadr za osobą. YuNet wykrywa twarz okresowo, a Lucas–Kanade optical flow śledzi jej ruch pomiędzy detekcjami. Plan kadru jest wygładzany i przekazywany do FFmpeg jako zmienny w czasie filtr crop.

## Instalacja dodatku

W katalogu repozytorium:

\`\`\`powershell
python -m pip install -r requirements-face.txt
\`\`\`

Pobierz model YuNet ONNX z oficjalnego repozytorium OpenCV Zoo (katalog \`models/face_detection_yunet\`) i zapisz go lokalnie, np. jako:

\`\`\`text
models/face_detection_yunet_2023mar.onnx
\`\`\`

Modelu nie umieszczamy w repozytorium, ponieważ ma osobne warunki licencji i znaczący rozmiar.

## Użycie z CLI

\`\`\`powershell
python scripts/run_zentryx.py --input "C:\Videos\material.mp4" --face-model "models\face_detection_yunet_2023mar.onnx" --top-k 15
\`\`\`

W aplikacji desktopowej wskaż plik ONNX w polu **Model twarzy (opcjonalnie)**. Bez modelu ZENTRYX działa jak wcześniej, używając centralnego kadru.

## Jak działa pipeline

1. Próbkuje film co 0,5 sekundy.
2. YuNet wykrywa twarze co kilka próbek.
3. Optical flow śledzi wybraną twarz pomiędzy detekcjami.
4. Planner wygładza pozycję kadru i wyznacza stały rozmiar przybliżenia dla klipu.
5. FFmpeg interpoluje pozycję crop klatka po klatce i skaluje obraz do 1080×1920. W tej wersji ruch kadru jest dynamiczny, a poziom zoomu pozostaje stały w obrębie pojedynczego klipu.
6. Jeśli nie ma detekcji dla danego klipu, pipeline wraca do centralnego kadru i kontynuuje render.

## Ograniczenia

- To śledzenie twarzy, nie rozpoznawanie osoby ani aktywnego mówcy.
- Przy wielu osobach tracker wybiera początkowo twarz o najwyższym confidence, a później najbliższą poprzedniej pozycji. Nie gwarantuje to śledzenia właściwego rozmówcy w każdej scenie.
- Ruch kamery, zasłonięcie twarzy i szybkie cięcia mogą powodować utratę śledzenia. Okresowe ponowne wykrywanie pomaga odzyskać twarz.
- Wymaga lokalnego modelu ONNX oraz opcjonalnego OpenCV. Bez nich bezpiecznie działa dotychczasowy centralny crop.
- Testy jednostkowe obejmują planowanie i składnię filtra; wydajność i jakość na docelowym komputerze należy potwierdzić na materiale źródłowym.

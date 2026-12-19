# Etap 4 — wykrywanie twarzy i plan kadru 9:16

Dodano opcjonalny moduł YuNet/OpenCV. Wykrywanie działa lokalnie na pojedynczej klatce i zwraca pozycje twarzy. Funkcja planowania kadru wybiera twarz o najwyższym confidence i oblicza prostokąt 9:16, przesuwając go tak, aby twarz znalazła się możliwie blisko środka.

## Instalacja

Podstawowy pipeline nie wymaga OpenCV. Dodatek można zainstalować osobno:

```powershell
pip install -r requirements-face.txt
```

Potrzebny jest model YuNet ONNX pobrany osobno z oficjalnego repozytorium OpenCV Zoo, katalog `models/face_detection_yunet`. Przekaż lokalną ścieżkę modelu do `detect_faces`. Model nie jest automatycznie pobierany ani dołączany do repozytorium.

## Przykład

```python
from pathlib import Path
import cv2
from tiktok_agent_tools.render import detect_faces, plan_vertical_crop

frame = cv2.imread("frame.jpg")
faces = detect_faces(frame, Path("models/face_detection_yunet/face_detection_yunet_2023mar.onnx"))
crop = plan_vertical_crop(frame.shape[1], frame.shape[0], faces)
print(crop)
```

## Ograniczenia

- Wykrywanie twarzy nie oznacza rozpoznawania aktywnego mówcy ani identyfikacji osoby.
- Obecny moduł analizuje pojedynczą klatkę; nie wykonuje jeszcze śledzenia między klatkami ani wygładzania ruchu kadru.
- Gdy wykryto kilka twarzy, plan kadru wybiera tę o najwyższym confidence. Nie gwarantuje to wyboru właściwego rozmówcy.
- Testy używają mocka OpenCV; integrację z rzeczywistym modelem i wydajność na konkretnym komputerze trzeba zweryfikować lokalnie.
- Model ONNX ma własne warunki licencji; przed użyciem należy sprawdzić licencję pliku modelu w repozytorium OpenCV Zoo.

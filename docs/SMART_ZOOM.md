# Smart Zoom — planowanie kadru

Moduł `render.zoom` zamienia znaczniki czasu i punkty zainteresowania wykryte przez zewnętrzny detektor/tracker na stabilne okna kadru 9:16.

## Przykład

```python
from tiktok_agent_tools.render import FocusObservation, plan_smart_zoom

frames = plan_smart_zoom(
    1920,
    1080,
    [
        FocusObservation(timestamp=0.0, x=1100, y=520, confidence=0.92, importance=0.9),
        FocusObservation(timestamp=0.5, x=1180, y=500, confidence=0.95, importance=1.0),
    ],
    max_zoom=1.6,
    smoothing=0.35,
)
for frame in frames:
    print(frame.timestamp, frame.x, frame.y, frame.width, frame.height, frame.zoom)
```

- `x`, `y` to pozycja punktu zainteresowania w oryginalnym materiale.
- `confidence` i `importance` sterują siłą przybliżenia.
- `smoothing` ogranicza nagłe przeskoki kadru.
- Słabe detekcje utrzymują ostatni stabilny kadr.
- Wynik jest ograniczony do granic źródłowego obrazu.

## Ważne ograniczenie

To jest na razie **planner**, a nie gotowy automatyczny detektor gameplayu. Nie rozpoznaje samodzielnie przeciwników, celownika, minimapy, twarzy ani ważnych zdarzeń. Dostaje obserwacje od detektora i wylicza stabilne cropy. Następny krok to adaptery obserwacji (YuNet dla twarzy, a dla gameplayu detektor obiektów/zdarzeń) oraz renderowanie animowanego cropu przez FFmpeg. Nie ma wymagania GPU ani nowej zależności dla samego planera.

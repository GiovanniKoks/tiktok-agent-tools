# Zentryx AI – plan architektury (roboczy)

**Jeden silnik do klipów, dwa wejścia: kampania albo własny plik.** Ten dokument jest planem całego projektu, nie opisem już działającej integracji z Clipping.net.

Status: Etap 1 jest na `main`; Etap 2 (AI Clip Finder) jest w osobnym, otwartym PR #3 i **nie jest scalony**. Ten plan dodajemy na osobnym branchu, bez zmiany PR #3.

## 1. Dwa tryby pracy

| Tryb | Co użytkownik daje | Co robi agent | Warunek startu |
|---|---|---|---|
| **Kampania** | brief, link do kampanii albo materiały od twórcy | analizuje wymagania, źródła, stawki, kraje odbiorców i zakazy; przygotowuje klipy zgodne z kampanią | akceptacja kampanii przez użytkownika |
| **Ręczny** | własne pliki `.mp4`, `.mov`, `.mkv` | bez briefu analizuje materiał, wybiera najlepsze momenty i przygotowuje klipy | użytkownik podaje plik |

Oba tryby współdzielą tę samą transkrypcję, AI Clip Finder i Auto Editor.

```mermaid
flowchart LR
  K[Tryb kampanii] --> CM[Campaign Manager]
  R[Tryb ręczny] --> SM[Source Manager]
  CM --> SM
  SM --> T[Wspólny silnik transkrypcji]
  T --> F[AI Clip Finder]
  F --> E[Auto Editor]
  E --> O[Paczka klipów do akceptacji]
```

*AI Clip Finder* wybiera fragmenty z transkrypcji. *Auto Editor* składa z nich pionowy klip 9:16 z napisami.

## 2. Autonomiczne odkrywanie kampanii (cel, nie zrobione)

Agent docelowo samodzielnie:

- wyszukuje dostępne kampanie Clipping.net,
- wykrywa nowe kampanie,
- analizuje stawki, budżety i kraje docelowe,
- sprawdza wymagania, zakazy i źródła materiałów,
- ocenia trudność i potencjalną opłacalność,
- tworzy ranking najlepszych kampanii z uzasadnieniem,
- wysyła kampanie do akceptacji albo odrzucenia,
- zapamiętuje decyzje i preferencje użytkownika.

Źródło danych ma znaczenie: wartość potwierdzona bezpośrednim odczytem jest oznaczana jako **potwierdzona**, a każda wyliczona ocena jako **szacunek**. Brak danych oznacza komunikat „brak danych”, nigdy domysł.

## 3. Powiadomienia i praca w tle (cel, nie zrobione)

- cykliczne wyszukiwanie nowych kampanii,
- informowanie o ciekawych okazjach,
- monitorowanie zaakceptowanych kampanii,
- powiadamianie o ważnych zmianach i kończących się budżetach.

Harmonogramy powinny być w OpenBot, żeby użytkownik widział zadania i mógł je zatrzymać. Nie używamy do tego zewnętrznych harmonogramów.

## 4. Zasady bezpieczeństwa (obowiązkowe)

- Nie wymyślaj stawek, budżetów ani dostępności.
- Odróżniaj dane potwierdzone od szacunków.
- Nie rozpoczynaj kampanii bez akceptacji użytkownika.
- Nie publikuj bez odpowiednich uprawnień.
- Korzystaj z dozwolonych metod dostępu do platform.
- Nie obchodź zabezpieczeń ani ograniczeń.

## 5. Moduły i ich współpraca

| Moduł | Odpowiedzialność | Status |
|---|---|---|
| **Campaign Discovery** | szukanie, wykrywanie i ranking kampanii Clipping.net | plan |
| **Campaign Manager** | brief, akceptacja, wymagania, zakazy, kraje, stawki | plan; Etap 1 ma już ustawienia języka |
| **Source Manager** | legalne źródła: pliki lokalne albo materiały z kampanii | częściowo: import `.mp4/.mov/.mkv` w Etapie 1 |
| **AI Clip Finder** | wybór najlepszych fragmentów z transkrypcji | Etap 2, otwarty PR #3 (heurystyka, nie model AI) |
| **Auto Editor** | render 9:16, napisy, dynamiczny montaż | plan |

`highlights` z Etapu 1 zostaje dla kompatybilności; właściwym wyborem fragmentów jest AI Clip Finder z Etapu 2.

## 6. Punkty akceptacji

1. Kampania: wybór kampanii wymaga akceptacji użytkownika.
2. Materiał: źródło i zgoda/licencja zapisane przed montażem.
3. Klipy: paczka do akceptacji przed publikacją.
4. Publikacja: tylko gdy istnieją uprawnienia do konta i kampanii.

## 7. Kolejność prac

1. Decyzja użytkownika o PR #3 (bez scalania bez zgody).
2. Szkielet Campaign Discovery i Campaign Manager z oznaczaniem potwierdzone vs szacunek.
3. Rozszerzenie Source Manager o materiały z kampanii.
4. Auto Editor: render 9:16 i napisy.
5. Powiadomienia w tle i monitoring budżetów w OpenBot.
6. Publikacja przez dostępne integracje, wyłącznie po akceptacji i z uprawnieniami.

## 8. Poza zakresem obecnego etapu

- realna integracja z Clipping.net i pobieranie live danych,
- automatyczne powiadomienia i monitoring kampanii,
- render i napisy,
- publikacja na TikToku,
- podłączenie prawdziwego lokalnego modelu AI do Clip Findera (obecnie działa heurystyka).

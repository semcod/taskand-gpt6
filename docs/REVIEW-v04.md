# Przegląd załączonego taskand.com v0.4

Podstawa: wyłącznie plik użytkownika `Wklejony tekst(6).txt`, 871 linii. Poniższe numery odnoszą się do tego pliku, nie do implementacji v0.5. Jest to przegląd statyczny, nie wynik uruchomienia załączonego instalatora.

## Elementy warte zachowania

Jeden Dockerfile z trybem bootstrap i daemon, zadawanie pytań, instalacja małymi procesami, rejestr `evolution/`, wyodrębniony landing oraz pomysł na przekazanie sterowania. Symulator w przeglądarce ułatwia wyjaśnienie procesu (198–235, 366–479). W nowej wersji zachowano ten model interakcji, ale nie potraktowano symulowanych komunikatów jako dowodów wykonania.

## Problemy blokujące operacyjność

| Miejsce | Ustalenie z kodu | Konsekwencja |
|---|---|---|
| 584–594 | Sam bootstrap wymaga wcześniej istniejącego Compose. | Pobranie jednego Dockerfile nie realizuje obiecanego pełnego startu. |
| 758–763, 779–782, 794–800 | Compose i instalator odwołują się do gateway, lecz w katalogu osadzonych plików nie ma jego Dockerfile. | Pakiet nie zawiera kompletnej ścieżki bramki HTTP. |
| 629–635, 682–687 | `plan()` zapisuje wynik do `/tmp/plan.raw`, ale przy niepustej odpowiedzi nie wypisuje go na stdout. Wywołujący przekierowuje stdout do `/tmp/plan.txt`. | Pomyślna odpowiedź modelu nie trafia do pliku odczytywanego przez dalszy parser. Dodatkowo brakuje parsowania `choices[0].message.content`. |
| 611, 670–675 | `yget()` porównuje pierwszy segment wiersza z `id`, `typ`, `z` bez normalizacji. W kolejce pierwsze pole to `- id`, a dalsze mają wcięcia. | Pokazany format zadań nie jest poprawnie odczytywany jako te klucze; domyślne wartości mogą skierować zadanie inną ścieżką. |
| 675–690 | Zadanie znika z inbox i trafia do done przed potwierdzeniem zakończenia procesu. | Utrata zadania lub pozorny sukces po awarii; `up -d` nie dowodzi wykonania. |
| 710–727 | Następca wykonuje tylko `docker compose ps` w pętli. | Nie przejmuje planowania i obsługi zadań. `restart: unless-stopped` starego nucleusa (756) nie jest trwałym przekazaniem roli. |
| 656–658 | Tworzenie repo jest zawsze publiczne, a każdy błąd create zostaje opisany jako „repo istnieje”. | Ujawnienie projektu i mylna obsługa braku uprawnień/sieci. Brakuje jawnego setupu uwierzytelniania Git push. |
| 614–616, 621–622 | `set -u` współistnieje z odczytem potencjalnie niezdefiniowanych zmiennych. | Część deklarowanych wartości domyślnych nie chroni przed zakończeniem procesu na niezdefiniowanej zmiennej. |
| 561–578, 638–645 | Dane wejściowe interpolowane przez `sed` do kodu i Dockerfile. | Znaki specjalne i złośliwe wartości mogą zmienić wygenerowany program. |
| 551–554 | Błąd `gh auth status` jest tolerowany, a potem drukowany jest znak powodzenia. | Status instalacji może sugerować sprawne poświadczenie mimo błędu. |
| 689, 724, 750–755 | Rozwijanie ścieżek Compose wewnątrz kontrolera i bind-mounty łączą ścieżki hosta z kontenerowymi. | Nie jest to przenośny model ścieżek; wymaga osobnej weryfikacji hosta, HOME i project directory. |

## Poświadczenia i Docker: interpretacja oparta na dokumentacji zewnętrznej

Mount `~/.config/gh` jako read-only nie daje pewności przeniesienia poświadczeń przechowywanych w systemowym keyringu. „Read-only” chroni zapis pliku, a nie ogranicza uprawnień tokenu w GitHub. W v0.5 jawnie używamy lokalnego `gh auth token`, importu stdin i dedykowanej kopii poświadczenia; ten kompromis jest opisany, nie przedstawiany jako Vault.

Docker socket oznacza administracyjną kontrolę nad silnikiem, nie małe lokalne uprawnienie. Samo umieszczenie agenta w kontenerze nie uzasadnia obietnicy bezpieczeństwa. Referencje zewnętrzne są w SOURCES.md.

## Wniosek

To sensowny demonstrator idei, lecz załączony pakiet nie potwierdza działającego bootstrapu i handoveru. Nowa implementacja generuje kompletne manifesty, rozdziela kontroler od nadzorcy, używa JSON/typowanych operacji, odróżnia przyjęcie zadania od skutku i pozostawia niepewne wyniki do uzgodnienia. Także nowy kod wymaga jeszcze rzeczywistych testów Docker i usług zewnętrznych.

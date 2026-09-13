# Raport weryfikacji taskand v0.5.0

Data: 12 września 2026. Raport dotyczy kodu w tej paczce. Nie jest certyfikatem bezpieczeństwa ani potwierdzeniem uruchomienia na każdym systemie.

## Wyniki

| Kontrola | Wynik i metoda |
|---|---|
| Testy rdzenia | 54 / 54, `python -m unittest discover -s tests -v`. |
| Python | Kompilacja modułów bez błędów składni. |
| Lokalne HTTP | 6 kontroli kontroler → nadzorca: odmowa bez tokenu, odczyt stanu, utworzenie i odczyt PPTX, dashboard, pytanie dla niejasnego zaimka, blokada wykonania bez zgody. |
| Interfejs | 7 kontroli DOM w Chromium przez `page.set_content`: prezentacja, zakładki uruchomienia, jawny brak obrazu w rejestrze, blokada wykonania offline, pytanie o referencję, brak poziomego overflow na obu widokach mobilnych. Brak błędów JavaScript. |
| PowerPoint | Rzeczywista prezentacja 12 slajdów, wyrenderowana przez LibreOffice i sprawdzona wizualnie. Automatyczny test nie wykrył overflow. |
| Pakowanie | Round-trip osadzonych źródeł Dockerfile, poprawny ZIP, eksport rzeczywistych plików projektu, odczyt Compose przez parser YAML. Jest to kontrola struktury, nie `docker build`. |

Testy HTTP używają jawnego `LocalTestRunner`: zaufane funkcje wykonują się lokalnie w Pythonie. Tego trybu **nie wybiera produkcyjny bootstrap** i nie stanowi on fallbacku przy błędzie Dockera. Kontroler i supervisor były odrębnymi serwerami HTTP w lokalnym harnessie; nie były kontenerami.

Testy adapterów dostawców używają odpowiedzi kontrolowanych przez test. Weryfikują m.in. prywatność repozytorium, brak nadpisania istniejącego repo i różnicę między zleceniem CI a jego powodzeniem. Nie potwierdzają dostępu do konkretnego konta.

## Najważniejsze scenariusze rdzenia

Walidacja typowanych komend i odrzucanie swobodnego shell; blokada nieznanych pól i przejścia poza ścieżkę; zakres organizacji i namespace; przypięcie referencji i wykrywanie nieaktualnej wersji; wersjonowanie, ukrywanie i przywracanie; rzeczywisty commit i odtwarzanie Git bundle; wymaganie zgody i hash planu; ograniczone cykle; zdarzenia z deduplikacją; STOP i deadline; brak automatycznego powtórzenia misji po restarcie; oddzielenie socketu i sekretów od kontrolera; kandydat kontrolera nie jest automatycznie aktywny; nowy adapter LLM nie może przejąć tokenu GitHub/GitLab.

## Czego nie potwierdzono

W środowisku przygotowania nie ma Docker CLI ani Docker Engine. Nie uruchomiono budowania obrazów, bootstrapu Compose, kontenerów potomnych, wdrożenia usługi ani rzeczywistego handoveru. Nie dostarczono klucza Z.ai, poświadczeń GitHub/GitLab ani nazwy docelowej organizacji. Nie wykonano połączenia z modelem, tworzenia repozytorium, PR/MR ani pipeline u dostawców. Nie opublikowano obrazu Docker Hub/GHCR ani strony pod domeną taskand.com.

Próba nawigacji zarządzanym Chromium do lokalnego serwera zakończyła się `ERR_BLOCKED_BY_ADMINISTRATOR`. Dlatego test HTTP i test DOM są **oddzielne**. Renderowanie przez `set_content` nie jest pełnym testem nawigacji, nagłówków CSP, mikrofonu ani działania aplikacji przez przeglądarkę podłączoną do serwera. Nie zmieniano polityki przeglądarki.

Nie testowano Windows, macOS, ARM, rootless Docker, zdalnych contextów Docker, wielowęzłowego klastra, awarii zasilania, odzyskiwania po częściowym zapisie, testów penetracyjnych ani nadawania uprawnień organizacyjnych.

## Zalecany pierwszy test u właściciela

1. Przejrzyj Dockerfile, SECURITY.md i manifest instalacyjny. Zbuduj w wydzielonym środowisku.
2. Uruchom `selftest` bez sieci i bez hostowych mountów, następnie `preview` bez socketu.
3. Bootstrap uruchom w trybie `fixture`, na osobnym silniku, bez produkcyjnych credentials. Utwórz prezentację i dashboard, zmień wersję i przywróć poprzednią.
4. Osobno przetestuj zaufaną aplikację-listę jako usługę oraz handover kontrolera. Sprawdź zachowanie przy błędzie.
5. Dopiero potem dodaj klucz LLM oraz token testowej organizacji. Utwórz prywatne testowe repo, nie repo produkcyjne. Zweryfikuj pliki i commit w usłudze.

Testy przechodzące lokalnie nie zastępują przeglądu dostarczanego przez LLM kodu ani kontroli uprawnień administracyjnego nadzorcy.

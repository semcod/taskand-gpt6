# taskand.com

**Od zdania do wersjonowanych artefaktów, projektów Git i procesów Docker.**

Taskand jest lokalnym warsztatem intencji. Wpisujesz zdanie, planista proponuje interpretację i typowane operacje, a po Twojej zgodzie nadzorca uruchamia odpowiednie procesy. Artefakty mają nazwy, wersje i historię. Docker Compose jest generowanym stanem systemu, nie plikiem dopisywanym przez model.

**Status: v0.5.0, implementacja referencyjna.** Kod rdzenia i HTTP sprawdzono lokalnie; w środowisku przygotowania nie było Docker Engine. Nie potwierdzono pełnego bootstrapu, rzeczywistych wywołań Z.ai/GitHub/GitLab ani wymiany działającego kontenera. Nie ma opublikowanego obrazu Docker Hub/GHCR i nie wdrożono strony pod domeną taskand.com. Zobacz [raport testów](docs/TEST_REPORT.md).

## Co zawiera ta wersja

| Obszar | Zakres implementacji |
|---|---|
| Start | Jeden samowystarczalny Dockerfile; interaktywny bootstrap; małe procesy instalacyjne; uruchomienie stacka Compose. |
| Edytor | Zdanie, korekty, plan operacyjny, DSL, efekty, lista artefaktów, historia misji, podgląd i pobieranie plików. |
| LLM | Z.ai `glm-5.3`, JSON Chat API, jawna walidacja; kolejne zgodne adaptery dodawane planem. |
| Artefakty | PPTX + HTML, dashboard HTML z filtrem, aplikacja-lista zadań z zaufanego szablonu, README, projekty z kodem. |
| Zmiany | Nowe rewizje zamiast nadpisania; ukrywanie (tombstone) i przywracanie. |
| Git | Rzeczywiste lokalne commity i trwały Git bundle. |
| GitHub | Repo w istniejącej organizacji, commit przez Git Data API, draft PR, dispatch i odczyt statusu Actions. |
| GitLab | Prywatny projekt w zatwierdzonym namespace, commit, draft MR, pipeline i status. W v0.5 tylko gitlab.com. |
| Usługi | Budowanie i uruchamianie lokalnej usługi Compose dla zaufanego szablonu app/service. |
| Misje | Limit czasu i przebiegów, odczyty cykliczne i na zdarzenie, deduplikacja identyfikatorów, STOP między krokami. |
| Ewolucja | Nowe artefakty, adaptery, usługi, wersje Compose; demonstracyjna promocja wydania kontrolera z rollback. |

To nie jest pełny parser gramatyczny ani uniwersalny agent GUI. Model może proponować dowolny kod jako **artefakt-kandydat**, ale domyślny executor nie wykonuje dowolnego shell ani nowego kodu bez osobnej ścieżki wydawniczej. Wersja demonstracyjna kontrolera zmienia wersję i powitanie, nie generuje samodzielnie nowych uprawnień lub logiki jądra. [Architektura i kierunek rozszerzeń](docs/ARCHITECTURE.md).

## 1. Najprostszy start: tylko Dockerfile

Wymagane: działający, aktualizowany Docker Engine z Compose oraz możliwość uruchamiania kontenerów Linux. Windows/macOS: Docker Desktop w trybie Linux containers. W przykładzie używany jest standardowy socket `/var/run/docker.sock`. Nietypowe instalacje, rootless i zdalne konteksty wymagają dostosowania konfiguracji — nie są automatycznie wykrywane.

Zapisz pobrany plik jako `Dockerfile` w pustym katalogu, przejrzyj go i zbuduj obraz:

```text
docker build -t taskand:0.5.0 -f Dockerfile .
```

Dockerfile zawiera jawny kod przez bloki `COPY` heredoc. Nie pobiera nieistniejącego instalatora z taskand.com, nie kopiuje `.env` z katalogu hosta. Budowanie wymaga sieci do pobrania obrazów bazowych i zależności. Tagi obrazów bazowych nie są niezmienne — przed wydaniem produkcyjnym przypnij sprawdzone digesty i pełny lock zależności.

### Opcja A: podgląd bez dostępu do silnika

```text
docker run --rm -p 127.0.0.1:8787:8787 taskand:0.5.0 preview
```

Otwórz `http://127.0.0.1:8787`. Landing page i przykłady planów są dostępne, ale wykonanie, poświadczenia i Docker Compose pozostają niedostępne. To nie jest „udana instalacja” pełnego systemu.

### Opcja B: pełny bootstrap

**Uwaga: kontener z dostępem do docker.sock uzyskuje administracyjne możliwości tego silnika. Docker nie czyni takiej aplikacji bezpieczną automatycznie. Używaj osobnego środowiska rozwojowego i nie podłączaj produkcyjnych credentials do nieprzejrzanego prototypu.**

To jedno polecenie, działające bez instalacyjnego skryptu bash:

```text
docker run --rm -it --mount type=bind,src=/var/run/docker.sock,dst=/var/run/docker.sock --mount type=volume,src=taskand-control,dst=/control --mount type=volume,src=taskand-work,dst=/work --mount type=volume,src=taskand-secrets,dst=/secrets --mount type=volume,src=taskand-client,dst=/client taskand:0.5.0 bootstrap
```

Bootstrap wymaga osobnego potwierdzenia dostępu do silnika i pyta o cel, organizację GitHub, planistę, limit czasu i uruchomienie. Klucz Z.ai można podać przez ukryte pytanie. Każdy z procesów `install.doctor`, `install.answers` ma zapisany Dockerfile i receipt. Przy skonfigurowanym LLM dochodzi `llm.probe`. Brak odpowiedzi modelu nie jest zastępowany pozornym sukcesem.

Na końcu dostaniesz adres:

```text
http://127.0.0.1:8787/app#token=LOKALNY_TOKEN
```

To miejsce do pisania zdań. Token daje lokalny dostęp administracyjny do taskand; nie udostępniaj adresu. Nie jest to klucz Z.ai. Możesz ponownie wyświetlić adres:

```text
docker exec taskand-controller python -m taskand where
```

Albo otworzyć shell zdaniowy:

```text
docker exec -it taskand-controller python -m taskand shell
```

Polecenia shellu taskand: `examples`, `status`, `exit` albo zdanie. Nie jest to arbitralna powłoka systemowa.

### Opcja C: bootstrap przez Compose

Po pobraniu pełnego pakietu:

```text
docker compose build bootstrap
docker compose run --rm bootstrap
```

Plik w katalogu projektu opisuje instalator. Runtime `docker-compose.yaml` jest oddzielnym, wersjonowanym plikiem w wolumenie `taskand-control`. Nie myl obu manifestów.

### Opcja D: gotowy obraz z rejestru

Pakiet nie udaje, że `taskand/bootstrap` już istnieje w Docker Hub. Po opublikowaniu własnego obrazu pod zweryfikowanym digestem można pominąć budowanie, ustawić `TASKAND_SEED_IMAGE` na pobrany obraz i uruchomić ten sam bootstrap. [Publikowanie obrazu](docs/PUBLISHING.md).

## 2. Z.ai i `.env`

Skopiuj `.env.example` do `.env`, wpisz własny klucz i dodaj `--env-file .env` **przed nazwą obrazu** w poleceniu `docker run`. Przy Compose plik `.env` jest odczytywany przez Compose i jawnie wybrane wartości trafiają do instalatora.

```dotenv
TASKAND_LLM_API_KEY=TWÓJ_KLUCZ
TASKAND_LLM_MODEL=glm-5.3
TASKAND_LLM_BASE_URL=https://api.z.ai/api/paas/v4
```

Dla GLM Coding Plan wybierz w bootstrapie `coding`, pozostawiając `TASKAND_LLM_BASE_URL` puste, albo jawnie ustaw `https://api.z.ai/api/coding/paas/v4`. Nie ma cichego przełączania endpointów ani modelu. Jawna wartość `.env` ma pierwszeństwo przed wyborem `coding`.

Klucz jest zapisany w osobnym wolumenie `taskand-secrets`, poza obrazem i repo. W tej referencyjnej wersji to plik z prawami 0600 w katalogu 0700, **nie szyfrowany Vault**. Model otrzymuje zdanie i specyfikacje kontekstu, nie tokeny GitHub/GitLab. W UI nie wklejaj żadnych sekretów.

GLM-5.3 w tej integracji używa `thinking.type=enabled`, `reasoning_effort=low`, `response_format=json_object`. Schemat operacji walidowany jest niezależnie od modelu. Odpowiedź niepełna, nierozpoznana operacja lub brak argumentu blokuje plan. Tryb `fixture` jest deterministycznym katalogiem przykładów, jawnie oznaczonym — nie zastępuje automatycznie niedziałającego API.

## 3. Pierwsze zadanie: projekt taskand na GitHub

Zakładamy, że istnieje organizacja i Twoje konto ma w niej odpowiednie prawa. Taskand tworzy **repozytorium**, nie organizację ani tablicę GitHub Projects.

Zalogowanie lokalnego `gh` nie jest dziedziczone przez kontener. Zamiast montować plik konfiguracyjny zależny od keyringu, jawnie przekaż token na stdin:

```text
gh auth token --hostname github.com | docker run --rm -i --mount type=volume,src=taskand-secrets,dst=/secrets taskand:0.5.0 credentials import github
```

To polecenie uruchamiasz na **hoście**, gdzie działa Twoje zalogowane `gh`. Sam token nie występuje w argumentach procesu ani historii poleceń. Taskand przechowuje jednak jego lokalną kopię; może być długowieczny i mieć szerokie prawa. Docelowo preferuj token instalacji GitHub App o małym zakresie i ograniczonej ważności. Import nie gwarantuje uprawnień do tworzenia repozytorium w organizacji, SSO ani zapisywania workflows.

Worker używa następnie GitHub REST API z tym poświadczeniem. Nie jest to wykonywanie dowolnych komend hostowego `gh` ani automatyczne czytanie systemowego magazynu kluczy.

W shellu lub przeglądarce wpisz (zamień organizację na wybraną przy instalacji):

```text
Stworz projeckt taskand w organizacji moja-org na github z redme.
```

Plan obejmuje eksport rzeczywistych źródeł taskand jako artefaktu `project`, lokalny commit/bundle, utworzenie prywatnego repozytorium i commit plików przez API. Sprawdź DSL, organizację, repo i pliki. Dopiero `ZATWIERDZAM` uruchamia operacje. Repozytorium publiczne wymaga dodatkowo wpisania dokładnej nazwy `ORG/REPO`. Istniejące repo nie jest automatycznie nadpisywane; do zmian służy osobny draft PR.

Zadanie może pozostawić częściowy rezultat, np. utworzone repo bez zakończonego commitu, jeśli API zawiedzie. Stan niepewny wymaga uzgodnienia ze stanem GitHub przed ponowieniem. Nie ma obietnicy transakcyjnego rollbacku cudzej usługi.

## 4. Praktyczna ścieżka: artefakty → Git → usługi

W katalogu [examples](examples/sentences.json) są 22 zdania, normalizacje, korekty i oczekiwane plany. Przykłady z UI działają w trybie `fixture` bez modelu, a arbitralne warianty wymagają LLM.

```text
Zrob prezntacje o taskand na 5 slajdach.
W prezntacji pitch zmien tytul na „System, który rozwijasz zdaniem”.
Stwurz dashbord sprzedazy z przykladowymi danymi.
W dashboardzie sprzedaz ustaw Luty na 220.
Usun dashboard sprzedaz z widoku, zachowaj historie.
Przywroc sprzedaz do wersji 1.
Zrob aplikacje lista-zadan z trzema krokami: opisz, sprawdz, zatwierdz.
Uruchom aplikacje lista-zadan jako usluge lokalna na porcie 8801.
Dodaj CI github do projektu taskand, ale go nie uruchamiaj.
Wyslij zmiany taskand jako pull requst do moja-org/taskand, bez merge.
```

Prezentacje to rzeczywiste pliki PPTX i HTML. Dashboard ma jawne dane i lokalny filtr. App/service w tej wersji oznacza zaufany szablon listy zadań; dowolny kod generowany przez model może powstać jako projekt, ale nie jest automatycznie wykonywany przez `service.deploy`.

Pipeline można zlecić operacją `ci.trigger`; jej rezultat `accepted` nie jest równoznaczny z udanym CI. Sprawdź `ci.status`, identyfikator przebiegu i commit. Workflows utworzone w PR nie są dostępne do dispatch z gałęzi `main`, dopóki odpowiednie zmiany nie zostaną tam zatwierdzone.

GitLab: importuj osobny token jako `gitlab`, zatwierdź namespace przez `configure gitlab-namespace ID`, a dla już istniejącego projektu również `configure gitlab-project ID`. Ustawienia organizacji/namespace to osobna operacja administratora, nie uprawnienie nadawane przez LLM.

## 5. Kolejny adapter przez rozmowę

Przykład dla zgodnego dostawcy HTTPS:

```text
Dodaj adapter LLM o nazwie firmowy, base_url https://llm.example.com/v1,
model firmowy-model i credential_ref llm-firmowy. Nie wybieraj go jeszcze.
```

To przykład adresu, nie istniejąca usługa. Po zatwierdzeniu rejestracji importuj jej własny klucz pod nazwą `llm-firmowy`, a potem powiedz „Wybierz adapter firmowy”. Tokeny `github` i `gitlab` nie mogą zostać wykorzystane jako sekrety nowego adaptera LLM. Nowy protokół narzędziowy, GUI lub system operacyjny wymaga nowego kodu-adaptera i osobnego przeglądu — sama zmiana nazwy dostawcy go nie implementuje.

## 6. Ewolucja Compose i kontrolera

Nadzorca tworzy pełne, atomowe rewizje manifestu. JSON zapisany jako `docker-compose.yaml` jest zgodnym YAML 1.2. Historia znajduje się w `compose-history`. Process Dockerfile, parametry przekazane przez stdin i receipt są odrębne. Nie generujemy nowego kodu tylko dlatego, że zmieniła się wartość parametru.

```text
Przygotuj kolejna wersje kontrolera 0.5.1 z powitaniem „Budujemy razem”.
Przetestuj i aktywuj kontroler 0.5.1, cofnij przy bledzie.
```

Kandydat ma Dockerfile dziedziczący z lokalnego seed, plik metadanych i hash. Promocja buduje obraz, uruchamia testy, zmienia obraz `controller`, sprawdza healthcheck i próbuje przywrócić poprzedni obraz przy błędzie. Zewnętrzny nadzorca zachowuje stan i trwające misje; kontroler jest bezstanowy. To demonstracja bezpiecznej *struktury* handoveru, nie dowód bezpiecznej automatycznej zmiany dowolnego kodu.

Sam nadzorca, broker poświadczeń i granice uprawnień nie są automatycznie zmieniane przez model. Ich aktualizacja jest osobnym wydaniem zatwierdzanym przez właściciela. Nie ma nieskończonej pętli „generuj wszystko aż do AGI”.

## 7. Czas, cykle, zdarzenia i zatrzymanie

Ustaw tryb, limit minut i przebiegów w UI. W v0.5 cykle i zdarzenia powtarzają wyłącznie odczyty `taskand.inspect` i `ci.status`. Każda zmiana wymaga nowego zatwierdzonego planu. Zdarzenie ma identyfikator deduplikacji; ręczny przycisk dostarcza rzeczywiste zdarzenie do kolejki. API `/api/event` wymaga tokenu. Bezpośrednie webhooki GitHub/GitLab z weryfikacją podpisu są rozszerzeniem do dodania, nie istniejącą bramką publiczną.

Deadline i STOP są sprawdzane między krokami. Operacja już wysłana do zewnętrznej usługi nie może zostać atomowo cofnięta; może też zakończyć się po terminie misji. Restart podczas pracy oznacza `NEEDS_RECONCILIATION`, a nie automatyczne ponowienie zapisu. To system jednego nadzorcy z blokadą pliku, nie klaster HA.

## 8. Obsługa i eksport

```text
docker exec taskand-supervisor docker compose -p taskand -f /control/docker-compose.yaml ps
docker logs taskand-supervisor
docker exec taskand-supervisor python -m taskand compose print
```

Eksport kodu (ZIP przez stdout):

```text
docker run --rm taskand:0.5.0 export > taskand-export.zip
```

Uwaga na binarne przekierowania w starszym Windows PowerShell: bezpieczniej użyć przycisku pobrania pakietu w przeglądarce albo PowerShell 7.4+ / narzędzia zachowującego bajty stdout.

Zapisz manifest runtime na hoście:

```text
docker exec taskand-supervisor python -m taskand compose print > taskand-runtime.yaml
```

Następnie możesz używać `docker compose -p taskand -f taskand-runtime.yaml ps` lub świadomie `down`. Nie dodawaj `-v`; dane i poświadczenia znajdują się w nazwanych wolumenach. Zatrzymanie samego panelu nie zatrzymuje wdrożonych usług.

Aby uruchamiać procesy na serwerze, zainstaluj taskand na tym serwerze i korzystaj z zabezpieczonego dostępu do lokalnego panelu, np. tunelu SSH. Ten seed nie ma uniwersalnego zdalnego executora SSH, Windows Service, systemd ani GUI. [Dalsza architektura](docs/ARCHITECTURE.md).

## Weryfikacja dla dewelopera

```text
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m taskand dockerfile > Dockerfile
```

[Bezpieczeństwo](SECURITY.md) · [Przegląd alternatywy v0.4](docs/REVIEW-v04.md) · [Źródła techniczne](docs/SOURCES.md).

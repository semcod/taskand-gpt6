# taskand — architektura ewolucyjna

## Jeden rejestr, wiele rodzajów rezultatów

Główną jednostką jest wersjonowany artefakt: identyfikator, rodzaj, specyfikacja, pliki, hashe i historia. Przykłady: `artifact://pitch@2`, `artifact://sprzedaz@3`, `artifact://taskand@1`. Repozytorium, uruchomiona usługa i obraz są odrębnymi zasobami powiązanymi z tym artefaktem. Usunięcie jednego nie implikuje usunięcia wszystkich.

Język naturalny → interpretacja → IR → typowane operacje → zatwierdzony plan → procesy → dowody efektów. DSL jest czytelnym widokiem IR, a nie tekstem wysyłanym do `sh -c`.

Warstwa plikowa/semantyczna powinna być rozwijana jako wspólny Artifact API. Specjalistyczne adaptery prezentacji, dashboardów, kodu, projektów i usług używają tej samej historii. Aktualna implementacja ma pełne rewizje, nie rozbudowany semantyczny diff każdego formatu. Szczegółowa edycja slajdu lub danych jest realizowana przez nową specyfikację, nie bezpośredni patch binarnego PPTX.

## Warstwy wykonawcze

```text
bootstrap (interaktywny, kończy po instalacji)
  ├─ install.doctor.Dockerfile
  ├─ install.answers.Dockerfile
  └─ llm.probe.Dockerfile, gdy skonfigurowano model
                ↓
       wersjonowany docker-compose.yaml
                ↓
 controller / kompilator / API / UI    ← wymienne wydania
                ↓ wąskie żądania, token
 supervisor / stan / scheduler / polityka / broker
       ├─ znane workery jednorazowe (profiles: jobs)
       ├─ lokalne usługi app/service
       ├─ artefakty i lokalne Git bundle
       └─ Z.ai / GitHub / GitLab
```

Kontroler kompiluje propozycję, ale kernel waliduje ją ponownie. Stan oraz prawa do wykonania nie znikają przy wymianie kontrolera. Chroniony nadzorca jest mechanizmem odzyskiwania, nie agentem samodzielnie podnoszącym swoje uprawnienia.

## Compose jako rezultat kompilacji

Każda aktualizacja generuje cały dokument z typowanej struktury. Zapis jest atomowy, poprzednie rewizje pozostają w `compose-history`. Procesy nie dostają dowolnych `volumes`, `privileged`, `network_mode: host`, urządzeń czy Docker socketu z odpowiedzi LLM.

Nazwane wolumeny eliminują pomylenie ścieżek hosta i kontenera. Build contexts są lokalnie zapisywane i wysyłane przez CLI, a nie interpretowane jako mounty po stronie zdalnego hosta. Ta implementacja zakłada jeden lokalny silnik Docker, nie wielowęzłowy klaster.

## Ewolucja funkcjonalna i wydawnicza

Poziom 1: nowa specyfikacja artefaktu, nowy alias/adapter deklaratywny, nowe dane. Można je walidować bez wykonania arbitralnego kodu.

Poziom 2: nowy projekt z kodem i testami. LLM może go wygenerować, ale kod pozostaje kandydatem. Następne kroki: local Git → PR/MR → niezależne testy → człowiek/odrębna polityka wydawnicza → obraz z digestem i podpisem.

Poziom 3: wymiana implementacji koordynacji. Obraz musi zachować protokół API, kompatybilność stanu i healthcheck. Seed demonstruje ten mechanizm nowym wydaniem kontrolera z metadanymi/powitaniem; nie wykonuje autonomicznego przepisywania jądra. Zmiana nadzorcy, brokera sekretów, zasad STOP, kluczy zaufania i limitów to osobna autoryzacja właściciela.

Kontroler nie rezygnuje z pracy po liczniku „liczba wygenerowanych procesów”. Planowany handover wymaga sprawdzenia następcy, trwałego stanu oraz próby rollbacku. W klastrze potrzebne byłyby lease i fencing tokens; blokada pliku w tej wersji dotyczy wyłącznie jednego współdzielonego systemu plików i nie jest rozproszonym konsensusem.

## Prawdziwa autonomia: kontrakt misji

Misja ma zatwierdzony cel tekstowy, przypięty plan, limit czasu, limit przebiegów, trigger i efekty. Sukces obecnej implementacji oznacza zakończenie zatwierdzonych kroków/przebiegów; nie jest dowodem osiągnięcia dowolnego abstrakcyjnego celu biznesowego. Docelowo cel powinien mieć maszynowo sprawdzalny predykat, np. „wszystkie issue z zestawu X mają zaakceptowany PR i zielone testy dla commit SHA”.

Cykle w seed powtarzają odczyty. Nie ma automatycznej pętli LLM generującej kolejne mutacje bez kontroli kosztów. Następną wersję warto rozszerzyć o: limit kosztu i tokenów, dedykowany plan naprawczy, niezależny evaluator celu oraz automatyczne zgody tylko dla uprzednio dozwolonych efektów niskiego ryzyka.

## GUI, browser, system services i serwery

Dotychczasową ideę adapterów zachowujemy jako kierunek architektury. To wydanie nie zawiera natywnych workerów UI Automation/AX/AT-SPI ani uniwersalnego drivera Playwright do cudzych aplikacji. Nie należy utożsamiać panelu w przeglądarce z automatyzacją całej przeglądarki.

Projekt `app/service` można uruchomić w tym samym Dockerze lokalnie lub na serwerze, na którym zainstalowano taskand. Dla zdalnych miejsc docelowych potrzebny jest uprawniony agent, tożsamość maszyny i jawny deployment target. Dla systemd/Windows Service/launchd potrzebny jest adapter platformowy. Zdalne dane nie mogą automatycznie nadawać mu dodatkowych uprawnień.

## Ochrona stanu i dostępu

Cztery wolumeny: `taskand-control` (konfiguracja, plany, Compose), `taskand-work` (artefakty i bundle), `taskand-secrets` (poświadczenia), `taskand-client` (token panelu). Kontroler widzi tylko ostatni. Procesy zadaniowe otrzymują JSON stdin i nie montują całego workspace ani sekretów. Receipt ma hash żądania bez pola credential, status i hash rezultatu.

To nie jest jeszcze produkcyjna infrastruktura z Vault, RBAC, niezmienialnym audytem, HSM czy migracjami klastra. Granice i brakujące mechanizmy opisuje SECURITY.md.

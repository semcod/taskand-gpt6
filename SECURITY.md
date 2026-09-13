# Granice bezpieczeństwa taskand 0.5

To referencyjny prototyp bez niezależnego audytu bezpieczeństwa. Uruchamiaj go w odrębnym środowisku Docker/VM. Nie przedstawiaj go jako „bezpiecznego, ponieważ jest w kontenerze”.

## Granice zaufania

Nadzorca (`supervisor`) ma dostęp do docker.sock i może tym samym uzyskać kontrolę administracyjną nad tym silnikiem oraz zasobami hosta. Jego kod, zależności i wejścia muszą być zaufane. Filtracja w API ogranicza zwykłe wywołania, ale nie chroni hosta po przejęciu samego nadzorcy.

Edytor/kontroler nie ma socketu i poświadczeń dostawców. Jednorazowe workery mają znaną operację, ograniczenia pamięci/procesów, read-only root filesystem, użytkownika nie-root i brak sieci dla lokalnych obliczeń. Workery LLM oraz GitHub/GitLab mają dostęp do sieci; HTTPS i stałe adresy w adapterach nie zastępują osobnego egress proxy/firewalla. Dowolny kod modelu pozostaje artefaktem-kandydatem.

Token panelu jest kluczem administracyjnym całej tej instalacji. To nie system wielu użytkowników z RBAC. Port panelu jest publikowany na loopback, ale administrator musi sprawdzić firewall, konfigurację Docker i sieci hosta. Bezpośrednie wystawianie panelu do Internetu nie jest wspieranym scenariuszem.

## Poświadczenia

Magazyn seed: osobny wolumen, katalog 0700, pliki 0600, bez szyfrowania aplikacyjnego. Sekrety mogą pozostać w pamięci procesu, backupie lub pliku wolumenu. Są przekazywane do właściwego workera przez stdin, nie przez Dockerfile, ARG lub jawne parametry CLI. Administrator Dockera ma możliwość odczytu zasobów kontenerów — mount ro tego nie zmienia.

`gh auth token` jawnie eksportuje token konta. To nie jest token krótkotrwały tylko dlatego, że trafił do kontenera. Potrzebne są minimalne scope, rotacja i unieważnienie u dostawcy. Nowy adapter LLM ma osobny sekret `llm-NAZWA`, nie token GitHub/GitLab. Odmowa redirectów zapobiega przesyłaniu Authorization do innego adresu w odpowiedzi HTTP.

Nie ma pełnego skanera treści na sekrety. Zakazane nazwy plików `.env` nie wykrywają tokenu w dowolnym README. Przed publikacją przeglądaj diff i uruchom niezależne skanowanie sekretów. Modelowi nie należy przekazywać w zdaniu prywatnych kluczy ani haseł.

## Zgody, rollback i niepewność

Plan jest przechowywany po stronie nadzorcy, ma SHA-256, wygasa i wymaga jawnego potwierdzenia. Wersje artefaktów są przypięte. Zmiana tekstu unieważnia zgodę w UI. Publiczne repo wymaga dodatkowego wskazania celu.

Usunięcie artefaktu oznacza tombstone. Nie usuwa jego historii, zdalnego repo ani wdrożonej usługi. Cofnięcie obrazu nie cofa skutków w GitHub, GitLab lub zewnętrznych systemach. Trwającego API nie można transakcyjnie zatrzymać. Nieznany efekt po awarii nie jest ponawiany automatycznie.

## Przed publicznym wydaniem

Przypnij digesty obrazów, pełne wersje zależności i sumy pakietów; dodaj SBOM, skanowanie i podpisy. Przenieś budowanie niezaufanego kodu na osobny builder. Wprowadź Vault/GitHub App, oddziel klucze użytkownika i kontrolera, ogranicz egress, dodaj uwierzytelnianie wieloużytkownikowe, audyt niezmienialny oraz testy awarii. Sprawdź modele uprawnień organizacji, ochronę gałęzi i środowisk CI/CD. Sam plik workflow nie włącza ochrony środowiska w ustawieniach serwisu.

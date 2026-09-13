# Repozytorium, landing i dystrybucja obrazu

Nie opublikowano jeszcze tego projektu w organizacji GitHub, na Docker Hub/GHCR ani pod taskand.com. Nazwy z poniższych poleceń są placeholderami i muszą zostać zastąpione wartościami właściciela.

## Repozytorium

Pierwsze zdanie z README tworzy prywatne repozytorium `ORG/taskand` po zatwierdzeniu. W razie istniejącego repo powstaje blokada, nie nadpisanie. Konfiguracja GitHub Projects jako tablicy prac jest odrębnym adapterem do dodania.

## Publikowanie obrazu bez skryptu instalacyjnego

Zaloguj się do wybranego rejestru jego oficjalnym mechanizmem, przejrzyj Dockerfile i testy, a następnie wykonaj we własnym środowisku:

```text
docker build -t TWOJ_NAMESPACE/taskand:0.5.0 .
docker run --rm --network none --read-only --tmpfs /tmp:rw,nosuid,size=256m TWOJ_NAMESPACE/taskand:0.5.0 selftest
docker push TWOJ_NAMESPACE/taskand:0.5.0
```

Przed publicznym wydaniem potrzebne są: przypięcie bazowych digestów i pełnych zależności, SBOM, skanowanie, podpisy, przegląd bezpieczeństwa, testy Docker Desktop Linux/Windows/macOS oraz dry-run na izolowanym silniku. Zachowaj wynikowy digest; nie ogłaszaj niezweryfikowanego `latest` jako tożsamości wydania.

W bootstrapie z pobranego obrazu dodaj `-e TASKAND_SEED_IMAGE=TWOJ_NAMESPACE/taskand@sha256:DIGEST`, a tę samą referencję podaj jako obraz `docker run`. Pozostałe mounty są identyczne jak w README. Nazwa taskand:0.5.0 w przykładowym imporcie credentials powinna wtedy także wskazywać ten rzeczywisty obraz albo lokalny tag nadany świadomie.

## Landing

Katalog `web` zawiera landing i warsztat. `docker run ... taskand:0.5.0 preview` udostępnia landing oraz endpointy pobrania źródłowego Dockerfile/ZIP. Publiczny landing nie wymaga Docker socketu, tokenów ani uruchomionego nadzorcy. Przy publicznym serwowaniu użyj zaufanego reverse proxy/TLS i wyłącznie trybu preview, nigdy panelu administracyjnego.

Samodzielny plik HTML dołączony do dostawy jest wygodnym podglądem offline. Dokumentacja wygenerowanego repo zawiera ten sam bazowy landing, lecz bez ogromnego zagnieżdżonego pakietu binarnego.

## CI a CD

`ci.prepare` przygotowuje workflow. `ci.trigger` go zleca. `ci.status` odczytuje rezultat, a nie zapewnia automatycznego merge. Produkcyjny deployment powinien być oddzielnym zatwierdzanym jobem, ze środowiskiem chronionym u dostawcy i odniesieniem do konkretnego SHA/digestu. Wygenerowanie pola `environment` w YAML nie konfiguruje samoczynnie zasad ochrony w ustawieniach GitHub/GitLab.

Na własnym serwerze można uruchomić ten sam stack lokalny. Nie ma w tej wersji gotowego globalnego adaptera SSH wdrażającego do dowolnego serwera ani automatycznej instalacji systemd/Windows Service.

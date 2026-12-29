# Kanały: dane i pobieranie

Publiczna część aplikacji „Kanały” na Google TV, przewodnika po darmowych polskich kanałach. Kod aplikacji jest gdzie indziej.

- `epg.json`: program TV na dziś i jutro, godziny w UTC. Sam się odświeża codziennie rano.
- `kanaly.channels.xml`: lista kanałów do pobrania.
- `skrypty/`: zamiana programu TV na `epg.json` i testy.

Program pobiera [iptv-org/epg](https://github.com/iptv-org/epg) ze strony programtv.onet.pl. Gdy pobranie się nie uda, zostaje poprzedni plik.

Nie ma tu strumieni ani list kanałów do odtwarzania.

"""Zamienia program TV z iptv-org/epg (XMLTV) na mały epg.json dla aplikacji.

Użycie: python3 skrypty/epg.py guide.xml epg.json
"""
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

LISTA_KANALOW = Path(__file__).parent.parent / "kanaly.channels.xml"
MIN_POZYCJI = 5
"""Tyle programów musi mieć kanał na najbliższą dobę, żeby uznać pobranie za udane."""


def czysty_tytul(tekst):
    """„Rodzinka.pl , odc. 114 : Dziadkowie” → „Rodzinka.pl”. Spacja przed znakiem odróżnia to od zwykłego tytułu."""
    return re.split(r" , odc\. | : ", " ".join((tekst or "").split()))[0].strip()


def wczytaj(xml):
    """Kanał → lista programów (start, koniec, tytuł), posortowana i bez powtórzeń."""
    starty = {}
    for p in ET.fromstring(xml).iter("programme"):
        tytul = czysty_tytul(p.findtext("title"))
        if tytul:
            start = datetime.strptime(p.get("start"), "%Y%m%d%H%M%S %z").astimezone(timezone.utc)
            starty.setdefault(p.get("channel"), {})[start] = tytul
    wynik = {}
    for kanal, programy in starty.items():
        kolejne = sorted(programy)
        # Źródło nie podaje końca. Koniec to początek następnego, a ostatni bez następnego odpada.
        wynik[kanal] = [(a, b, programy[a]) for a, b in zip(kolejne, kolejne[1:])]
    return wynik


def czy_dobre(programy, teraz):
    """Dane są dobre, gdy obejmują tę chwilę i mają sensowną liczbę pozycji na najbliższą dobę."""
    najblizsze = [p for p in programy if p[1] > teraz and p[0] < teraz + timedelta(days=1)]
    return len(najblizsze) >= MIN_POZYCJI and najblizsze[0][0] <= teraz


def polacz(nowe, poprzednie, kanaly, teraz):
    """Kanał bez dobrych nowych danych zostaje przy poprzednich. Zwraca (wynik, kanały bez nowych danych)."""
    wynik, bez_nowych = {}, []
    for kanal in kanaly:
        if czy_dobre(nowe.get(kanal, []), teraz):
            wynik[kanal] = nowe[kanal]
        else:
            bez_nowych.append(kanal)
            wynik[kanal] = [p for p in poprzednie.get(kanal, []) if p[1] > teraz]
    return wynik, bez_nowych


def zapis(czas):
    return czas.strftime("%Y-%m-%dT%H:%M:%SZ")


def do_json(kanaly, teraz):
    linie = [
        f"  {json.dumps(k)}: "
        + json.dumps(
            [{"od": zapis(a), "do": zapis(b), "tytul": t} for a, b, t in programy],
            ensure_ascii=False,
            separators=(",", ":"),
        )
        for k, programy in kanaly.items()
    ]
    return f'{{"utworzono":"{zapis(teraz)}","kanaly":{{\n' + ",\n".join(linie) + "\n}}\n"


def z_json(tekst):
    czas = lambda s: datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return {
        k: [(czas(p["od"]), czas(p["do"]), p["tytul"]) for p in programy]
        for k, programy in json.loads(tekst)["kanaly"].items()
    }


def main(plik_xml, plik_json, teraz=None):
    teraz = teraz or datetime.now(timezone.utc)
    kanaly = [k.get("xmltv_id") for k in ET.parse(LISTA_KANALOW).getroot()]
    cel = Path(plik_json)
    try:
        nowe = wczytaj(Path(plik_xml).read_text(encoding="utf-8"))
    except (OSError, ET.ParseError) as blad:
        print(f"::error::Nie da się odczytać programu TV: {blad}")
        return 1
    poprzednie = z_json(cel.read_text(encoding="utf-8")) if cel.exists() else {}
    wynik, bez_nowych = polacz(nowe, poprzednie, kanaly, teraz)
    if len(bez_nowych) == len(kanaly):
        print("::error::Żaden kanał nie ma programu. Zostaje poprzedni plik.")
        return 1
    for kanal in bez_nowych:
        print(f"::warning::{kanal}: brak nowego programu, zostaje {len(wynik[kanal])} poprzednich pozycji")
    tymczasowy = cel.with_name(cel.name + ".tmp")
    tymczasowy.write_text(do_json(wynik, teraz), encoding="utf-8")
    os.replace(tymczasowy, cel)
    print(f"Zapisane: {len(kanaly) - len(bez_nowych)} z {len(kanaly)} kanałów, {sum(map(len, wynik.values()))} programów")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))

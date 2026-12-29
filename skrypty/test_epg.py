import contextlib
import io
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import epg

TERAZ = datetime(2026, 12, 29, 5, 0, tzinfo=timezone.utc)


def xml(kanaly):
    """Kanał → lista (minuty od TERAZ, tytuł)."""
    p = "".join(
        f'<programme start="{(TERAZ + timedelta(minutes=m)):%Y%m%d%H%M%S} +0000" stop="x" channel="{k}">'
        f"<title>{t}</title></programme>"
        for k, lista in kanaly.items()
        for m, t in lista
    )
    return f"<tv>{p}</tv>"


def doba(start=-30, ile=30):
    return [(start + 60 * i, f"Program {i}") for i in range(ile)]


class EpgTest(unittest.TestCase):
    def uruchom(self, tresc, poprzedni=None):
        with tempfile.TemporaryDirectory() as d:
            we, wy = Path(d, "guide.xml"), Path(d, "epg.json")
            we.write_text(tresc, encoding="utf-8")
            if poprzedni:
                wy.write_text(poprzedni, encoding="utf-8")
            self.log = io.StringIO()
            with contextlib.redirect_stdout(self.log):
                kod = epg.main(we, wy, TERAZ)
            return kod, wy.read_text(encoding="utf-8") if wy.exists() else None

    def test_tytuly(self):
        for surowy, czysty in {
            "Rodzinka.pl , odc. 114 : Dziadkowie kontratakują": "Rodzinka.pl",
            "Giganci nauki : Marian Rejewski": "Giganci nauki",
            "Skoki narciarskie: Turniej Czterech Skoczni - 1. seria": "Skoki narciarskie: Turniej Czterech Skoczni - 1. seria",
            "Ja, Frankenstein": "Ja, Frankenstein",
            "  Na   Wspólnej ": "Na Wspólnej",
        }.items():
            self.assertEqual(epg.czysty_tytul(surowy), czysty)

    def test_koniec_to_poczatek_nastepnego_a_ostatni_odpada(self):
        lista = epg.wczytaj(xml({"tvn": [(60, "B"), (0, "A"), (60, "B"), (100, "C")]}))["tvn"]
        self.assertEqual([(t, (b - a).seconds // 60) for a, b, t in lista], [("A", 60), ("B", 40)])

    def test_czas_z_innej_strefy_trafia_do_utc(self):
        tresc = '<tv>' + "".join(
            f'<programme start="{s}" channel="tvn"><title>{t}</title></programme>'
            for s, t in [("20270328015000 +0100", "Przed zmianą"), ("20270328030000 +0200", "Po zmianie")]
        ) + "</tv>"
        [(a, b, _)] = epg.wczytaj(tresc)["tvn"]
        self.assertEqual((epg.zapis(a), epg.zapis(b)), ("2027-03-28T00:50:00Z", "2027-03-28T01:00:00Z"))

    def test_kanal_bez_nowych_danych_zostaje_przy_poprzednich(self):
        _, wczoraj = self.uruchom(xml({"tvn": doba(), "polsat": doba()}))
        kod, dzis = self.uruchom(xml({"tvn": [(m, "Nowy") for m, _ in doba()], "polsat": doba(ile=3)}), wczoraj)
        dane = epg.z_json(dzis)
        self.assertEqual(kod, 0)
        self.assertEqual(dane["tvn"][0][2], "Nowy")
        self.assertEqual(dane["polsat"], epg.z_json(wczoraj)["polsat"])
        self.assertIn("::warning::polsat", self.log.getvalue())

    def test_puste_albo_zepsute_nie_nadpisuje(self):
        _, wczoraj = self.uruchom(xml({"tvn": doba()}))
        for zle in ("<tv></tv>", "", "<html>Zablokowane", xml({"tvn": doba(start=600)})):
            kod, dzis = self.uruchom(zle, wczoraj)
            self.assertEqual((kod, dzis), (1, wczoraj), zle[:20])

    def test_brak_kanalu_to_pusta_lista_a_nie_brak_klucza(self):
        _, dzis = self.uruchom(xml({"tvn": doba(), "obcy": doba()}))
        dane = epg.z_json(dzis)
        self.assertEqual(dane["polsat"], [])
        self.assertEqual(len(dane), 11)
        self.assertNotIn("obcy", dane)


if __name__ == "__main__":
    unittest.main()

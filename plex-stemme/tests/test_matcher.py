import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from matcher import Titel, find_titel, fortolk, normaliser  # noqa: E402


def t(titel, type_="movie", original=None):
    navne = [normaliser(titel)] + ([normaliser(original)] if original else [])
    return Titel(titel, titel, type_, navne=navne)


BIBLIOTEK = [
    t("Matador", "show"),
    t("Det forsømte forår"),
    t("Olsen-banden på sporet"),
    t("Up"),
    t("Borgen", "show"),
    t("Klovn: The Movie"),
    t("Ringenes Herre: Eventyret om Ringen", original="The Lord of the Rings: The Fellowship of the Ring"),
    t("Vild med dans", "show"),
]


def find(saetning):
    k = fortolk(saetning)
    assert k.handling == "afspil", k
    fund = find_titel(k.tekst, BIBLIOTEK)
    return fund.titel.titel if fund else None


def test_hele_saetninger():
    assert find("Jeg vil gerne se Matador") == "Matador"
    assert find("vis det forsømte forår") == "Det forsømte forår"
    assert find("Kan du sætte Olsen banden på sporet på?") == "Olsen-banden på sporet"
    assert find("afspil Klovn the movie") == "Klovn: The Movie"
    assert find("borgen") == "Borgen"
    assert find("se vild med dans") == "Vild med dans"


def test_original_titel_og_stavefejl():
    assert find("the lord of the rings the fellowship of the ring") == "Ringenes Herre: Eventyret om Ringen"
    assert find("se matadoor") == "Matador"


def test_saeson_og_afsnit():
    k = fortolk("Matador sæson to afsnit 5")
    assert (k.tekst, k.saeson, k.afsnit) == ("matador", 2, 5)
    k = fortolk("se tredje afsnit af borgen")
    assert k.afsnit == 3
    assert find_titel(k.tekst, BIBLIOTEK).titel.titel == "Borgen"


def test_ingen_fund():
    assert find("vis mig noget med rumvæsner fra mars") is None


def test_styring():
    assert fortolk("Stop!").handling == "stop"
    assert fortolk("hold pause").handling == "pause"
    assert fortolk("spil videre").handling == "fortsæt"
    assert fortolk("jeg vil gerne se").handling == "ingen"


def test_vaekkeord():
    assert fortolk("se matador", vaekkeord="fjernsyn").handling == "ingen"
    k = fortolk("Fjernsyn, vis Matador", vaekkeord="fjernsyn")
    assert k.handling == "afspil" and k.tekst == "vis matador"


def test_snak_i_stuen_ignoreres():
    from matcher import sikker_nok
    for saetning, forventet in [
        ("Matador", True),
        ("det forsømte forår", True),
        ("vi så matador i går hos Birthe", False),
        ("se matador", True),
    ]:
        k = fortolk(saetning)
        assert sikker_nok(k, find_titel(k.tekst, BIBLIOTEK)) is forventet, saetning

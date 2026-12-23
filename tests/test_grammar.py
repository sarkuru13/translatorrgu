from src.english_galo import EnglishGalo
from src.grammar import profile


def engine():
    words = [
        dict(english=en, galo=ga, part_of_speech="dem." if en.startswith("that") else "pro.")
        for en, ga in [
            ("you (sg.)", "subject"),
            ("me (obj.)", "object"),
            ("he/she", "third"),
            ("that (upward)", "up"),
            ("that (downward)", "down"),
        ]
    ]
    rows = [
        dict(english=en, galo=ga, reviewed=0, origin="Galo dictionary PDF p. 44")
        for en, ga in [
            ("I love you.", "qo `nom ayaa `duu."),
            ("I boiled the eggs.", "qo pwpp `vm `umkaa."),
        ]
    ]
    return EnglishGalo(words, rows)


def test_role_and_tense():
    t = engine()
    assert t.translate("You love me.")["galo"] == "subject object ayaa `duu."
    assert t.translate("She boiled the eggs.")["galo"] == "third pwpp `vm `umkaa."
    assert t.translate("I love you.")["method"] == "Source match"
    for text in ("You love me?", "You love you.", "He love me.", "You do not love me."):
        assert not t.translate(text)["galo"]


def test_context():
    r = engine().translate("That")
    assert not r["galo"] and len(r["examples"]) == 2


def test_spelling_preserved():
    rows = [dict(english="I go", galo=s) for s in ("Ngo x", "qo y")]
    first = profile(rows)[0]
    assert first["Pairs"] == 2 and first["First Galo forms"] == "ngo (1), qo (1)"

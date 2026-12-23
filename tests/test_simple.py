from unittest.mock import Mock

from src.english_galo import EnglishGalo, split


def pair(e, g, reviewed=0):
    return dict(english=e, galo=g, reviewed=reviewed, origin="test")


def test_direct_and_templates():
    idx = Mock()
    t = EnglishGalo(
        [],
        [
            pair("How are you?", "No aldure"),
            pair("My name is ...", "Qok amen vv ..."),
            pair("Hello", "Aldure"),
            pair("One", "checked", 1),
            pair("one", "other"),
        ],
        idx,
    )
    assert t.translate("one.")["galo"] == "checked"
    assert t.translate("Hello, how are you?")["galo"] == "Aldure, No aldure"
    assert t.translate("My name is Ana.")["galo"] == "Qok amen vv Ana"
    idx.search.assert_not_called()
    assert split("One. Two?\nThree!") == ["One.", "Two?", "Three!"]


def test_no_unrelated_output(monkeypatch):
    idx = Mock()
    idx.search.return_value = [pair("I threw away the water.", "unrelated")]
    t = EnglishGalo([pair("water", "isi")], [], idx)
    assert not t.translate("unseen water")["galo"]
    assert idx.search.called
    monkeypatch.setattr("src.english_galo.generate", lambda *args: "unrelated")
    assert not t.translate("water water")["galo"]
    assert t.translate("the water")["galo"] == "isi"


def test_simple_ui(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    from src import reviews

    test_db = tmp_path / "reviews.sqlite"
    monkeypatch.setattr(reviews, "REVIEWS_DB", test_db)
    a = AppTest.from_file("../app.py", default_timeout=30).run()
    assert not a.sidebar.selectbox and not a.radio
    a.text_area[0].set_value("How are you? Thank you!")
    next(b for b in a.button if b.label == "Translate to Galo").click().run()
    assert not a.exception
    assert a.text[0].value == "No aldure\nVkv ja"
    assert test_db.exists()
    a.text_area[0].set_value("where are you going")
    next(b for b in a.button if b.label == "Translate to Galo").click().run()
    assert a.session_state["output"][0][-1] == test_db.stat().st_mtime_ns
    reviews.save(
        test_db, [dict(english="where are you going", galo="sample", origin="test", unmatched=0)]
    )
    a.run()
    assert not a.text_input

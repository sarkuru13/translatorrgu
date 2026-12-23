import csv
import sqlite3
from io import StringIO

import pytest
from streamlit.testing.v1 import AppTest

from src import languages, reviews
from src.controller import TranslationController
from src.documents import segments
from src.languages import Profile


def test_database_guard(tmp_path):
    with pytest.raises(AssertionError, match="non-test database"):
        sqlite3.connect(tmp_path.parent / "outside-test.sqlite")


def make_profile(root, name="Example"):
    path = root / "languages" / name
    path.mkdir(parents=True)
    (path / "dictionary.csv").write_text(
        "english,target,part_of_speech\ncat,c,noun\ndog,d,noun\nred,r,adjective\n", encoding="utf8"
    )
    (path / "sentences.csv").write_text(
        "english,target,source\nI see the cat.,subject c verb.,fixture\nHello,hello1,fixture\n",
        encoding="utf8",
    )
    return Profile(name, path, path / "reviews.sqlite")


def test_switching_isolates_verified_and_pending_corrections(tmp_path):
    one = TranslationController(make_profile(tmp_path))
    two = TranslationController(make_profile(tmp_path, "Second"))

    def target(controller):
        return controller.translate("Hello")[0][0]["target"]

    assert target(one) == target(two) == "hello1"
    assert not one.save("Hello", "new", False)
    assert target(one) == "hello1"
    assert one.save("Hello", "new", True)
    assert target(one) == "new" and target(two) == "hello1"
    assert one.save("Hello", "new", False)
    assert not reviews.records(two.profile.database, True)
    with pytest.raises(ValueError):
        one.save("Hello", "[incomplete]", True)


def test_csv_reload_and_aligned_substitution(tmp_path):
    profile = make_profile(tmp_path)
    controller = TranslationController(profile)
    rows, _ = controller.translate("I see the dog. I see the red.")
    assert rows[0]["target"] == "subject d verb."
    assert not rows[1]["target"]
    path = profile.folder / "sentences.csv"
    path.write_text("english,target\nHello,updated translation\n", encoding="utf8")
    assert controller.translate("Hello")[0][0]["target"] == "updated translation"
    path.write_text("english,other\nHello,oops\n", encoding="utf8")
    with pytest.raises(ValueError, match="english and target"):
        controller.translate("Hello")


def test_export_and_upload(tmp_path):
    controller = TranslationController(make_profile(tmp_path))
    controller.save("Hello", "=example", True)
    progress = []
    rows, blank = controller.translate(
        document=(b"Hello. I see the dog.", "text.txt"), progress=progress.append
    )
    assert progress == [0.5, 1.0] and not blank
    table = list(csv.reader(StringIO(controller.export(rows).decode("utf-8-sig"))))
    assert table[0][2] == "Example" and table[1][:3] == ["1", "Hello.", "'=example"]
    with pytest.raises(ValueError, match="PDF"):
        segments(b"not a PDF", "bad.pdf")
    with pytest.raises(ValueError, match="UTF-8"):
        segments(b"\xff", "bad.txt")


def test_profile_ui(tmp_path, monkeypatch):
    profile = make_profile(tmp_path)
    monkeypatch.setattr(languages, "DEFAULT_DATA_DIR", tmp_path)
    monkeypatch.setattr(reviews, "REVIEWS_DB", tmp_path / "isolated.sqlite")
    app = AppTest.from_file("../app.py", default_timeout=20).run()
    app.selectbox[0].select(profile.name).run()
    app.text_area[0].set_value("I see the dog.")
    next(b for b in app.button if b.label == "Translate to Example").click().run()
    assert not app.exception and app.text[0].value == "subject d verb."
    assert profile.database.exists()
    app.text_input[0].set_value("edited").run()
    app.checkbox[0].check().run()
    next(b for b in app.button if b.label == "Save correction").click().run()
    assert reviews.records(profile.database, True)[0]["galo"] == "edited"
    assert app.text[0].value == "edited"
    app.selectbox[0].select("Galo").run()
    assert not app.exception and not app.text_input
    assert not reviews.REVIEWS_DB.exists()

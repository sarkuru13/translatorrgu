from unittest.mock import Mock

import pytest

from src.ollama_client import OllamaError
from src.translator import Translator
from src.workbench import discard, records, review, save, segments, translate


def test_queue(tmp_path):
    path = tmp_path / "test.sqlite"
    row = dict(english="first", galo="draft", unmatched=1, origin="test")
    save(path, [row, row, dict(row, english="second", unmatched=2)])
    assert len(records(path, False)) == 2
    top = records(path, False)[0]
    assert top["english"] == "second"
    t = Translator([])
    assert not translate(t, [top], "second", "english")["examples"]
    review(path, top["id"], "second", "correction")
    rows = records(path, True)
    assert translate(t, rows, "SECOND", "english")["galo"] == "correction"
    assert translate(t, rows, "correction", "galo")["english"] == "second"
    discard(path, top["id"])
    assert not records(path, True)


def test_ai():
    t = Translator([dict(english="one", galo="xyz")])
    model = Mock()
    assert translate(t, [], "one", "english", model)["galo"] == "xyz"
    model.suggest_translation.assert_not_called()
    model.suggest_translation.return_value = dict(translated_text="one more")
    assert translate(t, [], "one more", "english", model)["warning"]
    model.suggest_translation.side_effect = OllamaError("offline")
    assert translate(t, [], "one more", "english", model)["galo"] == "xyz more"
    with pytest.raises(ValueError):
        translate(t, [], "one", "other")


def test_documents():
    assert segments(b"One. Two?", "test.txt") == ([(1, "One."), (1, "Two?")], [])
    from pypdfium2 import PdfDocument

    pdf = PdfDocument.new()
    pdf.new_page(100, 100)
    from io import BytesIO

    data = BytesIO()
    pdf.save(data)
    assert segments(data.getvalue(), "scan.pdf") == ([], [1])


def test_app(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    import src.dataset_loader as loader

    monkeypatch.setattr(loader, "DEFAULT_DATA_DIR", tmp_path)
    staging = tmp_path / "staging"
    staging.mkdir()
    (staging / "dictionary_candidates.csv").write_text("english,galo\none,xyz\n")
    a = AppTest.from_file("../research_app.py", default_timeout=30).run()
    a.text_area[0].set_value("one")
    a.button[0].click().run()
    assert a.text[0].value == "xyz"
    a.button[1].click().run()
    assert not a.exception
    a.checkbox[0].check()
    next(b for b in a.button if b.label == "Approve pair").click().run()
    assert records(tmp_path / "reviews.sqlite", True)
    a.sidebar.radio[0].set_value("Galo").run()
    a.text_area[0].set_value("xyz")
    a.button[0].click().run()
    assert a.text[0].value == "one"
    assert not a.exception

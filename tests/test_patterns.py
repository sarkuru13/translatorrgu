from src.english_galo import EnglishGalo


def word(en, ga):
    return dict(english=en, galo=ga, part_of_speech="n.")


def pair(en, ga, approved=0):
    return dict(english=en, galo=ga, origin="fixture", reviewed=approved)


def test_transfer_preserves_attested_order_and_markers():
    words = [word("dog", "d"), word("goat", "g")]
    rows = [pair("I hugged the dog.", "s d marker verb.")]
    engine = EnglishGalo(words, rows)
    result = engine.translate("I hugged the goat.")
    assert result["galo"] == "s g marker verb."
    assert result["examples"][0] == rows[0]
    assert engine.translate("I hugged the dog.")["method"] == "Source match"
    for s in ["I hugged the goat?", "I never hugged the goat.", "I hugged the stranger."]:
        assert engine.patterns.propose(s) is None


def test_ranking_and_ties():
    words = [word("dog", "d"), word("goat", "g"), word("cat", "c")]
    rows = [
        pair("I hugged the dog.", "s d marker verb."),
        pair("I hugged the cat.", "s verb marker c."),
    ]
    assert EnglishGalo(words, rows).patterns.propose("I hugged the goat.") is None
    rows[0]["reviewed"] = 1
    r = EnglishGalo(words, rows).translate("I hugged the goat.")
    assert r["galo"] == "s g marker verb."
    assert r["ranking"]["alternatives"] == 2
    assert 0.5 < r["ranking"]["relative_weight"] < 1


def test_subject_change_does_not_transfer_unaligned_predicate():
    model = EnglishGalo(
        [word("sun", "a"), word("steam", "b")], [pair("The steam is rising.", "b marker rises.")]
    )
    assert model.patterns.propose("The sun is rising.") is None


def test_contractions_and_aligned_subject():
    words = [word("i", "s"), word("he/she", "h"), word("dog", "d"), word("goat", "g")]
    engine = EnglishGalo(
        words, [pair("I didn’t hug the dog.", "s d neg verb."), pair("I'm tired.", "s tired.")]
    )
    assert engine.translate("I did not hug the dog.")["galo"] == "s d neg verb."
    assert engine.translate("She didn't hug the goat.")["galo"] == "h g neg verb."
    assert engine.translate("He is tired.")["galo"] == "h tired."
    for text in ["He was tired.", "She did hug the goat.", "He is tired?"]:
        assert engine.patterns.propose(text) is None
    for en, ga, query in [
        ("I washed my hands.", "s hands verb.", "She washed my hands."),
        ("I hugged the dog.", "d s verb.", "He hugged the dog."),
    ]:
        assert EnglishGalo(words, [pair(en, ga)]).patterns.propose(query) is None


def test_adjacent_dictionary_examples(monkeypatch):
    from src import corpus

    row = dict(source_pdf_page="1", entry_text="Meaning. aa bb. ‘I can’t go.’ cc dd. ‘You can go.’")
    monkeypatch.setattr(corpus, "load_source_entries", lambda: [row])
    assert [r["english"] for r in corpus.extract()] == ["I can’t go.", "You can go."]


def test_samples_cached_locally(tmp_path, monkeypatch):
    from src import phrasebook

    monkeypatch.setattr(phrasebook, "DIR", tmp_path)
    (tmp_path / "galo_samples.html").write_text("<li>aa bb.<br /><em>One &amp; two.</em></li>")
    assert phrasebook.phrases()[0]["english"] == "One & two."
    assert phrasebook.phrases()[0]["reviewed"] == 0


def test_indirect_question_preserves_negation_and_whole_clause():
    short = pair("I don't know", "Qo cenma")
    engine = EnglishGalo([], [short])
    assert engine.translate("i donot know")["galo"] == "Qo cenma"
    for form in ("donot", "do not", "don't"):
        result = engine.translate(f"I {form} know where to go")
        assert not result["galo"] and "where to go" in result["note"]
        assert short in result["examples"]
    full = pair("I don't know where to go.", "full sentence", 1)
    assert (
        EnglishGalo([], [short, full]).translate("i donot know where to go")["galo"]
        == "full sentence"
    )


def test_composition_learns_surface_forms_and_order():
    words = [
        word("i", "s"),
        word("you (sg.)", "u"),
        word("he/she", "h"),
        dict(english="go", galo="innam (1)", part_of_speech="vie."),
    ]
    rows = [
        pair("I hugged the dog.", "s d \x60vm hugkaa."),
        pair("I washed the blanket.", "s b \x60vm washkaa."),
        pair("They won't know.", "they negmaa."),
        pair("We do not know.", "we negmaa."),
        pair("They had no place where they could go.", "they indeek none."),
    ]
    engine = EnglishGalo(words, rows)
    assert engine.translate("You washed the dog.")["galo"] == "u d \x60vm washkaa."
    for text in ("i donot know where to go", "I don't know where to go."):
        r = engine.translate(text)
        assert r["galo"] == "s indeek \x60vm negmaa."
        assert r["method"] == "Example-based draft"
    for text in (
        "She do not know where to go",
        "I know where to go",
        "I don't know where to eat",
        "I don't know where to go?",
        "You never washed the dog.",
    ):
        assert engine.patterns.propose(text) is None
    rows[0] = pair("I hugged the dog.", "d \x60vm s hugkaa.")
    rows[1] = pair("I washed the blanket.", "b \x60vm s washkaa.")
    assert (
        EnglishGalo(words, rows).translate("You washed the dog.")["galo"] == "d \x60vm u washkaa."
    )


def test_question_reuses_progressive_across_sentences():
    words = [
        dict(english=word, galo=root + "nam", part_of_speech="vi.")
        for word, root in [("stay", "stayroot"), ("go", "in"), ("sleep", "yub"), ("play", "har")]
    ]
    rows = [
        pair("Where are you staying?", "loc stayrootduu end?"),
        pair("Some people are going.", "group \x60induu."),
        pair("They are sleeping.", "group yubduu."),
    ]
    e = EnglishGalo(words, rows)
    for q in ("where are you going", "Where are you going?"):
        result = e.translate(q)
        assert result["galo"] == "loc \x60induu end?"
        assert result["examples"] == rows[:2]
    assert e.translate("Where are you playing?")["galo"] == "loc harduu end?"
    assert e.patterns.propose("Where are you not going?") is None
    assert e.patterns.propose("Where were you going?") is None


def test_general_draft_keeps_untranslated_material_and_numbers():
    words = [word("dog", "d"), dict(english="hug", galo="hugnam", part_of_speech="vt.")]
    e = EnglishGalo(words, [])
    r = e.translate("I hug 2 dogs near Zed")
    assert r["method"] == "Statistical draft"
    assert all(token in r["galo"] for token in ("[zed]", "2", "d", "hugnam"))


def test_newest_verified_correction_wins(tmp_path):
    from src.workbench import records, review, save

    db = tmp_path / "test.sqlite"
    for value in ["first", "second"]:
        save(db, [dict(pair("where are you going", value), unmatched=0)])
        row = records(db, False)[0]
        review(db, row["id"], row["english"], value)
    rows = [pair("Where are you going?", "source")] + records(db, True)
    result = EnglishGalo([], rows).translate("Where are you going?")
    assert result["method"] == "Reviewed" and result["galo"] == "second"

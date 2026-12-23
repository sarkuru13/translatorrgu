"""Behavior tests use fictional placeholders, not authentic Galo words."""

from src.translator import Translator


def engine() -> Translator:
    words = [
        {"galo": "lu", "english": "water"},
        {"galo": "ka", "english": "go"},
        {"galo": "im", "english": "home"},
        {"galo": "ne", "english": "I"},
        {"galo": "nang", "english": "you"},
        {"galo": "an", "english": "eat"},
        {"galo": "mi", "english": "see"},
    ]
    sentences = [
        {
            "galo_sentence": "ne an cho",
            "english_sentence": "I eat rice",
            "source": "test",
            "verified": "false",
        },
        {
            "galo_sentence": "nang an cho",
            "english_sentence": "You eat rice",
            "source": "test",
            "verified": "false",
        },
        {
            "galo_sentence": "ne mi pi",
            "english_sentence": "I see bird",
            "source": "test",
            "verified": "false",
        },
    ]
    return Translator(words, sentences, similarity_threshold=0.75)


def test_known_words_both_directions():
    t = engine()
    assert t.translate_word("LU", "galo", "english")["translated_text"] == "water"
    assert t.translate_word("Water", "english", "galo")["translated_text"] == "lu"
    assert t.translate_word("I", "english", "galo")["translated_text"] == "ne"
    assert t.translate_word("you", "english", "galo")["translated_text"] == "nang"


def test_word_can_be_suggested_from_repeated_sentence_pairs():
    pairs = [
        {
            "galo_sentence": "ne alpha",
            "english_sentence": "I one",
            "source": "test",
            "verified": "false",
        },
        {
            "galo_sentence": "ne beta",
            "english_sentence": "I two",
            "source": "test",
            "verified": "false",
        },
    ]
    t = Translator([], pairs, similarity_threshold=1.0)
    word = t.translate_word("ne", "galo", "english")
    assert word["translated_text"] == "I"
    assert word["method"] == "Sentence-derived word suggestion"
    result = t.predict_translation("ne gamma", "galo", "english")
    assert result["translated_text"] == "I gamma"
    assert result["method"] == "Dictionary substitutions with corpus-derived suggestions"
    assert result["unknown_words"] == ["gamma"]


def test_unknown_word_is_preserved_and_reported():
    result = engine().translate_word("mystery", "english", "galo")
    assert result["translated_text"] == "mystery"
    assert result["unknown_words"] == ["mystery"]


def test_exact_sentence_both_directions_case_and_punctuation():
    t = engine()
    assert t.predict_translation("NE AN CHO!", "galo", "english")["translated_text"] == "I eat rice"
    result = t.predict_translation("I eat rice?", "english", "galo")
    assert result["translated_text"] == "ne an cho"
    assert result["method"] == "Exact sentence match"


def test_similar_sentence_suggestion():
    result = engine().predict_translation("I eat rice today", "english", "galo")
    assert result["method"] == "Similar sentence suggestion"
    assert result["confidence"] >= 0.75


def test_word_by_word_and_unknown_words():
    t = engine()
    result = t.predict_translation("water mystery!", "english", "galo")
    assert result["method"] == "Dictionary-based word substitution"
    assert result["translated_text"] == "lu mystery!"
    assert result["unknown_words"] == ["mystery"]


def test_missing_rice_word_is_inferred_from_sentence_pairs():
    t = engine()
    word = t.translate_word("rice", "english", "galo")
    assert word["translated_text"] == "cho"
    assert word["method"] == "Sentence-derived word suggestion"
    assert t.translate_word("cho", "galo", "english")["translated_text"] == "rice"

    # This sentence is not stored; rice is resolved from repeated examples.
    result = t.predict_translation("I see rice today", "english", "galo")
    assert result["translated_text"] == "ne mi cho today"
    assert result["method"] == "Dictionary substitutions with corpus-derived suggestions"
    assert result["unknown_words"] == ["today"]


def test_empty_and_invalid_direction():
    t = engine()
    assert t.predict_translation("", "galo", "english")["method"] == "No input"
    assert t.predict_translation("x", "galo", "galo")["method"] == "Unsupported direction"

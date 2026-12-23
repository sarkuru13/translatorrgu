from unittest.mock import Mock

import numpy as np
import pytest

from src import semantic
from src.corpus import read_pairs
from src.translator import Translator
from src.workbench import translate


def test_import():
    data = b"EN,GA,reviewed\nx,y,1\nx,y,1"
    rows = list(read_pairs(data, "test", "EN", "GA"))
    assert len(rows) == 1 and "reviewed" not in rows[0]
    for bad in ("", "ADI_GALO.csv"):
        with pytest.raises(ValueError):
            list(read_pairs(data, bad, "EN", "GA"))


def test_vector_ranking_and_prompt(tmp_path, monkeypatch):
    monkeypatch.setattr(semantic, "DEFAULT_DATA_DIR", tmp_path)
    monkeypatch.setattr(
        semantic,
        "embed",
        lambda texts, prefix: np.eye(2) if len(texts) == 2 else np.array([[0, 1]]),
    )
    rows = [dict(english=word, galo="test", reviewed=0) for word in ("a", "b")]
    index = semantic.Index(rows, "english")
    assert index.search("unknown")[0]["english"] == "b"
    model = Mock()
    model.suggest_translation.return_value = dict(
        translated_text="example", method="mock", sources=[], unknown_words=[]
    )
    result = translate(Translator([]), [], "unknown", "english", model, index=index)
    assert result["method"] == "mock"
    assert model.suggest_translation.call_args.args[5][0]["verified"] == "candidate"
    monkeypatch.setattr(index, "search", Mock(side_effect=OSError("offline")))
    assert (
        translate(Translator([]), [], "unknown", "english", index=index)["retrieval_error"]
        == "offline"
    )


def test_policy_gradients():
    from src.learning import EN, GA, Network, torch
    from src.train import policy_loss

    torch.set_num_threads(1)
    torch.manual_seed(3)
    model = Network("abc")
    loss = policy_loss(model, [(GA, "ab", "bc"), (EN, "bc", "ab")])
    loss.backward()
    assert torch.isfinite(loss) and model.out.weight.grad.abs().sum() > 0

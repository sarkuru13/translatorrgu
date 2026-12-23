"""Small bidirectional character encoder-decoder and sequence-level policy gradient."""

import os
import sys
from pathlib import Path

if os.name == "nt" and (Path(sys.prefix) / "msvcp140.dll").exists():
    import ctypes

    _runtime = os.add_dll_directory(sys.prefix)
    _lib = ctypes.WinDLL(str(Path(sys.prefix) / "msvcp140.dll"))

import torch
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence, pad_sequence

from .dataset_loader import DEFAULT_DATA_DIR
from .preprocessing import normalize_word

ROOT = DEFAULT_DATA_DIR / "models"
PAD, START, END, EN, GA, UNK = range(6)


class Network(nn.Module):
    def __init__(self, chars):
        super().__init__()
        self.chars = chars
        self.ids = {c: i + 6 for i, c in enumerate(chars)}
        n = len(chars) + 6
        self.emb = nn.Embedding(n, 48, padding_idx=PAD)
        self.encoder = nn.GRU(48, 64, batch_first=True, bidirectional=True)
        self.decoder = nn.GRU(48 + 128, 128, batch_first=True)
        self.out = nn.Linear(128, n)

    def batch(self, pairs):
        def ids(s):
            return [self.ids.get(c, UNK) for c in normalize_word(s)]

        x = [torch.tensor([direction] + ids(a) + [END]) for direction, a, b in pairs]
        y = [torch.tensor([START] + ids(b) + [END]) for direction, a, b in pairs]
        return pad_sequence(x, batch_first=True), pad_sequence(y, batch_first=True)

    def encode(self, x):
        packed = pack_padded_sequence(
            self.emb(x), x.ne(PAD).sum(1), batch_first=True, enforce_sorted=False
        )
        _, h = self.encoder(packed)
        return torch.cat([h[0], h[1]], 1).unsqueeze(0)

    def step(self, y, context, hidden):
        seq = torch.cat([self.emb(y), context.transpose(0, 1).expand(-1, y.size(1), -1)], 2)
        out, h = self.decoder(seq, hidden)
        return self.out(out), h

    def loss(self, x, y):
        h = self.encode(x)
        logits, _ = self.step(y[:, :-1], h, h)
        return nn.functional.cross_entropy(logits.transpose(1, 2), y[:, 1:], ignore_index=PAD)

    def generate(self, x, sample=False, limit=100):
        context = h = self.encode(x)
        token = x.new_full((len(x), 1), START)
        active = torch.ones(len(x), dtype=torch.bool)
        score = torch.zeros(len(x))
        outputs = [[] for _ in x]
        for _ in range(limit):
            logits, h = self.step(token, context, h)
            logits = logits[:, 0].clone()
            logits[:, [PAD, START, EN, GA, UNK]] = -torch.inf
            dist = torch.distributions.Categorical(logits=logits)
            action = dist.sample() if sample else logits.argmax(1)
            score = score + dist.log_prob(action) * active.float()
            active = active & action.ne(END)
            for j, k in enumerate(action.tolist()):
                if active[j]:
                    outputs[j].append(self.chars[k - 6])
            token = action[:, None]
            if not active.any():
                break
        return ["".join(v) for v in outputs], score


def load(path):
    data = torch.load(path, map_location="cpu", weights_only=True)
    net = Network(data["chars"])
    net.load_state_dict(data["weights"])
    return net.eval()


@torch.no_grad()
def predict(net, text, source):
    if source not in ("english", "galo") or not text.strip() or len(text) > 150:
        raise ValueError("Use 1–150 characters in English or Galo.")
    x, _ = net.batch([(GA if source == "english" else EN, text, "")])
    return net.generate(x)[0][0]

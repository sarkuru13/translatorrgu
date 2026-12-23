"""Conservative example-based English → Galo transfer with a bigram language model."""

import re
from collections import Counter, defaultdict
from itertools import product
from math import exp, log

from .grammar import SUBJECT, source
from .preprocessing import normalize_word

# Do not treat these as nouns even if another dictionary sense permits it.
FIXED = set(
    (
        "a an the i you he she it we they him her us me them his our its your my "
        "this that these those not no never all any some each do did does is are am "
        "was were will can may should must to and or if of on in by for at from with "
        "how what when where who why which one two three four five six seven eight nine ten"
    ).split()
)


def tokens(text):
    return normalize_word(text).rstrip(".!?").split()


EXPAND = {
    "i'm": "i am",
    "you're": "you are",
    "we're": "we are",
    "they're": "they are",
    "can't": "cannot",
    "won't": "will not",
    "i've": "i have",
    "we've": "we have",
    **{
        v + "n't": v + " not"
        for v in "do does did is are was were have has had could would should".split()
    },
}


def expanded(text):
    text = normalize_word(text).replace("’", "'")
    text = re.sub(r"\b(?:donot|dont)\b", "do not", text)
    return re.sub(r"\b[a-z]+'[a-z]+\b", lambda m: EXPAND.get(m[0], m[0]), text)


def question(text):
    return text.strip().endswith("?") or bool(
        re.match(
            r"^(?:(?:where|why|when|how|what|who|which)\s+)?"
            r"(?:am|is|are|was|were|do|does|did|can|could|will|would|should|have|has)\s+"
            r"(?:i|he|she|you|we|they|it|the)\b",
            expanded(text),
        )
    )


def shape(text):
    text = expanded(text)
    if not re.fullmatch(r"[a-z]+(?: [a-z]+){2,11}[.!?]?", text):
        return None
    return (len(tokens(text)), question(text))


def frame_tokens(text):
    words = tokens(expanded(text))
    if len(words) > 1 and words[0] in SUBJECT:
        person = words[0]
        present = {"i": "am", "you": "are"}.get(person, "is")
        past = "were" if person == "you" else "was"
        words[1] = {present: "<present>", past: "<past>"}.get(words[1], words[1])
    return ["a" if w == "an" else w for w in words]


class PatternModel:
    def __init__(self, rows, lookup):
        self.lookup = lookup
        self.frames = defaultdict(list)
        self.transitions = Counter()
        self.context = Counter()
        self.vocab = {"</s>", "<unk>"}
        # Each key stores observed surface forms and their supporting rows.
        self.forms = defaultdict(lambda: defaultdict(list))
        self.roots = {}
        self.progressives = set()
        seen = set()
        for row in rows:
            en, ga = row["english"], row["galo"]
            sk = shape(en)
            pair = (normalize_word(en), normalize_word(ga))
            if pair in seen or not ga.strip():
                continue
            seen.add(pair)
            seq = tokens(ga)
            self.observe(expanded(en).rstrip(".!"), seq, row)
            self.vocab.update(seq)
            for a, b in zip(["<s>"] + seq, seq + ["</s>"]):
                self.transitions[a, b] += 1
                self.context[a] += 1
            if sk and re.fullmatch(r"[\w\s\x60'-]+[.?!]?", ga) and not re.search(r"\d", ga):
                self.frames[sk].append((frame_tokens(en), seq, row))

    def stems(self, word):
        if word not in self.roots:
            stem = word[:-3]
            bases = [stem, stem + "e"]
            if len(stem) > 2 and stem[-1] == stem[-2]:
                bases.append(stem[:-1])
            roots = set()
            for base in bases:
                for entry in self.lookup(base):
                    form = re.sub(r" \(\d+\)$", "", normalize_word(entry["galo"]))
                    if entry.get("part_of_speech", "").startswith("v") and form.endswith("nam"):
                        roots.add(form[:-3])
            self.roots[word] = roots
        return self.roots[word]

    def observe(self, en, ga, row):
        """Align short clauses using explicit subjects and the dictionary's object marker."""
        for word in set(re.findall(r"\b[a-z]+ing\b", en)):
            for token in ga:
                if token.endswith("duu") and token[:-3].lstrip("\x60") in {
                    stem.lstrip("\x60") for stem in self.stems(word)
                }:
                    self.forms["progressive", word][token].append(row)
                    self.progressives.add(word)
        if not ga or "?" in en or row["galo"].strip().endswith("?"):
            return
        past = re.fullmatch(
            r"(i|you|he|she) ([a-z]+ed|bound|ate|drank|saw|took|bought) the ([a-z]+)", en
        )
        if past and len(ga) == 4 and ga.count("\x60vm") == 1 and ga[-1].endswith("kaa"):
            marker = ga.index("\x60vm")
            subjects = {normalize_word(r["galo"]) for r in self.lookup(SUBJECT[past[1]])}
            slots = [i for i, w in enumerate(ga) if w in subjects]
            order = (
                {(0, 2): "S O M V", (2, 1): "O M S V"}.get((slots[0], marker))
                if len(slots) == 1
                else None
            )
            if order:
                self.forms["order", "transitive"][order].append(row)
                self.forms["past", past[2]][ga[3]].append(row)
                self.forms["object", past[3]][ga[marker - 1]].append(row)
        # Collect negative predicates separately from positive forms and questions.
        if re.search(r"\bnot know\b", en):
            negatives = [w for w in ga if w.endswith("maa")]
            if len(negatives) == 1:
                self.forms["negative", "know"][negatives[0]].append(row)
        place = re.search(r"\b(?:no place where \w+ could|nowhere for [a-z ]+ to) ([a-z]+)\b", en)
        if place:
            for entry in self.lookup(place[1]):
                if not entry.get("part_of_speech", "").startswith("vi"):
                    continue
                form = re.sub(r" \(\d+\)$", "", normalize_word(entry["galo"]))
                if not form.endswith("nam"):
                    continue
                root = form[:-3].lstrip("\x60")
                for i, token in enumerate(ga):
                    if token.lstrip("\x60") == root + "deek":
                        self.forms["place", place[1]][token].append(row)
                    elif i and token == "\x60deek" and ga[i - 1].lstrip("\x60") == root:
                        self.forms["place", place[1]][ga[i - 1] + " " + token].append(row)

    def choices(self, role, word):
        forms = self.forms.get((role, word), {})
        counts = {
            form: sum(4 if r.get("reviewed") else 1 for r in rows)
            for form, rows in forms.items()
            if role != "negative" or len(rows) >= 2
        }
        total = sum(counts.values())
        return [(form, count / total, forms[form][0]) for form, count in counts.items()]

    def progressive(self, word):
        observed = self.choices("progressive", word)
        if observed or not word.endswith("ing") or len(self.progressives) < 3:
            return observed
        # Extend the recurrent ending to a known verb root. Keep the tone mark.
        roots = sorted(self.stems(word))
        return [(root + "duu", 1 / len(roots), None) for root in roots]

    def compose(self, text):
        """Recombine attested inflections, preserving the subject–object–predicate order."""
        en = expanded(text).rstrip(".!")
        past = re.fullmatch(r"(i|you|he|she) ([a-z]+) the ([a-z]+)", en)
        place = re.fullmatch(r"(i|you|he|she) (do|does) not know where to ([a-z]+)", en)
        if place and (place[2] == "does") == (place[1] in ("he", "she")):
            objects = self.choices("place", place[3])
            predicates = self.choices("negative", "know")
        elif past:
            objects = self.choices("object", past[3])
            predicates = self.choices("past", past[2])
        else:
            return
        if not objects or not predicates or sum(k[0] == "past" for k in self.forms) < 2:
            return
        orders = self.choices("order", "transitive")
        for person in self.lookup(SUBJECT[(place or past)[1]]):
            for (obj, p, a), (verb, q, b), (order, r, c) in product(objects, predicates, orders):
                forms = dict(S=normalize_word(person["galo"]), O=obj, M="\x60vm", V=verb)
                seq = " ".join(forms[tag] for tag in order.split()).split()
                yield tuple(seq), p * q * r, [a, b, source(person), c]

    def senses(self, word):
        if word in FIXED:
            return
        for row in self.lookup(word):
            pos = row.get("part_of_speech", "")
            if pos not in {"n.", "adj."}:
                continue
            form = normalize_word(row["galo"])
            if re.fullmatch(r"[\x60\w]+(?:-[\x60\w]+)*", form):
                yield pos, form, row

    def align(self, before, after, target):
        matches = {
            (pos, target.index(form))
            for pos, form, _ in self.senses(before)
            if target.count(form) == 1
        }
        if len(matches) != 1:
            return []
        pos, slot = next(iter(matches))
        choices = {}
        for tag, form, row in self.senses(after):
            if pos == tag and form not in target:
                choices.setdefault(form, (slot, form, row))
        return list(choices.values())[:6]

    def fluency(self, seq):
        # Geometric mean of add-0.1 smoothed conditional token probabilities.
        pairs = zip(["<s>"] + seq, seq + ["</s>"])
        return exp(
            sum(
                log((self.transitions[a, b] + 0.1) / (self.context[a] + 0.1 * len(self.vocab)))
                for a, b in pairs
            )
            / (len(seq) + 1)
        )

    def subject(self, en, src, ga):
        if en[0] not in SUBJECT or src[0] not in SUBJECT or not ga:
            return []
        if not re.fullmatch(
            r"<present>|<past>|did|can|cannot|will|could|would|should|[a-z]+ed|"
            r"ate|drank|went|came|saw|took|gave|threw|bought|lost|grew|slept|wrote",
            en[1],
        ):
            return []
        if set(en[1:]) & set(
            "i you he she we they me him her us them my your his our their".split()
        ):
            return []
        if any(w.endswith(("self", "selves")) for w in en):
            return []
        if ga.count(ga[0]) != 1 or not any(
            normalize_word(r["galo"]) == ga[0] for r in self.lookup(SUBJECT[en[0]])
        ):
            return []
        return [
            (0, normalize_word(r["galo"]), r)
            for r in self.lookup(SUBJECT[src[0]])
            if normalize_word(r["galo"]) not in ga[1:]
        ]

    def propose(self, text):
        src = frame_tokens(text)
        scores = Counter()
        evidence = defaultdict(list)
        for seq, weight, rows in self.compose(text):
            scores[seq] += weight * self.fluency(list(seq))
            evidence[seq].extend(rows)
        for en, ga, row in self.frames.get(shape(text), ()):
            changes = [i for i, w in enumerate(en) if src[i] != w]
            if not 1 <= len(changes) <= 2 or len(src) - len(changes) < 2:
                continue
            if len(changes) == 1:
                i = changes[0]
                if en[i].endswith("ing") and src[i].endswith("ing"):
                    old = self.forms.get(("progressive", en[i]), {})
                    slots = [j for j, t in enumerate(ga) if t in old]
                    if len(slots) == 1:
                        for form, p, example in self.progressive(src[i]):
                            seq = ga.copy()
                            seq[slots[0]] = form
                            candidate = tuple(seq)
                            scores[candidate] += (
                                p * self.fluency(seq) * (4 if row.get("reviewed") else 1)
                            )
                            evidence[candidate].extend([row, example] if example else [row])
                    continue
            # Restrict slots to article-led nouns, final words and plain subjects.
            if any(
                i not in (0, len(src) - 1) and en[i - 1] not in ("the", "a", "an") for i in changes
            ):
                continue
            if any(en.count(en[i]) > 1 or src.count(src[i]) > 1 for i in changes):
                continue
            # A changed subject can change the predicate itself (steam vs sun rising).
            # Only transfer an explicit, independently aligned adjective in that case.
            pronoun = 0 in changes and en[0] in SUBJECT
            if pronoun and text.strip().endswith("?"):
                continue
            if (0 in changes and not pronoun) or (1 in changes and en[0] in ("the", "a", "an")):
                if (
                    len(en) < 3
                    or en[-2] not in ("is", "was", "are", "were")
                    or not any(
                        pos == "adj." and ga.count(form) == 1
                        for pos, form, _ in self.senses(en[-1])
                    )
                ):
                    continue
            options = [
                self.subject(en, src, ga) if i == 0 and pronoun else self.align(en[i], src[i], ga)
                for i in changes
            ]
            if not all(options):
                continue
            variants = list(product(*options))
            for variant in variants:
                if len({v[0] for v in variant}) != len(changes):
                    continue
                seq = ga.copy()
                for slot, form, _ in variant:
                    seq[slot] = form
                seq = tuple(seq)
                weight = (4 if row.get("reviewed") else 1) / (
                    len(variants) * 4 ** (len(changes) - 1)
                )
                scores[seq] += weight * self.fluency(list(seq))
                evidence[seq].extend([row] + [source(v[2]) for v in variant])
        if not scores:
            return None
        best = scores.most_common(2)
        if len(best) > 1 and best[0][1] < 1.15 * best[1][1]:
            return None
        seq, weight = best[0]
        ending = "?" if question(text) else "!" if text.strip().endswith("!") else "."
        unique = {(r["english"], r["galo"]): r for r in evidence[seq]}
        return {
            "text": " ".join(seq) + ending,
            "examples": list(unique.values())[:6],
            "alternatives": len(scores),
            "relative_weight": weight / sum(scores.values()),
        }

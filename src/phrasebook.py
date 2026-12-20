"""Prepare a local educational phrasebook with original attribution."""
import csv
import html
import re
from .dataset_loader import DEFAULT_DATA_DIR

DIR = DEFAULT_DATA_DIR / "staging"
PHRASES = "Omniglot · Pakbi Lombi · https://omniglot.com/language/phrases/galo.htm"
NUMBERS = "Omniglot · Post (2007) · https://omniglot.com/language/numbers/galo.htm"


def cells(name):
    text = (DIR / (name+".html")).read_text(encoding="utf-8-sig")
    for tr in re.findall(r"<tr\b[^>]*>(.*?)</tr>",text,re.I|re.S):
        items = re.findall(r"<td\b[^>]*>(.*?)</td>",tr,re.I|re.S)
        if len(items)>=2:
            yield [" ".join(html.unescape(re.sub("<[^>]*>"," ",v)).split())
                   for v in items[:1]+re.split(r"<br\s*/?>",items[1])]


def prepare():
    for english,*translations in cells("phrases"):
        english = re.sub(r"\s*\(.*?\)\s*$","",english).strip()
        english={"Reply to 'How are you?'":"I'm fine","Reply to thank you":"You're welcome"}.get(english,english)
        if english.startswith(("Phrase","Reply to","Cheers","I'm learning","I would like")):
            continue
        for galo in translations:
            if not galo or galo=="Halo":
                continue
            for name in english.split(" / "):
                yield name.strip(),galo,PHRASES
    names = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
    for n,word,*_ in cells("numbers"):
        if n.isdigit() and 0<int(n)<=20:
            yield names[int(n)],word.split("[")[0].strip(),NUMBERS


def phrases():
    path = DIR/"phrasebook.csv"
    if not path.exists():
        return []
    with path.open(encoding="utf8",newline="") as f:
        return [dict(r,reviewed=0) for r in csv.DictReader(f)]


if __name__=="__main__":
    pairs = list(dict.fromkeys(prepare()))
    with (DIR/"phrasebook.csv").open("w",encoding="utf8",newline="") as f:
        w=csv.writer(f)
        w.writerow(["english","galo","origin"])
        w.writerows(pairs)
    print(len(pairs))


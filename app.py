"""Simple local English to Galo translator."""
import csv
import io
import streamlit as st
from src.dataset_loader import DEFAULT_DATA_DIR, load_word_dictionary
from src.corpus import candidates
from src.phrasebook import phrases
from src.english_galo import EnglishGalo, split
from src.semantic import Index
from src.workbench import records, save, segments, review

st.set_page_config(page_title="English → Galo", page_icon="📖", layout="centered")
db = DEFAULT_DATA_DIR / "reviews.sqlite"
st.title("English → Galo")
st.caption("Type a word, a sentence or a paragraph. The translator searches local Galo sources automatically.")


@st.cache_resource
def build(folder,version):
    words=load_word_dictionary()
    corpus=phrases()+candidates()
    return words,corpus


@st.cache_resource
def vectors(_rows,version):
    return Index(_rows,"english")


def translate_all(parts):
    folder=DEFAULT_DATA_DIR/"staging"
    version=tuple((p.name,p.stat().st_mtime_ns) for p in sorted(folder.glob("*.csv")))
    words,corpus=build(str(folder),version)
    approved=records(db,True)
    engine=EnglishGalo(words,approved+corpus)
    # Exact matches stay available even if Ollama is stopped.
    class Search:
        def search(self,text,limit):
            return vectors(corpus,version).search(text,limit) if corpus else []
    engine.index=Search()
    bar=st.progress(0) if len(parts)>1 else None
    output=[]
    for i,(page,s) in enumerate(parts,1):
        output.append(dict(engine.translate(s),page=page))
        if bar:
            bar.progress(i/len(parts))
    if bar:
        bar.empty()
    return output


def example(value):
    st.session_state.english=value
    st.session_state.pop("output",None)


for col,value in zip(st.columns(3),["How are you?","I love you.","The sun is setting."]):
    col.button(value,on_click=example,args=(value,),use_container_width=True)
text=st.text_area("English",key="english",placeholder="Enter English text here…",height=140)
with st.expander("Translate a PDF or text file"):
    upload=st.file_uploader("Select an English document",type=["pdf","txt"])
    st.caption("Files take priority over typed text. Scanned pages need OCR.")
if upload:
    st.info("Using "+upload.name)
key=(text,upload.file_id if upload else None)
if st.button("Translate to Galo",type="primary",use_container_width=True):
    st.session_state.pop("output",None)
    try:
        if upload:
            parts,blank=segments(upload.getvalue(),upload.name)
            if blank:
                st.warning(f"No text on pages {blank}.")
        else:
            parts=[(None,s) for s in split(text)]
        if not parts:
            st.warning("Enter English text or upload a document containing text.")
        else:
            with st.spinner("Translating…"):
                st.session_state.output=(key,translate_all(parts))
    except (ValueError,OSError) as exc:
        st.error(str(exc))

if "output" in st.session_state and st.session_state.output[0]==key:
    rows=st.session_state.output[1]
    for i,row in enumerate(rows):
        if row["method"]=="Context needed":
            choices={item["english"]:item for item in row["examples"]}
            chosen=st.selectbox(f"Which meaning of “that” fits segment {i+1}?",list(choices),
                                index=None,key=f"sense_{i}_{key}")
            if chosen:
                rows=list(rows)
                rows[i]=dict(row,galo=choices[chosen]["galo"],method="Dictionary",note="",examples=[choices[chosen]])
    gaps=sum(not r["galo"] for r in rows)
    st.subheader("Galo")
    if gaps:
        st.warning(f"{gaps} of {len(rows)} segments need more evidence. See the word matches below.")
    if any(r["galo"] for r in rows):
        with st.container(border=True):
            st.text("\n".join(r["galo"] or f"[{i} …]" for i,r in enumerate(rows,1)))
    st.caption(" · ".join(dict.fromkeys(r["method"] for r in rows))+"  •  Check translations with a fluent Galo speaker.")
    for i,r in enumerate(rows,1):
        if not r["galo"]:
            st.text(f"{i}. "+r["english"])
            if r["gloss"]:
                st.text("  ·  ".join(f"{w} → {g}" for w,g in r["gloss"].items()))
        if r["note"]:
            st.caption(r["note"])
    with st.expander("Sources and related examples"):
        for i,r in enumerate(rows,1):
            st.text(f"{i}. "+r["english"])
            for hit in r["examples"]:
                st.text(hit["english"]+" → "+hit["galo"])
                st.caption(hit["origin"])
    if len(rows)>1 or upload:
        stream=io.StringIO()
        writer=csv.writer(stream)
        writer.writerow(["Page","English","Galo","Method","Notes"])
        for r in rows:
            writer.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v
                             for v in (r["page"],r["english"],r["galo"],r["method"],r["note"])])
        st.download_button("Download bilingual CSV",stream.getvalue().encode("utf-8-sig"),"galo.csv","text/csv")
    else:
        with st.expander("Suggest a correction"):
            corrected=st.text_input("Galo correction",key="edit_"+rows[0]["english"])
            checked=st.checkbox("I am a fluent speaker and have verified this correction for reuse.",key="verify_"+rows[0]["english"])
            if st.button("Save correction",disabled=not corrected.strip()):
                save(db,[dict(english=rows[0]["english"],galo=corrected,origin="Local correction",unmatched=0)])
                if checked:
                    for item in records(db,False):
                        if item["english"]==rows[0]["english"] and item["galo"]==corrected.strip():
                            review(db,item["id"],item["english"],item["galo"])
                            break
                    st.success("Saved. Translate again to use the reviewed wording.")
                else:
                    st.success("Saved for speaker review.")
st.divider()
st.caption("Galo Welfare Society dictionary (2009) · [Galo phrases by Pakbi Lombi](https://omniglot.com/language/phrases/galo.htm) and [numbers](https://omniglot.com/language/numbers/galo.htm) via Simon Ager’s Omniglot · Educational use")


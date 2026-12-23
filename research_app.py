import csv
import hashlib
import json
import os
import sqlite3
from io import StringIO

import pandas as pd
import streamlit as st

from src.corpus import candidates, read_pairs
from src.dataset_loader import DEFAULT_DATA_DIR, load_word_dictionary
from src.documents import safe_cell, segments
from src.ollama_client import OllamaClient, OllamaError
from src.reviews import REVIEWS_DB, discard, records, review, save
from src.semantic import Index
from src.translator import Translator
from src.workbench import translate

st.set_page_config(page_title="Galo ↔ English", page_icon="📖", layout="wide")
db = REVIEWS_DB
dictionary = DEFAULT_DATA_DIR / "staging/dictionary_candidates.csv"


@st.cache_resource
def build(version):
    return Translator(load_word_dictionary())


try:
    engine = build(dictionary.stat().st_mtime_ns if dictionary.exists() else 0)
except ValueError as exc:
    st.error(str(exc))
    st.stop()

approved = records(db, True)
pending = records(db, False)
state = st.session_state


def enqueue(rows):
    save(db, [r for r in rows if r["method"] != "Reviewed pair"])
    state.notice = "Saved to Review. Duplicate pairs are skipped."
    st.rerun()


def download(frame, filename):
    safe = frame.apply(lambda col: col.map(safe_cell))
    st.download_button(
        "Download CSV", safe.to_csv(index=False).encode("utf-8-sig"), filename, "text/csv"
    )


with st.sidebar:
    st.header("Translation settings")
    source = st.radio("Translate from", ["English", "Galo"], horizontal=True).lower()
    target = "galo" if source == "english" else "english"
    mode = st.selectbox("Engine", ["Dictionary", "Local Ollama", "Ollama Cloud"])
    semantic = st.toggle(
        "Semantic retrieval",
        help="Uses local Nomic embeddings for related examples in either language.",
    )
    index = None
    if semantic:
        include = st.toggle("Include unverified dictionary sentences")
        pool = approved + (candidates() if include else [])
        if pool:
            try:
                with st.spinner("Preparing local vector index…"):
                    index = Index(pool, source)
            except (ValueError, OSError, KeyError, TypeError) as exc:
                st.warning(f"Using word overlap. Vector index unavailable. {exc}")
        else:
            st.info("Approve examples or enable dictionary sentences first.")
    model, client = "", None
    if mode != "Dictionary":
        cloud = mode == "Ollama Cloud"
        model = st.text_input("Model", "gemma4:31b" if cloud else "gemma3:1b", key=mode)
        if cloud:
            st.warning(
                "Sends text, matches, unknown words and reviewed examples to Ollama Cloud. Use authorized material only."
            )
            key = st.text_input("API key", os.getenv("OLLAMA_API_KEY", ""), type="password")
            try:
                client = OllamaClient("https://ollama.com", api_key=key)
            except OllamaError as exc:
                st.warning(f"{exc} Using dictionary mode.")
        else:
            client = OllamaClient()
    st.divider()
    st.metric("Dictionary candidates", f"{len(engine.word_rows):,}")
    st.metric("Reviewed pairs", len(approved))
    st.caption("Dictionary drafts preserve source word order. AI suggestions need speaker review.")

st.title("Galo ↔ English")
st.caption("Translation workspace  •  Galo Welfare Society dictionary, 2009")
if "notice" in state:
    st.success(state.pop("notice"))
editor, books, lookup, queue, corpus, lab = st.tabs(
    ["Translate", "Textbooks", "Dictionary", "Review", "Corpus", "Model lab"]
)
settings = (source, mode, model, semantic, semantic and include, index is not None)

with editor:
    left, right = st.columns(2, gap="large")
    with left:
        text = st.text_area(source.title(), height=190, max_chars=3000, key="text_" + source)
        if st.button("Translate", type="primary"):
            if text.strip():
                with st.spinner("Finding matches…"):
                    state.last = (
                        settings,
                        text,
                        translate(
                            engine, approved, text.strip(), source, client, model, index=index
                        ),
                    )
            else:
                st.warning("Enter text first.")
    with right:
        st.write(target.title())
        if "last" in state and state.last[:2] == (settings, text):
            r = state.last[-1]
            with st.container(border=True):
                st.text(r[target])
                st.caption(r["method"])
            if r["warning"]:
                st.warning(r["warning"] + " Showing dictionary draft.")
            elif r["dictionary_draft"]:
                st.caption("Dictionary draft")
                st.text(r["dictionary_draft"])
            if r["unknown"]:
                st.warning("Unmatched in dictionary • " + r["unknown"])
            if r["pages"]:
                st.caption("Dictionary PDF pages • " + r["pages"])
            if r["retrieval_error"]:
                st.warning(
                    "Semantic retrieval unavailable. Using word overlap. " + r["retrieval_error"]
                )
            if r["examples"]:
                with st.expander("Retrieved examples"):
                    st.caption(
                        "Reviewed 0 means an unverified dictionary example. Similarity measures vector proximity, not accuracy."
                    )
                    st.dataframe(
                        pd.DataFrame(r["examples"]).reindex(
                            columns=["english", "galo", "origin", "reviewed", "similarity"]
                        ),
                        hide_index=True,
                    )
            if r["method"] != "Reviewed pair" and st.button("Send to review"):
                enqueue([r])
        else:
            st.info("Your translation will appear here.")

with books:
    st.subheader("Translate a chapter")
    st.caption(
        "Upload an authorized text PDF or UTF-8 file. Check sentence boundaries before approval. Scans need OCR."
    )
    upload = st.file_uploader("Textbook", type=["pdf", "txt"])
    if upload:
        data = upload.getvalue()
        filekey = (upload.name, hashlib.sha256(data).hexdigest())
        try:
            if state.get("filekey") != filekey:
                state.parts = segments(data, upload.name)
                state.filekey = filekey
            parts, blank = state.parts
        except Exception as exc:
            st.error(f"Could not read the document. {exc}")
            parts, blank = [], []
        if blank:
            st.warning(f"No extractable text on pages {blank}")
        if parts:
            st.caption(f"{len(parts)} segments • {source.title()} → {target.title()} • {mode}")
            first = st.number_input("First segment", 1, len(parts), 1)
            last = st.number_input("Last segment", first, len(parts), min(first + 19, len(parts)))
            batch = (filekey, first, last, settings)
            if st.button("Translate selection", type="primary"):
                progress = st.progress(0)
                output = []
                active = client
                for i in range(first - 1, last):
                    page, sentence = parts[i]
                    row = translate(
                        engine,
                        approved,
                        sentence,
                        source,
                        active,
                        model,
                        f"{upload.name} · p. {page} · #{i + 1}",
                        index=index,
                    )
                    output.append(row)
                    if row["warning"] and not row["warning"].startswith("AI returned"):
                        active = None
                    progress.progress((i - first + 2) / (last - first + 1))
                state.batch = (batch, output)
            if "batch" in state and state.batch[0] == batch:
                output = state.batch[1]
                if any(r["warning"] for r in output):
                    st.warning(
                        "AI failed during this batch. Remaining drafts use dictionary lookup. See the warning column."
                    )
                frame = pd.DataFrame(output).drop(columns="examples")
                st.dataframe(frame, hide_index=True)
                download(frame, "chapter.csv")
                if st.button("Queue drafts for review"):
                    enqueue(output)

with lookup:
    query = st.text_input("Find an English or Galo word").strip().casefold()
    matches = [
        r
        for r in engine.word_rows
        if query in r["english"].casefold() or query in r["galo"].casefold()
    ]
    st.caption(f"{len(matches):,} matches • Extracted candidates require speaker review.")
    if matches:
        st.dataframe(pd.DataFrame(matches).drop(columns="row"), hide_index=True)

with queue:
    st.subheader("Speaker review")
    st.caption(
        "Drafts with the most distinct unmatched words appear first. Only a fluent reviewer should approve a pair."
    )
    with st.expander("Add an English–Galo example"):
        with st.form("example", clear_on_submit=True):
            en = st.text_area("English example")
            ga = st.text_area("Galo example")
            origin = st.text_input("Source or permission note")
            if st.form_submit_button("Add to queue"):
                if en.strip() and ga.strip() and origin.strip():
                    enqueue(
                        [dict(english=en, galo=ga, origin=origin, unmatched=0, method="Manual")]
                    )
                else:
                    st.error("Enter both texts and the source.")
    group = st.radio("Collection", [f"Pending ({len(pending)})", "Approved"], horizontal=True)
    pool = approved if group == "Approved" else pending
    if pool:
        by_id = {r["id"]: r for r in pool}
        idx = st.selectbox(
            "Select pair", list(by_id), format_func=lambda i: f"#{i} · {by_id[i]['english'][:65]}"
        )
        pair = by_id[idx]
        st.text(pair["origin"])
        with st.form(f"edit_{idx}_{group}"):
            en = st.text_area("English text", pair["english"])
            ga = st.text_area("Galo text", pair["galo"])
            confirm = st.checkbox("I have checked both texts for accuracy and permission to reuse.")
            if st.form_submit_button("Approve pair", type="primary"):
                if confirm:
                    try:
                        review(db, idx, en, ga)
                        state.pop("last", None)
                        state.notice = "Approved for use in both directions."
                        st.rerun()
                    except (ValueError, sqlite3.IntegrityError):
                        st.error("Check for empty fields or an existing duplicate pair.")
                else:
                    st.warning("Confirm the review before approval.")
        if st.checkbox("Enable removal", key=f"remove_{idx}") and st.button("Remove pair"):
            discard(db, idx)
            state.pop("last", None)
            st.rerun()
    else:
        st.info("No pairs in this collection.")
    if approved:
        st.subheader("Approved corpus")
        download(pd.DataFrame(approved)[["english", "galo", "origin"]], "approved-pairs.csv")


with corpus:
    st.subheader("Build the parallel corpus")
    external = DEFAULT_DATA_DIR / "staging" / "GALO.txt"
    if external.exists():
        with st.expander("External Galo vocabulary • phonetic reference only"):
            st.markdown(
                "[ASJP GALO](https://asjp.clld.org/languages/GALO), compiled by Julia Bischoffberger from Post (2007). [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). ASJP transcriptions are separate from the dictionary spelling and excluded from training."
            )
            entries = [
                line.split("\t")
                for line in external.read_text(encoding="utf-8-sig").splitlines()
                if "\t" in line
            ]
            st.dataframe(
                pd.DataFrame(entries, columns=["Concept", "ASJP transcription"]), hide_index=True
            )
    extracted = candidates()
    from src.grammar import profile

    with st.expander("Grammar patterns in the dictionary"):
        st.caption("Counts describe spelling and position. They do not prove grammatical roles.")
        st.dataframe(pd.DataFrame(profile(extracted)), hide_index=True)
    st.caption(
        f"{len(extracted):,} unverified sentence pairs extracted from the local Galo dictionary."
    )
    if extracted:
        with st.expander("Inspect dictionary sentences"):
            st.dataframe(pd.DataFrame(extracted)[["english", "galo", "origin"]], hide_index=True)
            if st.button("Queue dictionary sentences"):
                save(db, extracted)
                st.rerun()
    st.markdown(
        "[Galo Bible Corpus on Hugging Face](https://huggingface.co/datasets/dupitAI/Galo_bible_Corpus) requires publisher approval. The listing specifies CC BY-NC-SA 3.0."
    )
    uploaded = st.file_uploader("Import an authorized English–Galo CSV", type="csv")
    if uploaded:
        try:
            raw = uploaded.getvalue()
            fields = next(csv.reader(StringIO(raw.decode("utf-8-sig"))))
            if len(set(fields)) != len(fields) or len(fields) < 2:
                raise ValueError("Expected distinct English and Galo column headers.")

            def position(name, default):
                return next((i for i, v in enumerate(fields) if v.lower() == name), default)

            ec = st.selectbox("English column", fields, index=position("english", 0))
            gc = st.selectbox("Galo column", fields, index=position("galo", 1))
            note = st.text_input("Source, attribution and license")
            if note.strip():
                batch_rows = list(read_pairs(raw, uploaded.name + " · " + note, ec, gc))
                st.write(f"{len(batch_rows)} unique pairs")
                st.dataframe(pd.DataFrame(batch_rows[:5]), hide_index=True)
                with st.expander("Compare grammar patterns before import"):
                    st.caption(
                        "Preview only. Compare the same English patterns across sources before combining different spellings. Verse boundaries may span multiple clauses."
                    )
                    comparison = pd.concat(
                        [
                            pd.DataFrame(profile(rows)).assign(Source=label)
                            for rows, label in [
                                (extracted, "Dictionary"),
                                (batch_rows, "Uploaded CSV"),
                            ]
                        ]
                    )
                    comparison = comparison.sort_values(["English pattern", "Source"])
                    st.dataframe(comparison, hide_index=True)
                    download(comparison, "patterns.csv")
                authorized = st.checkbox(
                    "I checked the language pair and have permission to reuse these rows."
                )
                if st.button("Import for review", disabled=not authorized or not batch_rows):
                    save(db, batch_rows)
                    state.notice = "Imported for review. Existing duplicates were skipped."
                    st.rerun()
        except (csv.Error, ValueError, StopIteration) as exc:
            st.error(f"Check the UTF-8 CSV and selected columns. {exc}")

with lab:
    st.subheader("Compare local models")
    st.warning(
        "Research outputs may be incorrect or meaningless. Do not rely on them for textbooks."
    )
    run_name = st.selectbox(
        "Sentence training data",
        ["experimental", "approved"],
        format_func=lambda s: (
            "Unverified dictionary examples" if s == "experimental" else "Speaker-approved pairs"
        ),
    )
    folder = DEFAULT_DATA_DIR / "models" / run_name
    if (folder / "metrics.json").exists():
        report = json.loads((folder / "metrics.json").read_text())
        st.caption(
            f"{report['training_pairs']} training pairs · {report['held_out']} held-out pairs · Character similarity from 0 to 1 does not measure translation accuracy."
        )
        stages = [s for s in ("base", "tuned", "policy") if s in report]
        st.dataframe(pd.DataFrame({s: report[s] for s in stages}).T)
        prompt = st.text_input(f"Compare {source.title()} → {target.title()}", max_chars=150)
        if st.button("Compare checkpoints", disabled=not prompt.strip()):
            from src.learning import load, predict

            for stage in stages:
                st.write(stage.title())
                st.text(predict(load(folder / (stage + ".pt")), prompt, source) or "(empty)")
    else:
        st.info("No checkpoints for this collection. Training uses the command below.")
    st.code(
        r".venv\Scripts\python -m src.train" + (" --weak" if run_name == "experimental" else "")
    )
    st.caption(
        "Training runs on the CPU and replaces this collection’s checkpoints. Approved mode needs at least ten distinct eligible pairs."
    )

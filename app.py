"""Local dictionary-assisted Galo–English translation interface."""

from __future__ import annotations

import os

import pandas as pd
import streamlit as st

from src.dataset_loader import load_source_entries, load_word_dictionary
from src.ollama_client import OllamaClient, OllamaError
from src.translator import Translator


st.set_page_config(page_title="Galo–English Dictionary Translator", page_icon="🌐", layout="wide")
st.title("Galo–English Dictionary Translator")
st.warning(
    "This app uses candidate word mappings extracted from the dictionary index. "
    "The mappings need review by Galo speakers. Sentence output is word substitution; "
    "it does not model Galo grammar or produce verified fluent translations."
)

try:
    words = load_word_dictionary()
    source_entries = load_source_entries()
except ValueError as exc:
    st.error(str(exc))
    st.stop()

translator = Translator(word_rows=words, sentence_rows=[])

with st.sidebar:
    st.subheader("Loaded dictionary data")
    st.metric("Candidate word mappings", len(words))
    st.metric("Galo source entries", len(source_entries))
    st.caption("Each candidate retains a page reference and review status.")

translate_tab, dictionary_tab, source_tab = st.tabs(["Translate", "Dictionary lookup", "Source entries"])

with translate_tab:
    st.caption("Enter a word, phrase, or sentence. Unknown words are preserved and reported.")
    source = st.selectbox("Source language", ["Galo", "English"], key="source_language")
    target = "English" if source == "Galo" else "Galo"
    st.text_input("Target language", value=target, disabled=True)
    text = st.text_area("Text to translate", height=120, placeholder="Type a word or sentence")
    with st.expander("Generative AI translation (Ollama Cloud)"):
        use_ollama = st.checkbox("Use Ollama Cloud for an AI-generated suggestion", value=True)
        ollama_model = st.text_input("Ollama Cloud model", value="gemma4:31b", disabled=not use_ollama)
        ollama_api_key = st.text_input(
            "Ollama API key",
            value=os.environ.get("OLLAMA_API_KEY", ""),
            type="password",
            disabled=not use_ollama,
            help="Used only when you click Translate. The key is not saved to project files.",
        )
        st.caption(
            "When enabled, clicking Translate sends your text and up to 30 matching extracted dictionary "
            "candidates to Ollama Cloud. The model output is unverified."
        )
    if st.button("Translate", type="primary"):
        result = translator.predict_translation(text, source, target)
        ollama_error = None
        if use_ollama and text.strip():
            try:
                client = OllamaClient(base_url="https://ollama.com", api_key=ollama_api_key)
                result = client.suggest_translation(
                    text=text,
                    source_language=source,
                    target_language=target,
                    model=ollama_model,
                    word_rows=words,
                    sentence_rows=[],
                    unknown_words=result["unknown_words"],
                )
            except OllamaError as exc:
                ollama_error = str(exc)
        if ollama_error:
            st.warning(f"Ollama Cloud could not generate a suggestion. Showing the local dictionary result. {ollama_error}")
        st.subheader("AI-generated translation candidate" if result["method"].startswith("Ollama") else "Dictionary-based result")
        st.markdown(f"### {result['translated_text'] or '—'}")
        st.write(f"**Method:** {result['method']}")
        if result["unknown_words"]:
            st.write("**Unmatched words:** " + ", ".join(result["unknown_words"]))
        st.info(result["message"])
        if result["sources"]:
            st.caption("Source references for matched words (PDF page / printed page):")
            st.dataframe(pd.DataFrame(result["sources"]).drop_duplicates(), hide_index=True, use_container_width=True)

with dictionary_tab:
    st.subheader("Extracted English–Galo index candidates")
    st.caption("These pairs are candidates, not speaker-verified translations. Search in either language.")
    query = st.text_input("Search dictionary", key="candidate_search").casefold().strip()
    frame = pd.DataFrame(words).rename(columns={
        "english": "English candidate",
        "galo": "Galo candidate",
        "part_of_speech": "Part of speech",
        "source_pdf_page": "PDF page",
        "source_printed_page": "Printed page",
        "review_status": "Review status",
    })
    if query:
        mask = frame.apply(lambda row: row.astype(str).str.casefold().str.contains(query, regex=False).any(), axis=1)
        frame = frame[mask]
    st.dataframe(frame.drop(columns=["row"], errors="ignore"), use_container_width=True, hide_index=True)

with source_tab:
    st.subheader("Galo–English source entries")
    st.caption("Reconstructed entry text is shown for checking against the cited PDF page; it is not treated as a verified gloss.")
    query = st.text_input("Find a Galo headword or text", key="source_search").casefold().strip()
    entry_frame = pd.DataFrame(source_entries)
    if query:
        mask = entry_frame.apply(lambda row: row.astype(str).str.casefold().str.contains(query, regex=False).any(), axis=1)
        entry_frame = entry_frame[mask]
    st.dataframe(entry_frame, use_container_width=True, hide_index=True, height=520)

st.caption(
    "Source: Galo-English Dictionary with English-Galo Index, Galo Welfare Society / "
    "Galo Language Development Committee, first edition © 2009. Obtain appropriate permission "
    "before distributing extracted content or deploying a public copy."
)

"""Streamlit interface for the local translation controller."""

import csv
import sqlite3

import streamlit as st

from .controller import TranslationController
from .languages import available

ERRORS = (OSError, ValueError, csv.Error, sqlite3.Error)


def select_example(text):
    st.session_state.english = text
    st.session_state.pop("output", None)


def inputs(profile):
    if profile.builtin:
        samples = ("How are you?", "Where are you going?", "I love you.")
        for col, sample in zip(st.columns(3), samples):
            col.button(sample, on_click=select_example, args=(sample,), width="stretch")
    text = st.text_area(
        "English", key="english", placeholder="Type or paste a sentence or paragraph…", height=140
    )
    with st.expander("Translate a PDF or text file"):
        upload = st.file_uploader("English document", type=["pdf", "txt"])
        st.caption("Use a searchable PDF or UTF-8 text file. Scans need OCR first.")
    if upload:
        st.info(f"Translating {upload.name} instead of the text above.")
    return text, upload


def choose_meanings(rows, key):
    resolved = list(rows)
    for i, row in enumerate(rows):
        if row["method"] != "Context needed":
            continue
        choices = {item["english"]: item for item in row["examples"]}
        chosen = st.selectbox(
            f"Which meaning fits sentence {i + 1}?",
            list(choices),
            index=None,
            key=f"sense_{i}_{key}",
        )
        if chosen:
            resolved[i] = dict(
                row,
                target=choices[chosen]["target"],
                method="Dictionary",
                note="",
                examples=[choices[chosen]],
            )
    return resolved


def result_card(rows, name):
    with st.container(border=True):
        st.subheader(f"{name} translation")
        if not rows:
            st.caption("Your translation will appear here.")
            return
        gaps = sum(not row["target"] for row in rows)
        if gaps < len(rows):
            st.text("\n".join(row["target"] or f"[{i} …]" for i, row in enumerate(rows, 1)))
        if any("draft" in row["method"].lower() for row in rows):
            st.caption(f"Draft · Please check the wording with a fluent {name} speaker.")
        elif not gaps:
            st.caption(" · ".join(dict.fromkeys(r["method"] for r in rows)))
        if gaps:
            st.info(
                f"Add a {name} correction below."
                if len(rows) == 1
                else f"{gaps} segments need a correction. Select a sentence below."
            )
        notes = dict.fromkeys(
            r["note"] for r in rows if r["note"] and r["method"] != "Example-based draft"
        )
        for note in notes:
            st.caption(note)


def evidence(rows):
    with st.expander("Sources and related examples"):
        for i, row in enumerate(rows, 1):
            st.text(f"{i}. {row['english']}")
            rank = row.get("ranking")
            if rank and rank["alternatives"] > 1:
                st.caption(
                    f"Selected from {rank['alternatives']} drafts by example support and word order. "
                    f"Relative weight {rank['relative_weight']:.0%} (not an accuracy estimate)."
                )
            elif rank:
                st.caption("Only one draft fit the available patterns. Its accuracy is unknown.")
            if not row["target"] and row["gloss"]:
                st.caption("Individual dictionary entries")
                st.text("  ·  ".join(f"{w} → {g}" for w, g in row["gloss"].items()))
            for hit in row["examples"]:
                st.text(hit["english"] + " → " + hit["target"])
                st.caption(hit["origin"])


def correction(controller, rows, key):
    name = controller.profile.name
    with st.expander("Suggest a correction"):
        selected = 0
        if len(rows) > 1:
            selected = st.selectbox(
                "Sentence", range(len(rows)), format_func=lambda i: f"{i + 1}. {rows[i]['english']}"
            )
        row = rows[selected]
        widget = f"{name}_{key[-1]}_{selected}_{row['english']}_{row['target']}"
        target = st.text_input(
            f"{name} correction", value=row["target"], key="edit_" + widget
        ).strip()
        incomplete = "[" in target or "]" in target
        if incomplete:
            st.caption("Replace the bracketed words before saving.")
        verified = st.checkbox(
            "I am a fluent speaker and have verified this correction for reuse.",
            key="verify_" + widget + target,
        )
        if st.button("Save correction", disabled=not target or incomplete):
            updated, message = controller.apply_correction(rows, selected, target, verified)
            new_key = controller.result_key(key[1], key[2])
            st.session_state.output = (new_key, updated, st.session_state.output[2])
            st.session_state.notice = message
            st.rerun()


def run_translation(controller, text, upload):
    progress = st.empty()
    try:
        document = (upload.getvalue(), upload.name) if upload else None
        with st.spinner("Translating…"):
            return controller.translate(text, document, progress.progress)
    finally:
        progress.empty()


def workspace(profile):
    state = st.session_state
    if "controller" not in state or state.controller.profile != profile:
        state.controller = TranslationController(profile)
        state.pop("output", None)
    controller = state.controller
    st.title(f"English → {profile.name}")
    st.caption("Translate locally · Check drafts and save corrections for future translations.")
    text, upload = inputs(profile)
    file_id = upload.file_id if upload else None
    if st.button(f"Translate to {profile.name}", type="primary", width="stretch"):
        state.pop("output", None)
        rows, blank = run_translation(controller, text, upload)
        state.output = (controller.result_key(text, file_id), rows, blank)
    key = controller.result_key(text, file_id)
    if "output" not in state or state.output[0] != key:
        result_card([], profile.name)
        return
    _, rows, blank = state.output
    if "notice" in state:
        st.success(state.pop("notice"))
    if blank:
        st.warning(f"No text on pages {blank}.")
    rows = choose_meanings(rows, key)
    result_card(rows, profile.name)
    correction(controller, rows, key)
    evidence(rows)
    if len(rows) > 1 or upload:
        st.download_button(
            "Download bilingual CSV",
            controller.export(rows),
            file_name=profile.name.lower() + ".csv",
            mime="text/csv",
        )


def main():
    profiles = {p.name: p for p in available()}
    name = (
        st.selectbox("Target language", list(profiles))
        if len(profiles) > 1
        else next(iter(profiles))
    )
    profile = profiles[name]
    try:
        workspace(profile)
    except ERRORS as exc:
        st.error(str(exc))
    if profile.builtin:
        st.divider()
        st.caption(
            "Galo Welfare Society dictionary (2009) · "
            "[Galo phrases by Pakbi Lombi](https://omniglot.com/language/phrases/galo.htm) · "
            "[Numbers](https://omniglot.com/language/numbers/galo.htm) and "
            "[examples](https://www.omniglot.com/writing/galo.htm) via Simon Ager’s Omniglot · Educational use"
        )

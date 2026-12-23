# English → Galo

See the software engineering report in [Word](docs/Software-Engineering-Report.docx) or [Markdown](docs/translator-guide.md) for architecture, dependencies, language portability, evaluation, installation and handover.

The public translator defaults to Galo. Additional local language profiles appear in a target selector only when installed. The optional research interface remains specific to Galo.

## Application structure

| Responsibility | Files |
| --- | --- |
| Streamlit entry point and view | `app.py` and `src/view.py` |
| Translation, corrections, document progress and exports | `src/controller.py` |
| Language discovery, engine creation and CSV matching | `src/languages.py` |
| Galo translation, grammar, statistical drafts and retrieval | `src/english_galo.py`, `src/grammar.py`, `src/patterns.py`, `src/drafts.py`, `src/semantic.py` |
| SQLite review storage and document I/O | `src/reviews.py` and `src/documents.py` |
| Optional experiments | `research_app.py`, `src/workbench.py`, `src/learning.py` and `src/train.py` |

Each browser session reuses its translation engine until the selected profile, source file timestamps or review database change. The Galo engine loads its vector index on demand. Back up `data/reviews.sqlite` and any custom language folders before moving to another machine.

## Add another target language

1. Copy `templates/language` to `data/languages/YourLanguage`. Use the actual language name for the folder. Keep Galo in its original location.
2. Fill both CSV files with authorized UTF-8 data. Use one mapping per row. Both files require `english` and `target` columns. The optional `source` column records provenance. Use consistent `part_of_speech` labels in the dictionary to enable word substitutions.
3. Refresh the app, select the new language and verify a known sentence. Each profile has its own `reviews.sqlite`. The existing database schema uses the legacy column name `galo` internally for target text.

Additional profiles support exact mappings, verified corrections and unambiguous single-word substitutions in matching sentence frames. They do not inherit Galo suffixes, Galo AI prompts or vector search. More advanced language-specific grammar requires a separate engine. Local datasets and corrections are ignored by Git.

## Development checks

Use `requirements-app.txt` for the public translator, `requirements-research.txt` for the optional research tools, or `requirements.txt` for development including tests and Ruff. From the project root run:

```powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\ruff check .
.\.venv\Scripts\ruff format --check .
```

## First run from the private GitHub repository

Install Python 3.12 and Ollama on Windows. Open PowerShell in the cloned folder. The private repository already tracks three dictionary CSVs. Only use them if authorized. Keep the repository private and do not redistribute the extracted material.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-app.txt
.\.venv\Scripts\python.exe -m src.corpus
.\.venv\Scripts\python.exe prepare_data.py --phrases
ollama pull nomic-embed-text
ollama pull gemma3:1b
& ".\Start Translator.cmd"
```

The phrasebook step uses Omniglot for educational purposes. Run it once on a fresh clone.

## Updating an existing installation

Back up any hand-edited `data/staging/examples.csv` first. Run `python -m src.corpus` to regenerate it from local dictionary entries, including consecutive examples and contractions. Run `python prepare_data.py --samples` once to add [Mark W. Post’s sample sentences via Omniglot](https://www.omniglot.com/writing/galo.htm) for educational use. The app reads the saved samples offline. All extracted pairs remain unreviewed.

The matcher expands common contractions and compares short English sentences with stored examples. It can replace one or two dictionary-aligned words, including explicit singular subjects in supported constructions. It keeps the example’s Galo order and ranks alternatives by evidence and adjacent word frequencies. Close ties go to the existing fallback. A ranking weight measures relative support among candidates. Only a fluent speaker can confirm the draft.

The experimental composer in `src/patterns.py` scans each distinct pair. For short past-tense clauses it counts observed subject and object positions, object forms and verbs ending in `kaa`. It can reuse a verb from one clause and an object from another. For negative “know where to” sentences it assumes that a place expression can serve as the object of a negative predicate. That assumption needs speaker review. It requires a matching place expression, repeated negative evidence and at least two past verbs supporting transitive patterns. Word order and form counts are weighted by review status and combined with smoothed Galo bigram probabilities. A single candidate has no competing draft to compare against.

Run `python -m src.evaluate_patterns` to check contraction retrieval and separately test drafts with each reference held out. Exact wording can miss valid alternatives. Neither measure establishes overall translation accuracy.

## Everyday use

Open Start Translator.cmd. Enter English and click Translate to Galo. The optional upload accepts text PDFs or UTF-8 files. Each output line corresponds to one English segment. Bracketed numbers mark unresolved segments. Bracketed English words in a draft still need translation.

Open **Suggest a correction** and select the sentence if there are several. Edit the proposed wording, replace any bracketed words, and save it. Check the verification box only after a fluent speaker has confirmed the full sentence. Verified pairs are stored locally in `data/reviews.sqlite` and used on subsequent translations. Unverified suggestions wait for review. This updates retrieval and example statistics without retraining Gemma.

For progressive verbs, the matcher aligns dictionary stems with forms seen in other sentences and can project the recurring `duu` ending onto new stems. Common questions work without a final question mark. When the other methods fail, `src/drafts.py` keeps up to 12 candidate sequences per step, scoring vocabulary choices and neighbouring Galo words. It also tries verb-final order for simple clauses. This fallback can miss grammatical distinctions, especially in complex clauses. When there is too little vocabulary to propose a draft, the correction box remains available.

The main app checks reviewed pairs, common phrases, extracted example sentences and dictionary entries before generation. Other sentences use local Nomic vector search and lexical matches. Short grammar patterns produce tentative drafts. For remaining sentences with vocabulary coverage, local Gemma 3 1B receives retrieved examples and vocabulary. The app rejects unsupported outputs, so some text stays unresolved. It never sends input to a cloud service. The dictionary, templates and model cannot ensure grammatical correctness.

The local educational phrasebook includes phrases provided by Pakbi Lombi and number words sourced from Mark Post (2007), via Simon Ager’s Omniglot. See https://omniglot.com/language/phrases/galo.htm and https://omniglot.com/language/numbers/galo.htm and https://omniglot.com/copyright.htm. The CSV splits alternative translations, normalizes labels, adapts reply prompts, and uses cardinal forms 1–20. Educational use only. Save the two HTML source files as data/staging/phrases.html and numbers.html, then run python -m src.phrasebook to rebuild. Run python -m src.corpus for dictionary examples. Install gemma3:1b and nomic-embed-text with Ollama. The first uncached vector search takes longer.

Jurist Dupit’s GaloNMT-18K was downloaded for inspection only. Its vocabulary and reported repetition problems make it unsuitable as the default here. Its gated training corpus was not downloaded.

## Optional research interface

The instructions below for bidirectional use, settings, training and review apply only to the separate research interface. Launch it with streamlit run research_app.py --server.address 127.0.0.1 in the activated environment.

## Workflow

1. Choose English or Galo in the sidebar. Dictionary mode is offline and preserves source order. Exact approved pairs take precedence, then exact dictionary entries.
2. For experimental generation select Local Ollama (gemma3:1b, installed with ollama pull gemma3:1b). Lexical retrieval supplies up to 30 dictionary candidates and five approved pairs ranked by token overlap. No vector service is required. Ollama Cloud is optional and sends the input, unknown terms and retrieved context to ollama.com using an API key. Only send authorized content.
3. Textbooks accepts UTF-8 text or searchable PDFs. Choose a segment range and export a bilingual CSV. Scans need separate OCR. Check page breaks, abbreviations and mixed layouts. A service failure switches remaining segments to local lookup.
4. Send drafts to Review or add examples manually. The queue prioritizes distinct unmatched words. A fluent reviewer should correct both fields and check reuse rights. Approvals are reusable immediately in both directions. Back up data/reviews.sqlite locally. Approved CSV exports escape spreadsheet formula prefixes with an apostrophe.
5. For evaluation, set aside unseen textbook sentences before approval. Compare dictionary and local AI drafts against independent speaker translations. Record omissions, meaning changes and terminology errors. The app does not train model weights. No textbook accuracy estimate is available.

Run .venv\Scripts\python -m pytest -q for software tests.

## Run on Windows

Open PowerShell in the project folder:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Only if the dictionary CSVs are missing, use your authorized copy of the PDF to rebuild the files in a fresh folder. The source book reserves reproduction rights.

```powershell
python scripts/extract_dictionary_pdf.py "C:\path\to\dli.language.0936.pdf" --output data/staging/galo_english_entries.csv --index-output data/staging/english_galo_index.csv
streamlit run app.py
```

The extractor creates `galo_english_entries.csv`, `english_galo_index.csv`, and `dictionary_candidates.csv` in `data/staging/`. The ignore rules exclude new staging files. The three dictionary CSVs from the previous upload remain tracked.


## Data and source

Candidate mappings have columns `galo`, `english`, `part_of_speech`, `source_pdf_page`, `source_printed_page`, `source_line`, and `review_status`. The source-entry CSV preserves `galo_headword`, full reconstructed `entry_text`, source PDF/printed pages, and review status. These are review records, not automatically verified translations.

The PDF identifies the work as *Galo-English Dictionary with English-Galo Index*, first edition © 2009 Galo Language Development Committee, published by Galo Welfare Society. The source describes Laree as its standard variety and marks some Puugoo and North-Western forms; preserve dialect labels during review. It also reserves reproduction rights. Obtain permission before redistributing extracted data or deploying a public app containing it.



## Local research workflow

Only English and Galo are supported. The 35 ASJP GALO concepts are a separate phonetic reference compiled by Julia Bischoffberger from Post (2007), https://asjp.clld.org/languages/GALO under CC BY 4.0. The original GALO.txt is displayed with concept and transcription split into columns. No ASJP entries enter training or retrieval.

The external https://huggingface.co/datasets/dupitAI/Galo_bible_Corpus is gated by the publisher. Its metadata lists CC BY-NC-SA 3.0. No gated rows were used. After access approval, upload an authorized UTF-8 CSV under Corpus, choose the two columns, record the attribution and terms, and check the preview. Confirm that it contains only the requested language pair. The importer cannot independently identify languages or rights. Only speaker-approved rows enter translation memory. Keep noncommercial and share-alike conditions with derivatives.

From the project directory with the virtual environment activated, use the following commands.

    python -m src.corpus
    ollama pull nomic-embed-text
    python -m src.semantic
    python -m src.train --weak
    python -m src.train

The first command extracts unverified examples from the local source entries using punctuation and quote patterns. Fragments, incorrect alignments and OCR errors are possible. Inspect them in Corpus. The next two commands prepare local embeddings. Select Local Ollama and enable Semantic retrieval to use the vector index. To experiment before speaker review, explicitly enable unverified examples. This may include incorrect pairs. Nomic has no established Galo quality here. Retrieval blends word overlap with cosine similarity above a heuristic cutoff of 0.45. The local cache under data/vectors can be regenerated after an embedding model change. On retrieval failure the app uses word overlap. Cloud mode also sends the retrieved examples to the provider when generation runs.

The last two commands are alternatives. The experimental run uses dictionary sentence candidates. The approved run uses reviewed sentences only for fine-tuning and requires ten eligible pairs. Both start from dictionary pretraining. Both run locally on CPU and replace their own checkpoint set. Use --epochs to change supervision and --steps 0 to skip reinforcement learning. For Windows use the CPU PyTorch wheels from https://download.pytorch.org/whl/cpu and the project requirements.

The custom character GRU uses target-language markers and an encoder-decoder architecture. It trains for two dictionary epochs and then ten sentence epochs by default. The policy stage uses 24 REINFORCE updates with greedy decoding as the baseline, character similarity to the reference as reward, and an auxiliary supervised loss. This is automatic reward training without human preference labels. Gemma weights are unchanged.

Model lab loads the local base, tuned and policy files and reports separate scores for each direction. The split uses seed 42, excludes strings longer than 100 characters from sentence training, and reserves 10 percent of eligible unique pairs before reversing them. Rows sharing either held-out side are excluded from training. The metric is mean difflib SequenceMatcher ratio. It is sensitive to spelling and length and cannot establish correct meaning. Keep these experimental weights private and use independent speaker-reviewed NCERT examples before deployment.



## Grammar comparison

In research_app.py open Corpus. Expand Grammar patterns in the dictionary for a baseline. For an authorized parallel CSV, select the English and Galo fields and enter the source and rights note. Expand Compare grammar patterns before import to inspect or export the counts without saving pairs. Keep Bible examples in preview for analysis. Import for review is a separate action and approval makes examples available to the translator. The profile lowercases surface forms and counts first and last tokens. It does not infer syntactic roles or convert spelling systems.

The main app adapts a few dictionary sentences using singular subject and object forms. These remain unverified drafts. Entering the standalone word “that” opens a dictionary sense selector. The selector does not infer spatial relations inside longer sentences.


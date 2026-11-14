# Galo–English Dictionary Translator

A local Streamlit app for searching and translating words/phrases using candidate mappings extracted from the supplied *Galo-English Dictionary with English-Galo Index*. The app preserves source page references and labels extracted mappings as needing review.

## Run on Windows

Open PowerShell in the project folder:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

The extracted dictionary CSVs are kept out of Git because the source book reserves reproduction rights. Put your authorized copy of the PDF on the computer and generate the local CSV files:

```powershell
python scripts/extract_dictionary_pdf.py "C:\path\to\dli.language.0936.pdf" --output data/staging/galo_english_entries.csv --index-output data/staging/english_galo_index.csv
streamlit run app.py
```

The extractor creates `galo_english_entries.csv`, `english_galo_index.csv`, and `dictionary_candidates.csv` in `data/staging/`. The app reads the first and third files. The generated staging directory is ignored by Git because it contains extracted source content.

## What the app does

- Looks up dictionary words and phrases in either direction.
- Substitutes known dictionary candidates in a sentence, keeps punctuation, and reports unmatched words.
- Shows source page references and reconstructed source entries for review.
- Optionally asks Ollama Cloud for a generative translation suggestion using only the input and up to 30 matching dictionary candidates.

## Ollama Cloud

In the Translate tab, leave **Use Ollama Cloud for an AI-generated suggestion** enabled, enter an Ollama API key in the password field, choose the model tag, and click **Translate**. The default model tag is `gemma4:31b`. The key can instead be supplied through the `OLLAMA_API_KEY` environment variable. It is sent only in the Authorization bearer header and is not written to project files. The app calls `https://ollama.com/api/chat`; Ollama's current docs specify that direct cloud inference uses this endpoint and requires an API key in a Bearer header. [Ollama authentication docs](https://github.com/ollama/ollama/blob/main/docs/api/authentication.mdx), [Ollama Cloud docs](https://github.com/ollama/ollama/blob/main/docs/cloud.mdx)

When enabled, clicking Translate sends the entered text, language direction, unknown-word list, and up to 30 matching extracted dictionary candidates to Ollama Cloud. Do not send sensitive text. If the key is missing, the request fails, or Ollama is unavailable, the app shows the local dictionary-based result instead. AI output remains a suggestion and should be reviewed by Galo speakers.

This is a dictionary-assisted prototype with an optional generative-AI fallback, not a trained or validated machine-translation model. Local translation keeps input word order and does not translate Galo grammar, inflection, or sentence structure. Ollama can propose sentence wording, but the extracted candidates need speaker review before they can be marked verified. A proper sentence model requires an authorized, reviewed Galo–English parallel corpus and speaker-reviewed evaluation data.

## Data and source

Candidate mappings have columns `galo`, `english`, `part_of_speech`, `source_pdf_page`, `source_printed_page`, `source_line`, and `review_status`. The source-entry CSV preserves `galo_headword`, full reconstructed `entry_text`, source PDF/printed pages, and review status. These are review records, not automatically verified translations.

The PDF identifies the work as *Galo-English Dictionary with English-Galo Index*, first edition © 2009 Galo Language Development Committee, published by Galo Welfare Society. The source describes Laree as its standard variety and marks some Puugoo and North-Western forms; preserve dialect labels during review. It also reserves reproduction rights. Obtain permission before redistributing extracted data or deploying a public app containing it.

## Project files

The app is in `app.py`; CSV loading is in `src/dataset_loader.py`; translation logic is in `src/translator.py`; the PDF extraction utility is `scripts/extract_dictionary_pdf.py`. Extracted dictionary files stay in local `data/staging/`, which is ignored by Git.

# English to Galo translation system

**Software engineering report and developer handover**

Implementation reviewed on 23 December 2026. For project leads, engineers and language reviewers.

### 1. Engineering assessment

The project helps a fluent speaker prepare and correct translations of English educational material. It can retrieve a known translation, draft a new sentence from related examples, or identify a gap. A teacher or reviewer remains responsible for meaning and suitability before classroom use.

**Can we switch to a different language by replacing the data?** Yes for a dictionary and phrasebook pilot. Install two CSV files in a separate language folder. The app discovers the folder and keeps each language’s corrections separate. Leave the Galo source files in place.

| Intended outcome | Feasibility with this code |
|---|---|
| Look up approved terms and sentences | Ready for a pilot with authorized CSVs and a speaker to review the mappings. No Python changes are required. |
| Draft short sentences from stored examples | Limited support. One word can change when both entries have the same grammatical label and exactly one output survives. |
| Match the full Galo feature set | Requires engineering. Grammar, prompts, retrieval and the training pipeline contain Galo-specific assumptions. |
| Publish translated textbooks automatically | Unsupported. Independent assessment of meaning, terminology and grammar is still required. |

### Recommendation

Start with one chapter and one new language. Measure how much a reviewer can reuse, how long corrections take and which errors recur. Use that evidence to decide whether to implement a new grammar engine. Keep the reviewed test chapter out of training and retrieval.

### Reading map

Sections 2–5 cover requirements, design, libraries and data. Sections 6–7 trace a translation and correction. Sections 8–9 explain portability and a working pilot. Sections 10–13 cover research, verification, installation and operations.

## 2. Requirements and system boundary

The public product runs as a local Streamlit application. A separate research interface supports corpus review and model experiments. The long-term use case is English educational material, including NCERT content where reuse is authorized.

### Who uses each interface?

| Role | Main task | Observable result |
|---|---|---|
| Translator | Enter English text or upload a searchable PDF or UTF-8 file. | One output per segment, with drafts and gaps identified. |
| Fluent reviewer | Compare the source, draft and evidence. Correct a sentence and confirm it for reuse. | The verified pair takes priority on a subsequent lookup. |
| Data maintainer | Prepare authorized files, check provenance and back up review data. | Updated data loads under the intended language profile. |
| Researcher | Compare retrieval methods and experimental Galo checkpoints. | A reproducible evaluation with separate scores in each direction. |

### Functional acceptance criteria

1. A known phrase should be available even when the local model server is stopped. An incomplete draft must identify unresolved words.
2. Uploads take priority over typed text. Blank pages must be reported. Bilingual CSV output must retain page numbers for document segments.
3. Pending suggestions must stay out of public lookup. Approval in one profile must leave the other profiles unchanged.
4. A user must be able to switch installed targets without changing code. Language-specific rules must run only in the engine selected for that profile.

### Scope limits

The system extracts text, not page layout. It has no built-in optical character recognition (OCR), layout-preserving textbook export, public translation API, user authentication or centrally managed reviewer roles. These are design limits for deployment. The public interface accepts English as its source. Reverse Galo translation is available in the research interface.

## 3. Architecture and responsibilities

The public application uses an MVC-style separation. The view collects input, the controller coordinates a request, and a selected engine uses mappings and persistent records. They run in one Python process. Ollama runs separately when requested.

### Request path

| Boundary | What passes through it |
|---|---|
| Browser to view | app.py starts src/view.py. Streamlit holds the selected profile, text, upload and last result in the browser session’s server-side state. |
| View to controller | src/controller.py receives text or a document as bytes and filename. It splits the input and reports progress for multiple segments. |
| Controller to profile | src/languages.py creates EnglishGalo for the built-in profile or MappedEngine for a CSV profile. Both expose translate(text). |
| Engine to storage | Load mappings and approved pairs. The Galo engine can request local embeddings and generation. SQLite persists edits. |
| Controller to view | The controller normalizes the output field to target, attaches page numbers and returns rows plus a list of blank pages. |

### Interface contract for developers

Each result includes english, target, method, examples, note, gloss and page. An example includes english, target and origin. Some Galo results also supply ranking details. The controller converts the legacy galo field to target at this boundary. An empty target signals unresolved text.

The controller reuses one engine in a session. Profile changes reset the controller. Source and review file timestamps invalidate prior results and trigger engine rebuilding on a later request. Saving a correction also clears the cached engine.

### Why separate the research interface?

research_app.py uses src/workbench.py and src/translator.py for bidirectional experiments. It shares document handling and review storage with the public application. Its engine options, cloud settings and checkpoint comparisons belong to the research interface. A successful research run does not switch the public engine.

## 4. Technology stack and dependencies

The inspected environment uses Windows and Python 3.12.10. The table lists the project’s direct package requirements, their roles and the versions declared by the project. Only the first three packages are direct public-app requirements.

| Package | Requirement | Responsibility |
|---|---|---|
| Streamlit | 1.67.0 | Browser interface, session state, file uploads, downloads and UI tests. |
| NumPy | 2.5.4 | Embedding arrays, normalization, similarity scores and local vector files. |
| pdfplumber | 0.11.10 | Text extraction from PDFs and dictionary source preparation. |
| pandas | 2.0 or later | Research tables, filtering and CSV preparation. |
| PyTorch (torch) | 2.6 or later | Character network, automatic differentiation, training and checkpoint loading. |
| msvc-runtime | Windows only | Native runtime support for research dependencies. No version pin. |
| pytest | 7.0 or later | Automated tests, temporary files and database isolation. |
| Ruff | 0.9 or later | Development lint and formatting checks. |

### Runtime services and supporting libraries

Ollama serves gemma3:1b for local generation and nomic-embed-text:latest for English embeddings. The application uses Python’s HTTP client. No Ollama Python SDK or external vector database is required. SQLite is part of Python.

pdfplumber brings in pdfminer.six for parsing and pypdfium2 for PDF support. The tests also import pypdfium2 directly. These are transitive packages. For an exact environment record, capture pip freeze on the destination machine and record the output of ollama list.

### Python standard library inventory

Storage and interchange use csv, sqlite3, io, json, pathlib, tempfile and contextlib. Text and scoring use re, html, unicodedata, collections, itertools, difflib, math and random. Integration uses urllib, hashlib, os, sys, subprocess, shutil, argparse and ctypes. Structure and tests use dataclasses, typing, unittest.mock and future annotations.

## 5. Data sources, schemas and persistence

### Galo data inventory

| Source | Local records | Use and quality |
|---|---|---|
| Galo Welfare Society dictionary (2009) | 6,941 | Extracted English–Galo word entries in dictionary_candidates.csv. Multiple senses and source pages are retained. |
| Dictionary examples | 1,875 | Pairs in examples.csv extracted from quoted text. OCR and alignment errors are possible. |
| Omniglot educational material | 102 | Phrases, number words and sample sentences. Includes alternatives and adapted labels. |

The base corpus contains 1,977 phrase and sentence records. Counting entries does not establish unique meanings or speaker approval. The inspected review database had zero pending and zero verified pairs. The counts will change as maintainers add data.

### Storage map

| Location | Contents and lifecycle |
|---|---|
| data/staging/ | Source entries, index, dictionary candidates, examples, phrasebook and cached sample HTML. Preserve authorized source material and edits. |
| data/reviews.sqlite | Galo suggestions and approvals. Each additional language has a separate database in its own folder. |
| data/vectors/ | Regenerable .npy arrays keyed by the model name, source field and ordered source texts. |
| data/models/ | Research weights and metrics. Archive prior runs before starting a replacement run. |

### Review schema

The pairs table has an integer primary key id, required english and galo strings, required origin, an integer priority and a reviewed flag that defaults to zero. The pair of strings is unique. Two different targets for the same source can coexist. Custom profiles reuse the legacy galo column to store their target text.

The Galo dictionary and the Omniglot material have distinct reuse conditions. Retain attribution and permissions when handing over a copy. Source pages include omniglot.com/language/phrases/galo.htm, omniglot.com/language/numbers/galo.htm and omniglot.com/writing/galo.htm.

## 6. How the Galo engine translates

Consider “Where are you going?” The local engine produced the draft **&#96;yool &#96;laa &#96;induu &#96;ko?** It reused the structure of “Where are you staying?” and evidence for the verb from other sentences. A speaker still needs to confirm the resulting question. The example illustrates how a new sentence can be proposed without a model call.

### Decision sequence

1. **Prepare the English input.** Split sentences and normalize whitespace, case and common contractions. Keep the original text for display. Recognize common questions with or without a final question mark.
2. **Search memory.** Prefer a matching verified pair, then try exact source records, aliases, supported phrase templates, pronoun rules and dictionary entries. A word such as “that” may require the user to choose a sense.
3. **Transfer a structure.** Match compatible English sentence shapes. Align eligible nouns, adjectives, pronouns or progressive verbs to Galo forms in the example. Some rules reuse observed inflections. Others project a recurring ending such as duu onto a known stem.
4. **Look for more evidence.** If no earlier method succeeds, retrieve related sentences. Try narrower grammar rules. With adequate vocabulary, ask the local language model for a candidate. Some unsupported clauses go directly to review.
5. **Offer a fallback.** When the internal result needs review, src/drafts.py can search possible word sequences. It can try verb-final order for a simple clause and retain up to 12 partial sequences per step. Bracketed words still need translation. The output can remain empty if too little vocabulary is known.

### How the pattern matcher ranks candidates

The model estimates P(next given previous) as (pair count + 0.1) divided by (previous count + 0.1 × vocabulary size). The small addition gives unseen transitions a nonzero score. The matcher combines the geometric mean of these probabilities with the supporting examples.

Some votes and form counts weight reviewed examples four times as heavily as unreviewed examples. With competing outputs, the leading score must reach 1.15 times the runner-up for the pattern matcher to accept it. A ranking weight describes competition among drafts. It cannot establish correctness.

## 7. Retrieval, generation and corrections

### Retrieval-augmented generation

The public app searches local data first. For harder requests, src/semantic.py asks Ollama to embed the English corpus in batches of 32. It normalizes the arrays, saves them on disk and compares the English query with each cached vector using cosine similarity.

| Stage | Current behavior |
|---|---|
| Candidate search | Request up to eight vector hits with similarity of at least 0.45. Add lexical matches from the engine’s rows. |
| Ranking | Combine word overlap, a 0.1 bonus on matching reviewed rows and 0.65 times the vector similarity where present. Keep up to five examples. |
| Generation | Send the input, vocabulary and examples to local Gemma 3 1B. Check the candidate against allowed words, vocabulary coverage, numbers, length and repetition. Reject a copied example. |
| Failure | Vector errors leave lexical search available. If generation fails, the engine can attempt a statistical draft. Surface checks do not guarantee correct meaning. |

### How feedback changes future requests

Open **Suggest a correction**, choose a segment and edit the full target sentence. Replace bracketed words first. A fluent speaker can check the verification box and save. An unchecked new pair waits for review. The Galo research interface has a Review tab for that queue.

A verified edit updates the current document’s identical segments and the next CSV export. On later requests it participates in exact lookup, lexical retrieval and eligible pattern counts. The vector index covers the base corpus. A correction does not automatically enter that index or trigger a neural weight update.

### Design implications

Both SQLite stores and language profile folders are local. The verification checkbox records a claim by the person using the app. There is no authenticated reviewer identity or full history of drafts and edits. For a shared editorial workflow, add reviewer accounts, source versions, timestamps and an approval log before relying on the database as an audit trail.

## 8. Feasibility of adding another language

**Decision.** Use the existing profile mechanism for a pilot. Budget separately for sentence generation. The effort depends on the available corpus, writing system, grammatical differences and access to fluent reviewers.

| Capability | Reuse today | Change needed |
|---|---|---|
| User interface and files | High | Add a folder. The selector, text input, PDF extraction and CSV download are shared. Test font and script display. |
| Dictionary and sentences | High | Supply two validated CSVs with consistent spelling, meanings, rights and source labels. |
| Review memory | High | The controller chooses a separate SQLite file. The research queue still targets Galo. A custom pending queue needs its own review route. |
| Sentence substitution | Conditional | Add consistent part-of-speech labels. Inflection, agreement and changing word boundaries can invalidate a simple replacement. |
| Grammar and generation | Custom work | Develop and test language-specific tokenization, morphology, word order, prompts and validation. |
| Retrieval and training | Custom work | Route the new corpus to an index, evaluate retrieval, and isolate model artifacts and held-out pairs by language. |

### Where the abstraction ends

The profile factory in src/languages.py currently selects between two engines. To add a third, implement translate(text) with the result contract in section 3 and change Profile.engine() to select it. Keep the profile’s own review store. Add tests proving that neither Galo vocabulary nor its suffix rules appear in the new output.

English input allows reuse of English query embeddings in principle. A new index must return the new profile’s sentence pairs. Before reusing local generation, change its Galo-specific prompt, target fields and output checks. The code does not currently read a grammar.json file.

### Cost and schedule drivers

A mapping pilot needs data preparation and human review. A full translator additionally needs paired material, error analysis, development, evaluation and ongoing maintenance. No measured throughput or staffing estimate supports a fixed delivery date. Record reviewer minutes per accepted sentence before estimating chapter-level costs.

## 9. A reproducible language pilot

This example uses artificial symbols to test software behavior. The symbols have no linguistic meaning. Use a separate folder and never replace the Galo dictionary to try a pilot.

### Create the profile

Run these commands from the project root in PowerShell. Choose an unused folder name. The final directory must contain both files directly.

~~~powershell
New-Item -ItemType Directory -Force data/languages
Copy-Item templates/language data/languages/Pilot -Recurse
~~~

Save these example rows in data/languages/Pilot/dictionary.csv as UTF-8. The required headers are english and target. The optional source field records provenance.

~~~csv
english,target,part_of_speech,source
cat,ka,noun,fixture
dog,du,noun,fixture
~~~

Use the following contents for data/languages/Pilot/sentences.csv.

~~~csv
english,target,source
I see the cat.,su ka ve.,fixture
~~~

### Check the behavior

| Test | Expected observation |
|---|---|
| Refresh and select Pilot | The selector lists Galo and Pilot. Use the new profile’s own review file. |
| Enter “I see the cat.” | The exact source match is “su ka ve.” |
| Enter “I see the dog.” | The engine proposes “su du ve.” and labels it as an example-based draft. |
| Remove the dog’s noun label | Translate again. The substitution is no longer eligible. |
| Switch to Galo | The Pilot result disappears. Its review file stays in the Pilot folder. |

The matcher requires at least three input words, equal sentence lengths, matching question punctuation and exactly one changed word. The old source word and its aligned target must each occur once. Both dictionary labels must match and be nonempty. Only one distinct draft may survive. For a real pilot, replace the sample records with authorized material and verify each test with a speaker.

## 10. Research and model lifecycle

The research interface has six work areas. Translate and Textbooks support experiments on individual sentences and documents. Dictionary inspects vocabulary. Review handles pending pairs. Corpus imports or examines examples. Model lab compares saved checkpoints.

### How a separate model is trained

| Stage | Data and output |
|---|---|
| Select references | The default run reads verified Galo records. The --weak option uses extracted dictionary sentences. The program requires ten distinct normalized pairs of up to 100 characters per side and independent training data after splitting. |
| Reserve evaluation data | Seed 42 shuffles pairs. Hold out approximately one tenth. Exclude entries sharing either corresponding side with a held-out pair. Expand both directions after splitting. |
| Train base.pt | Initialize a character encoder and decoder with gated recurrent units (GRUs). Pretrain on dictionary pairs for two epochs. |
| Train tuned.pt | Use supervised cross-entropy on the training sentences for ten epochs by default. |
| Train policy.pt | Optionally apply 24 REINFORCE updates. Save metrics.json with stage scores and split details. |

### What the reinforcement signal measures

For each of 12 sampled training items per update, generate one sampled output and one greedy output. Compare both with the reference via Python’s SequenceMatcher. Subtract the greedy reward from the sampled reward. For example, 0.75 minus 0.60 gives an advantage of +0.15.

The policy term favors a sampled sequence with a positive advantage. The objective also includes 0.25 times the supervised loss. This is an automatic character-level signal. The app does not collect preference rankings or preserve each rejected draft for training.

### Release boundary

The scripts train a separate PyTorch network from scratch. Gemma’s parameters stay unchanged. Model lab can inspect checkpoint behavior. Switching the public app to that model requires an explicit integration, validation and rollback plan. Keep the current engine available until independent reviewers approve a replacement.

## 11. Verification and quality risks

### Evidence from the current project

| Check | Observed result | What the result establishes |
|---|---|---|
| Software regression | 41 tests passed | Tested functions include matching, exports, UI actions, profile switching and isolation of test databases. |
| Environment | pip check and Ruff passed | Installed requirements are internally consistent. The configured code checks pass. |
| Contraction retrieval | 397 of 399 | Expanded variants recovered a stored target. This measures reuse of known material. |
| Held-out pattern test | 7 drafts from 736 eligible inputs | Four outputs matched a normalized reference. This evaluates PatternModel alone. It excludes the other public fallbacks. |

The pattern test examined 1,875 extracted entries and excluded unsupported sentence shapes. For each tested input, it removed the matching English key and corresponding stored target duplicates before predicting. The low number of drafts is a coverage warning. Four matches cannot establish textbook translation accuracy.

### Historical neural experiment

The saved data/models/experimental/metrics.json uses 847 unverified training pairs and 94 held-out pairs. These data predate the current corpus size. Scores below are average character similarities on a scale of zero to one.

| Training stage | English to Galo | Galo to English |
|---|---|---|
| Dictionary base | 0.2112 | 0.1851 |
| Supervised tuning | 0.3782 | 0.2401 |
| After policy updates | 0.3785 | 0.2300 |

The policy stage added 0.0003 in the forward direction and lost 0.0101 in reverse. These figures offer little evidence of an improvement in meaning. They must not be reported as percentages of correct translations.

### Proposed acceptance gate

Reserve unseen passages before development. Ask independent speakers to assess meaning, grammar, negation, names, numbers and classroom terminology. Record the share accepted unchanged, corrections per sentence, review time and unresolved rate. Investigate every meaning-changing error before publication.

## 12. Installation and handover

### Fresh public installation on Windows

Use Python 3.12 and PowerShell. Open the project root. Confirm that data/staging contains dictionary_candidates.csv, english_galo_index.csv and galo_english_entries.csv from the authorized private repository. The commands below assume the derived examples and phrasebook have not yet been created.

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-app.txt
.\.venv\Scripts\python.exe -m src.corpus
.\.venv\Scripts\python.exe prepare_data.py --phrases
~~~

If the three source files are missing, obtain an authorized copy of the original 2009 dictionary. In an empty staging area, run prepare_data.py --pdf dictionary.pdf with the virtual environment’s Python instead of the corpus command. Keep original pagination. Avoid regenerating edited files.

### Local model setup and launch

Install and start Ollama for semantic search and generation. The model pulls and initial phrasebook import need internet access. Start Translator.cmd uses the project environment and binds Streamlit to the local machine.

~~~powershell
ollama pull nomic-embed-text
ollama pull gemma3:1b
& ".\Start Translator.cmd"
~~~

Open the address printed by Streamlit. For a fixed port use the following alternative when port 8517 is available.

~~~powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8517
~~~

### Transfer an existing installation

Stop both apps. Back up the source tree, authorized staging files, data/reviews.sqlite, custom language folders and any research artifacts you need. Copy them to the destination with the same relative paths. Local corrections and most generated files are outside version control. Recreate the virtual environment and reinstall dependencies on the destination. Skip data regeneration for a populated copy.

Confirm “How are you?” returns “No aldure”. Check one existing approved pair if available. Test an upload, a CSV download and a profile switch with non-sensitive data. Keep the original installation until the reviewer confirms the handover.

## 13. Operations, risk and maintenance

### Research and development commands

The research requirements include the public packages. The full development requirements add pytest and Ruff. Run each command separately. A running Streamlit process occupies its terminal until stopped.

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\python.exe -m src.evaluate_patterns
.\.venv\Scripts\python.exe -m streamlit run research_app.py
~~~

For research without the development tools, install requirements-research.txt. To train, run the environment’s Python with -m src.train for approved data or -m src.train --weak for extracted examples. Back up data/models/approved or data/models/experimental first. With --steps 0 the script skips policy training. Check metrics.json before trusting an older policy.pt.

### Operational safeguards

| Symptom or risk | Response |
|---|---|
| Import error after an update | Stop the old Streamlit process. Restart using the project’s Python. Check a translation in the browser as well as server health. |
| Slow or missing model output | Run ollama list. Check the service at 127.0.0.1 on port 11434. First-time embedding builds a cache. Exact lookup still works offline. |
| Incorrect result keeps returning | Inspect verified rows, spelling and the active profile. Back up the database before editing. Use a disposable profile for demonstrations. |
| Sensitive documents | Restrict access to local files. The research cloud option sends text and related material outside the machine. Use only authorized inputs. |
| Larger corpus or more users | Measure memory per session, retrieval time, document latency and concurrent writes before scaling. The current vector search scans an array and SQLite is a local file. |

### Priorities for the next release

First build a speaker-reviewed test set. Next add a review queue for custom languages and record correction history. Then use recurring errors to select grammar or retrieval improvements. Run regression and linguistic checks against the previous release before changing the default engine.

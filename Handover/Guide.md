# English to Galo translator
> Project handover   /   Windows edition   /   20 December 2026
The translator helps a Galo speaker draft and review English educational material, including NCERT textbook passages. It runs on one computer. The main screen accepts English and produces Galo only.
## Start here
**On the configured computer**   Start Ollama, then double-click Start Translator.cmd. Keep the terminal open. If no browser opens, use the Local URL printed there. Stop the app with Ctrl+C in that terminal.
**On a new computer**   Extract the project ZIP into a writable folder. Follow pages 2 and 3 before using the launcher. The package contains source code and instructions. The recipient needs an authorized dictionary or authorized data files.
## What the team has built
**Translation**   Enter a word, sentence or paragraph. The app splits text into segments and returns one result per segment. An English PDF with selectable text or a UTF-8 text file can replace typed input. Longer results can be downloaded as bilingual CSV files.
**Retrieval and generation**   The app checks reviewed pairs, source sentences, phrase templates and dictionary entries first. For new text, it searches for related examples using word overlap and local Nomic vectors. It uses limited grammar patterns or asks Gemma 3 1B to draft from the retrieved evidence.
**Speaker review**   The app records corrections in a local database. Only confirmed corrections enter translation memory. An unresolved segment shows its number, missing words and any available dictionary matches.
## What the results mean
A source match can still contain extraction or spelling errors. Grammar and AI drafts need a fluent Galo speaker to check meaning, tense, names and word choice. No reliable textbook accuracy score is available. Keep the English original beside every draft.
> Setup  2     /     Data and launch  3     /     Acceptance checks  4     /     Research and transfer  5
---
# Set up a new Windows computer
> 01   /   Prepare the application
## 1. Extract the project
Right-click the ZIP, choose Extract All and open the folder containing app.py, prepare_data.py and Start Translator.cmd. Use a location you can write to, such as Documents. Extract the archive before running any commands.
Open PowerShell in that folder. In File Explorer, type powershell in the address bar and press Enter. Run each command on its own line. Stop if a command reports an error.
## 2. Install Python and create a clean environment
Use 64-bit Python 3.12 from https://www.python.org/downloads/windows/ and enable the option to add Python to PATH. Reopen PowerShell after installation. This project was tested with Python 3.12.10 on Windows.
    python --version
    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements-app.txt
The last command installs Streamlit, NumPy, pdfplumber and their dependencies. It can take several minutes. Calling the environment’s Python directly avoids PowerShell activation issues. Recreate .venv on each computer.
## 3. Install local AI support
Install Ollama from https://ollama.com/download/windows and start it. Open a new PowerShell window in the project folder if the command is unavailable.
    ollama pull nomic-embed-text
    ollama pull gemma3:1b
    ollama list
Check that both model names appear. Nomic searches by meaning. Gemma generates draft sentences. The main app uses the local service at 127.0.0.1 on port 11434 and needs no API key.
> Internet access is needed for downloads. Once installed, the main translator can run locally. Exact dictionary and phrase matches remain available if Ollama stops.
---
# Restore the data and launch
> 02   /   Choose one route for the dictionary
## Route A · Transfer authorized files
If the recipient may use the extracted material, copy the following files from the existing installation into the same relative locations under the new project folder. Create the data and staging folders if needed.
    data\staging\dictionary_candidates.csv
    data\staging\examples.csv
    data\staging\phrasebook.csv
The first file is required. The other two restore sentence and phrase coverage. To preserve extraction history, also copy galo_english_entries.csv and english_galo_index.csv into staging when authorized. Skip Route B.
## Route B · Rebuild from the dictionary PDF
Use an authorized copy of the 2009 Galo-English Dictionary with English-Galo Index with the original page layout. Place it beside app.py and name it dictionary.pdf. In a fresh project folder, run these commands in order.
    .\.venv\Scripts\python.exe prepare_data.py --pdf dictionary.pdf
    .\.venv\Scripts\python.exe prepare_data.py --phrases
The first command extracts dictionary entries and sentences. The second downloads the two Omniglot pages for educational use and builds the phrasebook. If only the web step fails, keep the dictionary files and retry the second command. Back up existing data before any rebuild.
## Check either route and start the app
    .\.venv\Scripts\python.exe prepare_data.py
    .\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
The reference installation reports 6,941 dictionary candidates, 957 examples and 99 phrasebook mappings. Source revisions can change these totals. An empty dictionary needs investigation.
Open the printed Local URL, usually http://127.0.0.1:8501. The port may change. For later sessions, double-click Start Translator.cmd instead of repeating setup.
---
# Check the installation
> 03   /   Acceptance checks for the receiving person
## Run these checks before accepting the handover
**1. Phrasebook**   Enter How are you? and click Translate to Galo. Expect No aldure. Open Sources and related examples to check the attribution. A missing phrasebook can change this result.
**2. Dictionary**   Enter water. The original index returns `isi, including the initial tone mark. Check the dictionary page shown under Sources.
**3. Paragraph**   Enter How are you? Thank you! Expect two separate lines, No aldure and Vkv ja. Download the bilingual CSV and check that both English segments are present.
**4. Retrieval**   Try I drink water. Look for related examples and the draft label. A grammar draft is a test of the workflow only. Confirm that both Ollama models appear in ollama list and check for retrieval warnings.
**5. File and review**   Upload a small UTF-8 file containing the paragraph above. Clear the upload before testing typed text again. For a single segment, open Suggest a correction. Leave the verification box clear unless a fluent speaker has confirmed the wording.
## Troubleshooting
**Python is unavailable**   Reopen PowerShell after installing Python. Check python --version and confirm that you are in the folder containing app.py. If .venv was copied, create a fresh project folder and repeat page 2.
**Missing dictionary or incomplete phrases**   Run prepare_data.py as shown on page 3. Check the three counts and restore only the missing resources. A scanned dictionary with different pagination may fail extraction.
**Slow or unavailable AI**   Start Ollama and check ollama list. The first vector search builds a local cache and may take longer. Unrecognized vocabulary may still require a speaker even with both models running.
**Blank PDF or stale page**   Use OCR for scanned pages or supply a UTF-8 text file. After a code update, stop the old server with Ctrl+C, start it again and refresh the browser using the newly printed URL.
---
# Research record and transfer checklist
> 04   /   For the next maintainer
## What was tested
The original dictionary extraction produced 5,605 source entries and 7,464 English index rows. Filtering produced 6,941 bilingual candidates. The live English index covers 957 extracted examples and 99 phrasebook mappings. These totals overlap and should not be added as unique translations.
The separate research interface includes a small bidirectional GRU model. It trained on dictionary items, then 847 unverified sentence pairs, with 94 held out. English-to-Galo character similarity rose from 0.2112 to 0.3782 after fine-tuning and to 0.3785 after 24 reinforcement-learning updates. Character similarity does not establish correct meaning. The main app uses retrieval and local Gemma. It does not run this GRU.
## Optional developer commands
Run these from the project folder after restoring the data. The full requirements include PyTorch and testing tools. The main translator only requires the lighter installation on page 2.
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe -m pytest -q
    .\.venv\Scripts\python.exe -m streamlit run research_app.py --server.address 127.0.0.1
The reference suite passed 22 software tests. Some tests expect the phrasebook. The research interface offers optional cloud access. Keep sensitive data local. See README.md for training commands and checkpoint limitations.
## Before changing computers
Stop both apps. Back up the original project. With permission, transfer data\reviews.sqlite separately to preserve corrections. Restore it before first launch and avoid overwriting newer reviews. Transfer experimental checkpoints under data\models only if authorized and needed. Rebuild vectors locally. Keep credentials, private textbooks and personal data out of the ZIP.
## Sources and permissions
Galo Welfare Society, 2009. Obtain permission before distributing extracted content. Simon Ager’s Omniglot credits Pakbi Lombi for phrases and Mark Post for number forms. Retain attribution and check https://omniglot.com/copyright.htm before broader use. The gated Galo Bible corpus was not imported. Adi Galo data is excluded.


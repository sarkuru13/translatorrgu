# English-to-Galo translator

We built a local app that helps fluent Galo speakers translate English educational material. It gives them a first draft to check, edit and reuse.

### What we built

Users can type a sentence, paste a paragraph or upload a searchable PDF or text file. The app displays the Galo result and the examples it used. For a document, users can download a spreadsheet with the English and Galo sentences side by side.

The app draws on **6,941 dictionary entries** and **1,977 sentence and phrase pairs** stored on the computer. These come from the Galo Welfare Society dictionary and Omniglot. Some examples still need speaker review.

### How a translation works

1. **Find a match.** The app splits the text into sentences. It checks verified corrections first, then looks for the same wording in saved examples.
2. **Build a draft.** For a new sentence, the app looks up words and compares similar sentence patterns. It uses how often Galo words appear together to rank possible drafts. A local AI model can also suggest wording using the retrieved examples.
3. **Review the result.** The app marks drafts and puts missing words in brackets. If it has too little information, it asks for a correction.
4. **Save the correction.** A fluent speaker edits the sentence and verifies it. The app updates the result and gives that wording priority the next time the sentence appears.

### Example from the app

| English input | Where are you going? |
|---|---|
| Pattern used | The app reused the question structure from “Where are you staying?” and found a form of “going” in other examples. |
| Generated Galo draft | &#96;yool &#96;laa &#96;induu &#96;ko? |

A fluent speaker still needs to confirm this draft before it appears in a textbook.

## Technology and design

The app keeps the screen, translation workflow and data storage separate. This lets developers change the interface or add a dictionary without rewriting the Galo translation rules.

### Tech stack

| Technology | What it does |
|---|---|
| Python 3.12 and Streamlit | Run the app and display the input, translation, examples and correction form in a browser. |
| CSV files and SQLite | Store word and sentence mappings in files and save corrections in a local database. |
| pdfplumber and pandas | Extract text from PDFs and organize tables in the research interface. |
| Nomic Embed Text and NumPy | Find English examples with similar meanings, even when the wording differs. |
| Ollama and Gemma 3 1B | Run the AI model locally and use retrieved examples to suggest a Galo sentence. |
| PyTorch | Train and compare experimental translation models in the separate research tools. |
| pytest, Ruff and Git | Test the software, check code quality and track project changes. |

### How corrections improve the app

Verified corrections become available immediately for lookup and pattern matching. They do not automatically retrain the AI model. Developers can run separate experiments with supervised training and reinforcement learning.

### Can we add another language?

**Yes, for basic translation.** A developer can copy the language template, add a dictionary and a file of paired sentences, then refresh the app. The new language gets its own selector entry and correction database.

This supports exact translations and simple word substitutions. More complex sentences need grammar rules and AI instructions suited to the new language.

### Current status

All **41 software tests** passed. The next step is to have fluent speakers check unfamiliar textbook passages for meaning, grammar and consistent terminology.

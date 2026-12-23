"""Translation use cases. Independent of Streamlit and browser state."""

from dataclasses import dataclass, field
from typing import Callable, Protocol

from .documents import bilingual_csv, segments
from .languages import Profile
from .preprocessing import split
from .reviews import correct


def public_row(row, page):
    """Translate legacy storage and engine field names at the UI boundary."""

    def neutral(item):
        if "target" in item:
            return item
        fields = item.copy()
        fields["target"] = fields.pop("galo")
        return fields

    return dict(neutral(row), page=page, examples=[neutral(hit) for hit in row["examples"]])


class Engine(Protocol):
    def translate(self, text: str) -> dict: ...


@dataclass
class TranslationController:
    profile: Profile
    _engine: Engine | None = field(default=None, init=False, repr=False)
    _revision: tuple = field(default=(), init=False)

    def result_key(self, text, file_id):
        return (self.profile.name, text, file_id, *self.profile.revision())

    def translate(self, text="", document=None, progress: Callable | None = None):
        if document:
            parts, blank = segments(*document)
        else:
            parts, blank = [(None, s) for s in split(text)], []
        if not parts:
            raise ValueError(
                "No readable text found. Scanned PDFs need OCR."
                if document
                else "Enter English text or select a document."
            )
        if self._engine is None or self._revision != self.profile.revision():
            self._engine = self.profile.engine()
            self._revision = self.profile.revision()
        output = []
        for i, (page, sentence) in enumerate(parts, 1):
            output.append(public_row(self._engine.translate(sentence), page))
            if progress and len(parts) > 1:
                progress(i / len(parts))
        return output, blank

    def save(self, english, target, verified):
        approved = correct(self.profile.database, english, target, verified)
        self._engine = None
        return approved

    def apply_correction(self, rows, selected, target, verified):
        """Keep the other document segments ready for review and export."""
        english = rows[selected]["english"]
        if not self.save(english, target, verified):
            return rows, "Saved for speaker review."
        updated = list(rows)
        # Re-read the selected pair through the engine so the displayed and
        # exported result agrees with the next translation.
        replacement = self.translate(english)[0][0]
        for index, row in enumerate(rows):
            if row["english"] == english:
                updated[index] = dict(replacement, page=row["page"])
        return updated, "Verified correction saved."

    def export(self, rows):
        return bilingual_csv(rows, self.profile.name)

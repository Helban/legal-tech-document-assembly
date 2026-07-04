"""Clause-driven Word document assembly.

The engine is deliberately not a pile of `document.add_paragraph(...)` calls.
A legal document is modelled as an ordered list of `Clause` objects; each
clause carries an optional `condition` predicate over the form answers. At
render time the engine keeps only the clauses whose condition holds, numbers
those (so dropping a clause renumbers the rest), fills merge fields from the
answers, and writes a formatted .docx. This is the HotDocs / document-assembly
pattern: the template is data, the form answers drive selection, python-docx is
just the writer.

Adding a new optional clause = appending one `Clause` to `NDA_TEMPLATE`. No
change to the render loop.
"""

from __future__ import annotations

import io
import logging
from collections.abc import Callable
from dataclasses import dataclass

from docx import Document
from docx.document import Document as DocxDocument
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

from app.models import NdaFormAnswers

logger = logging.getLogger(__name__)

# A predicate deciding whether a clause belongs in this particular document.
ClauseCondition = Callable[[NdaFormAnswers], bool]


@dataclass(frozen=True)
class Clause:
    """One numbered article of the agreement.

    `body_template` is filled with `str.format` against the merge context, so
    it may reference any key produced by `_build_merge_context`. `condition`
    of `None` means the clause is always present.
    """

    heading: str
    body_template: str
    condition: ClauseCondition | None = None

    def applies_to(self, answers: NdaFormAnswers) -> bool:
        return self.condition is None or self.condition(answers)


NDA_TEMPLATE: tuple[Clause, ...] = (
    Clause(
        heading="Recitals",
        body_template=(
            "This Non-Disclosure Agreement (the \"Agreement\") is entered into as of "
            "{effective_date} between {disclosing_party} (the \"Disclosing Party\") and "
            "{receiving_party} (the \"Receiving Party\"), for the purpose of {purpose}."
        ),
        condition=lambda answers: not answers.is_mutual,
    ),
    Clause(
        heading="Recitals",
        body_template=(
            "This Mutual Non-Disclosure Agreement (the \"Agreement\") is entered into as of "
            "{effective_date} between {disclosing_party} and {receiving_party} (each a "
            "\"Party\" and together the \"Parties\"), for the purpose of {purpose}. Each Party "
            "may disclose Confidential Information to the other and each is bound as a "
            "Receiving Party with respect to information it receives."
        ),
        condition=lambda answers: answers.is_mutual,
    ),
    Clause(
        heading="Definition of Confidential Information",
        body_template=(
            "\"Confidential Information\" means any non-public information disclosed by one "
            "party to the other, whether in written, oral, electronic, or visual form, that is "
            "designated as confidential or that a reasonable person would understand to be "
            "confidential given the nature of the information and the circumstances of "
            "disclosure."
        ),
    ),
    Clause(
        heading="Obligations of the Receiving Party",
        body_template=(
            "The Receiving Party shall use the Confidential Information solely for the purpose "
            "stated above, shall not disclose it to any third party without prior written "
            "consent, and shall protect it with at least the same degree of care it uses for "
            "its own confidential information and no less than reasonable care."
        ),
    ),
    Clause(
        heading="Permitted Disclosures",
        body_template=(
            "The Receiving Party may disclose Confidential Information to the extent required "
            "by law or court order, provided it gives the Disclosing Party prompt written "
            "notice and cooperates in any effort to limit the disclosure."
        ),
    ),
    Clause(
        heading="Term",
        body_template=(
            "This Agreement takes effect on {effective_date} and remains in force for "
            "{term_months} months, after which the confidentiality obligations survive for a "
            "further 24 months with respect to Confidential Information disclosed during the "
            "term."
        ),
    ),
    Clause(
        heading="Non-Solicitation",
        body_template=(
            "During the term of this Agreement and for 12 months thereafter, the Receiving "
            "Party shall not directly solicit for employment any employee of the Disclosing "
            "Party with whom it had contact in connection with the purpose stated above."
        ),
        condition=lambda answers: answers.include_non_solicitation,
    ),
    Clause(
        heading="Liquidated Damages",
        body_template=(
            "In the event of a proven material breach of the confidentiality obligations under "
            "this Agreement, the breaching party shall pay liquidated damages of "
            "EUR {penalty_amount}, without prejudice to any further remedy available at law for "
            "damage exceeding that amount."
        ),
        condition=lambda answers: answers.include_penalty,
    ),
    Clause(
        heading="Governing Law and Jurisdiction",
        body_template=(
            "This Agreement is governed by the laws applicable in {governing_city}, and the "
            "parties submit to the exclusive jurisdiction of the competent courts of "
            "{governing_city}."
        ),
    ),
)


def _build_merge_context(answers: NdaFormAnswers) -> dict[str, str]:
    """Turn typed answers into the string values referenced by clause templates.

    Formatting (date layout, thousands separator on the penalty amount) lives
    here so the clause text stays declarative.
    """
    penalty_display = (
        f"{answers.penalty_amount_eur:,.2f}" if answers.penalty_amount_eur is not None else ""
    )
    return {
        "disclosing_party": answers.disclosing_party,
        "receiving_party": answers.receiving_party,
        "effective_date": answers.effective_date.strftime("%d %B %Y"),
        "purpose": answers.purpose,
        "term_months": str(answers.term_months),
        "governing_city": answers.governing_city,
        "penalty_amount": penalty_display,
    }


def _render_clause_body(clause: Clause, merge_context: dict[str, str]) -> str:
    try:
        return clause.body_template.format(**merge_context)
    except KeyError as missing_field:
        # A template referencing a key the context doesn't provide is a bug in
        # the template, not bad user input — surface it loudly instead of
        # writing a half-filled clause.
        raise ValueError(
            f"Clause '{clause.heading}' references unknown merge field {missing_field}"
        ) from missing_field


def _add_signature_block(document: DocxDocument, answers: NdaFormAnswers) -> None:
    document.add_paragraph()
    signature_table = document.add_table(rows=1, cols=2)
    left_cell, right_cell = signature_table.rows[0].cells
    for party_cell, party_name in (
        (left_cell, answers.disclosing_party),
        (right_cell, answers.receiving_party),
    ):
        party_cell.paragraphs[0].add_run("_______________________________")
        name_line = party_cell.add_paragraph()
        name_line.add_run(party_name).bold = True
        party_cell.add_paragraph("Signature and date")


def assemble_nda(answers: NdaFormAnswers) -> DocxDocument:
    """Build the Word document for one set of NDA form answers.

    Only clauses whose condition holds are written, and they are numbered in
    the order they survive selection, so a one-way NDA without a penalty is a
    different, correctly renumbered document from a mutual NDA with one.
    """
    merge_context = _build_merge_context(answers)

    document = Document()
    title = document.add_heading(
        "Mutual Non-Disclosure Agreement" if answers.is_mutual else "Non-Disclosure Agreement",
        level=0,
    )
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    included_clauses = [clause for clause in NDA_TEMPLATE if clause.applies_to(answers)]
    logger.info(
        "Assembling NDA for %s: %d of %d clauses included",
        answers.receiving_party,
        len(included_clauses),
        len(NDA_TEMPLATE),
    )

    for article_number, clause in enumerate(included_clauses, start=1):
        heading = document.add_heading(f"Article {article_number}. {clause.heading}", level=1)
        for run in heading.runs:
            run.font.size = Pt(12)
        document.add_paragraph(_render_clause_body(clause, merge_context))

    _add_signature_block(document, answers)
    return document


def render_nda_docx(answers: NdaFormAnswers) -> bytes:
    """Assemble the NDA and serialize it to raw .docx bytes for HTTP delivery."""
    document = assemble_nda(answers)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()

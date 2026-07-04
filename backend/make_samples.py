"""Generate the committed sample documents.

Two scenarios show the same engine producing structurally different files:
a minimal one-way NDA and a full mutual NDA with penalty and non-solicitation.
Run: python make_samples.py
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

from app.document_builder import assemble_nda
from app.models import NdaFormAnswers

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "samples"

SCENARIOS: dict[str, NdaFormAnswers] = {
    "nda-one-way-minimal.docx": NdaFormAnswers(
        disclosing_party="Studio Legale Rossi S.r.l.",
        receiving_party="Bianchi Consulting Ltd",
        effective_date=date(2026, 7, 4),
        purpose="evaluating a potential commercial collaboration",
        term_months=12,
        governing_city="Milan",
    ),
    "nda-mutual-full.docx": NdaFormAnswers(
        disclosing_party="Verde Technologies S.p.A.",
        receiving_party="Aurora Labs GmbH",
        effective_date=date(2026, 7, 4),
        purpose="a joint product development assessment",
        term_months=36,
        governing_city="Rome",
        is_mutual=True,
        include_non_solicitation=True,
        include_penalty=True,
        penalty_amount_eur=Decimal("25000.00"),
    ),
}


def main() -> None:
    SAMPLES_DIR.mkdir(exist_ok=True)
    for filename, answers in SCENARIOS.items():
        assemble_nda(answers).save(SAMPLES_DIR / filename)
        print(f"wrote {filename}")


if __name__ == "__main__":
    main()

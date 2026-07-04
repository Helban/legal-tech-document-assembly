"""Form schema for the document-assembly demo.

One Pydantic model = one legal document type. The client's spec describes a
React app with "conditional forms": fields that appear or disappear based on
earlier answers, and answers that switch whole clauses on or off in the final
Word file. This model is the contract between that form and the document
engine.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field, model_validator


class NdaFormAnswers(BaseModel):
    """Answers collected by the conditional NDA form.

    The boolean flags (`is_mutual`, `include_penalty`,
    `include_non_solicitation`) are the switches the assembly engine reads to
    include or drop clauses. The remaining fields are merge values dropped into
    the clause text.
    """

    disclosing_party: str = Field(min_length=1, max_length=200)
    receiving_party: str = Field(min_length=1, max_length=200)
    effective_date: date
    purpose: str = Field(min_length=1, max_length=500)
    term_months: int = Field(ge=1, le=120)
    governing_city: str = Field(min_length=1, max_length=120)

    is_mutual: bool = False
    include_non_solicitation: bool = False

    include_penalty: bool = False
    penalty_amount_eur: Decimal | None = Field(default=None, ge=0, decimal_places=2)

    @model_validator(mode="after")
    def penalty_amount_required_when_enabled(self) -> NdaFormAnswers:
        """A penalty clause with no figure is a drafting bug, not a valid doc.

        Mirrors the front-end rule: the amount field only shows (and is only
        required) when the penalty toggle is on. Enforced server-side too so a
        malformed request can never produce a blank-amount penalty clause.
        """
        if self.include_penalty and self.penalty_amount_eur is None:
            raise ValueError("penalty_amount_eur is required when include_penalty is true")
        if not self.include_penalty and self.penalty_amount_eur is not None:
            raise ValueError("penalty_amount_eur must be omitted when include_penalty is false")
        return self

"""Tests for the clause-selection engine.

These assert the thing that makes the app legal-tech and not a form-mailer:
that answers switch clauses on and off and that the surviving clauses renumber
correctly.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.document_builder import assemble_nda
from app.models import NdaFormAnswers

_ARTICLE_HEADING = re.compile(r"^Article (\d+)\. (.+)$")


def _base_answers(**overrides: object) -> NdaFormAnswers:
    fields: dict[str, object] = {
        "disclosing_party": "Studio Legale Rossi S.r.l.",
        "receiving_party": "Bianchi Consulting Ltd",
        "effective_date": date(2026, 7, 4),
        "purpose": "evaluating a potential commercial collaboration",
        "term_months": 24,
        "governing_city": "Milan",
    }
    fields.update(overrides)
    return NdaFormAnswers(**fields)


def _paragraph_texts(answers: NdaFormAnswers) -> list[str]:
    return [paragraph.text for paragraph in assemble_nda(answers).paragraphs]


def _article_headings(answers: NdaFormAnswers) -> list[tuple[int, str]]:
    headings: list[tuple[int, str]] = []
    for text in _paragraph_texts(answers):
        matched = _ARTICLE_HEADING.match(text)
        if matched:
            headings.append((int(matched.group(1)), matched.group(2)))
    return headings


def test_one_way_agreement_drops_optional_clauses() -> None:
    headings = _article_headings(_base_answers())
    heading_titles = [title for _, title in headings]

    assert "Non-Solicitation" not in heading_titles
    assert "Liquidated Damages" not in heading_titles
    assert "Governing Law and Jurisdiction" in heading_titles


def test_mutual_flag_switches_the_recital() -> None:
    one_way = "\n".join(_paragraph_texts(_base_answers(is_mutual=False)))
    mutual = "\n".join(_paragraph_texts(_base_answers(is_mutual=True)))

    assert "Non-Disclosure Agreement" in one_way
    assert 'each a "Party"' not in one_way
    assert 'each a "Party"' in mutual


def test_penalty_clause_included_with_formatted_amount() -> None:
    answers = _base_answers(include_penalty=True, penalty_amount_eur=Decimal("1500"))
    body = "\n".join(_paragraph_texts(answers))

    assert "Liquidated Damages" in [title for _, title in _article_headings(answers)]
    assert "EUR 1,500.00" in body


def test_non_solicitation_toggle_adds_one_clause() -> None:
    without = _article_headings(_base_answers())
    with_clause = _article_headings(_base_answers(include_non_solicitation=True))

    assert len(with_clause) == len(without) + 1
    assert "Non-Solicitation" in [title for _, title in with_clause]


def test_articles_are_contiguously_renumbered_after_selection() -> None:
    # Turn every optional clause on: numbering must still run 1..N with no gap.
    answers = _base_answers(
        is_mutual=True,
        include_non_solicitation=True,
        include_penalty=True,
        penalty_amount_eur=Decimal("5000.50"),
    )
    numbers = [number for number, _ in _article_headings(answers)]

    assert numbers == list(range(1, len(numbers) + 1))


def test_merge_fields_are_filled_not_left_as_placeholders() -> None:
    body = "\n".join(_paragraph_texts(_base_answers()))

    assert "Studio Legale Rossi S.r.l." in body
    assert "Bianchi Consulting Ltd" in body
    assert "Milan" in body
    assert "{" not in body  # no unrendered {placeholder} leaked through


def test_penalty_enabled_without_amount_is_rejected() -> None:
    with pytest.raises(ValidationError):
        _base_answers(include_penalty=True)


def test_penalty_amount_without_flag_is_rejected() -> None:
    with pytest.raises(ValidationError):
        _base_answers(include_penalty=False, penalty_amount_eur=Decimal("100"))

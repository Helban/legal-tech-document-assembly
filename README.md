# Legal-Tech Document Assembly Demo

A small full-stack demo of the pattern behind most legal-tech tools: a
conditional form drives a document-assembly engine that produces a finished
Word file. A React interface collects answers, a FastAPI service assembles the
`.docx`, and the two halves talk over one REST endpoint.

The document type here is a Non-Disclosure Agreement, but the engine is generic:
a document is a list of clauses, each with an optional condition over the form
answers.

## Why the engine is clause-driven, not print statements

The naive way to generate a Word file is a long run of
`document.add_paragraph(...)` calls with `if` branches scattered through them.
That does not survive contact with a real legal document, where a single answer
("is this mutual?", "include a penalty?") can add, remove, or reword whole
articles and renumber everything after them.

Instead, a document is modelled as data:

```python
Clause(
    heading="Liquidated Damages",
    body_template="... liquidated damages of EUR {penalty_amount} ...",
    condition=lambda answers: answers.include_penalty,
)
```

At render time the engine keeps only the clauses whose condition holds, numbers
those in order (so dropping clause 6 renumbers 7 and 8), fills merge fields from
the typed answers, and writes the `.docx`. Adding a new optional clause is one
entry in the template list, with no change to the render loop. This is the
document-assembly (HotDocs-style) approach, and it is where a form-to-Word tool
either scales or turns into unmaintainable branching.

See [`backend/app/document_builder.py`](backend/app/document_builder.py).

## Architecture

```
React (Vite)  ──POST /api/documents/nda──▶  FastAPI  ──▶  python-docx  ──▶  .docx
conditional form         JSON answers        validation      clause engine     download
```

- Front-end and back-end are separate services (the split in the spec), wired
  in dev by a Vite proxy so the browser calls same-origin `/api` paths.
- Pydantic validates the answers server-side, including the cross-field rule
  that a penalty clause must carry an amount, mirrored by the form only showing
  the amount field when the penalty toggle is on.

## Run it

Backend:

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload            # http://localhost:8000
```

Front-end (separate terminal):

```bash
cd frontend
npm install
npm run dev                              # http://localhost:5173
```

Open the form, toggle the clauses, submit, and the generated Word file
downloads.

## Sample output

[`samples/`](samples/) holds two files the engine produced from the same code:

- `nda-one-way-minimal.docx` — a one-way NDA, optional clauses off.
- `nda-mutual-full.docx` — mutual, with non-solicitation and a EUR 25,000
  liquidated-damages clause. Note the different recital and the renumbered
  articles.

Regenerate them with `python make_samples.py` from `backend/`.

## Tests

```bash
cd backend
PYTHONPATH=. pytest
```

The suite covers what makes this legal-tech rather than a form mailer: that
answers switch clauses on and off, that surviving articles renumber contiguously,
that merge fields are filled with no `{placeholder}` leaking through, and that
the API returns a real, reopenable `.docx`.

## Where auth and deployment plug in

- **Supabase auth**: the generate route takes a `Depends` that verifies the
  Supabase JWT (the project's JWKS) and rejects unauthenticated calls. It is a
  boundary in front of the engine, not a change to it, so it is deliberately
  left out of this open demo.
- **Deploy**: the FastAPI service runs on Railway (or any container host) and
  the built React app on Vercel or the same host behind `/`. The only
  environment-specific value is the allowed CORS origin.

## Scope

This is a focused demo of the form-to-document core, one document type, no
persistence. The engine and the API contract are the parts meant to generalise
to a full clause library and multiple templates.

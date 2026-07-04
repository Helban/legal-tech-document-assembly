"""REST API for the document-assembly demo.

Separate front-end / back-end, exactly the architecture in the spec: the React
app owns the conditional form and posts answers here as JSON; this service
validates them, assembles the Word file, and streams it back. Supabase auth
plugs in as a dependency on the write route (see README) without touching the
assembly engine.
"""

from __future__ import annotations

import logging
import re
from urllib.parse import quote

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from app.document_builder import render_nda_docx
from app.models import NdaFormAnswers

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger(__name__)

DOCX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

# The React dev server (Vite) and a couple of common preview ports. In
# production this comes from an env var, never a wildcard on a credentialed API.
ALLOWED_ORIGINS = ("http://localhost:5173", "http://127.0.0.1:5173")

app = FastAPI(title="Legal-Tech Document Assembly API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(ALLOWED_ORIGINS),
    allow_methods=("GET", "POST"),
    allow_headers=("Content-Type", "Authorization"),
)


def _download_filename(receiving_party: str) -> str:
    """Slugify the counterparty name into a safe .docx filename."""
    slug = re.sub(r"[^A-Za-z0-9]+", "-", receiving_party).strip("-").lower()
    return f"nda-{slug or 'agreement'}.docx"


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/documents/nda")
def generate_nda(answers: NdaFormAnswers) -> Response:
    """Validate the form answers and return the assembled NDA as a .docx download."""
    docx_bytes = render_nda_docx(answers)
    filename = _download_filename(answers.receiving_party)
    logger.info("Generated %s (%d bytes)", filename, len(docx_bytes))
    return Response(
        content=docx_bytes,
        media_type=DOCX_MEDIA_TYPE,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )

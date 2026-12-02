"""Numbered document context and the sources an answer cites (RF-47)."""

import re
from dataclasses import dataclass

from app.services.rag_knowledge_service import RetrievedChunk

# "[1]" or "[1, 3]", but not the label of a Markdown link such as "[1](https://...)".
CITATION = re.compile(r"\[(\d{1,2}(?:\s*,\s*\d{1,2})*)\](?!\()")

CITATION_RULES = (
    "Cada fragmento de los documentos tiene un número entre corchetes. Después "
    "de cada dato que tomes de un fragmento, escribe su número, por ejemplo [1] "
    "o [1, 2]. La imagen adjunta y el contexto de la página también son "
    "evidencia válida: úsalos para responder, pero no les pongas número. Solo si "
    "ni los documentos, ni la imagen, ni el contexto de la página contienen la "
    "respuesta, dilo claramente y no escribas números de fuente."
)


@dataclass(frozen=True, slots=True)
class QuerySource:
    reference: int
    document: str
    page: int | None


def numbered_context(chunks: list[RetrievedChunk]) -> str:
    blocks = []
    for reference, chunk in enumerate(chunks, start=1):
        label = f"[{reference}] Documento: {chunk.document_name or 'sin nombre'}"
        if chunk.page_number is not None:
            label += f", página {chunk.page_number}"
        blocks.append(f"{label}\n{chunk.content}")
    return "\n\n".join(blocks)


def cited_sources(answer: str, chunks: list[RetrievedChunk]) -> list[QuerySource]:
    """Return the fragments the answer cites, ignoring numbers that do not exist."""
    references: set[int] = set()
    for match in CITATION.finditer(answer):
        for number in match.group(1).split(","):
            reference = int(number)
            if 1 <= reference <= len(chunks):
                references.add(reference)
    return [
        QuerySource(
            reference=reference,
            document=chunks[reference - 1].document_name or "Documento sin nombre",
            page=chunks[reference - 1].page_number,
        )
        for reference in sorted(references)
    ]


def strip_citations(text: str) -> str:
    """Remove citation numbers, which only make sense for the current answer."""
    return re.sub(r"[ \t]*" + CITATION.pattern, "", text).strip()

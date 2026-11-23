import pytest

from app.chunkers.paragraph import ParagraphChunker
from app.schemas.ingestion import Page


def test_single_short_paragraph_returns_one_chunk():
    pages = [Page(text="Un parrafo corto.", file_name="doc.pdf", page_number=1)]

    chunks = ParagraphChunker().split(pages)

    assert len(chunks) == 1
    assert chunks[0].text == "Un parrafo corto."
    assert chunks[0].position == 0


def test_long_paragraphs_split_with_real_overlap():
    tokens = [f"tok{i:04d}" for i in range(60)]
    paragraphs = [" ".join(tokens[i * 10 : (i + 1) * 10]) for i in range(6)]
    pages = [Page(text="\n\n".join(paragraphs), file_name="doc.pdf", page_number=1)]
    chunker = ParagraphChunker(chunk_size=60, overlap=20)

    chunks = chunker.split(pages)

    assert len(chunks) > 1
    for previous, current in zip(chunks, chunks[1:]):
        previous_tokens = previous.text.split()
        current_tokens = current.text.split()
        shared = set(previous_tokens) & set(current_tokens)
        assert shared, "chunks consecutivos deben compartir tokens de solape"
        assert previous_tokens[-1] in current_tokens


def test_metadata_copied_from_source_page():
    pages = [
        Page(text="Texto.", file_name="reglamento.docx", page_number=None, section="Horarios"),
    ]

    chunks = ParagraphChunker().split(pages)

    assert chunks[0].file_name == "reglamento.docx"
    assert chunks[0].page_number is None
    assert chunks[0].section == "Horarios"


def test_position_is_sequential_across_pages():
    pages = [
        Page(text="Pagina uno.", file_name="doc.pdf", page_number=1),
        Page(text="Pagina dos.", file_name="doc.pdf", page_number=2),
    ]

    chunks = ParagraphChunker().split(pages)

    assert [c.position for c in chunks] == list(range(len(chunks)))


def test_paragraph_longer_than_chunk_size_splits_by_words_without_cutting_them():
    long_paragraph = " ".join(f"palabra{i}" for i in range(100))
    pages = [Page(text=long_paragraph, file_name="doc.pdf", page_number=1)]
    chunker = ParagraphChunker(chunk_size=50, overlap=10)

    chunks = chunker.split(pages)

    assert len(chunks) > 1
    reconstructed_words = " ".join(c.text for c in chunks).split()
    for word in long_paragraph.split():
        assert word in reconstructed_words
    for chunk in chunks:
        for word in chunk.text.split():
            assert word in long_paragraph


def test_constructor_rejects_invalid_overlap():
    with pytest.raises(ValueError):
        ParagraphChunker(chunk_size=100, overlap=100)

    with pytest.raises(ValueError):
        ParagraphChunker(chunk_size=100, overlap=-1)

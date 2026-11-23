from app.core.interfaces.chunker import Chunker
from app.schemas.ingestion import Chunk, Page


class ParagraphChunker(Chunker):
    def __init__(self, chunk_size: int = 800, overlap: int = 100) -> None:
        if overlap < 0 or overlap >= chunk_size:
            raise ValueError("overlap must be >= 0 and < chunk_size")
        self.chunk_size = chunk_size
        self.overlap = overlap

    def split(self, pages: list[Page]) -> list[Chunk]:
        chunks: list[Chunk] = []
        position = 0
        for page in pages:
            paragraphs = [p.strip() for p in page.text.split("\n\n") if p.strip()]
            for text in self._pack_paragraphs(paragraphs):
                chunks.append(
                    Chunk(
                        text=text,
                        file_name=page.file_name,
                        page_number=page.page_number,
                        section=page.section,
                        position=position,
                    )
                )
                position += 1
        return chunks

    def _pack_paragraphs(self, paragraphs: list[str]) -> list[str]:
        pieces: list[str] = []
        for paragraph in paragraphs:
            pieces.extend(self._split_long(paragraph))

        packed: list[str] = []
        current = ""
        for piece in pieces:
            candidate = f"{current}\n\n{piece}" if current else piece
            if not current or len(candidate) <= self.chunk_size:
                current = candidate
            else:
                packed.append(current)
                carry = self._carry(current)
                current = f"{carry}\n\n{piece}" if carry else piece
        if current:
            packed.append(current)
        return packed

    def _carry(self, text: str) -> str:
        if not self.overlap:
            return ""
        words = text.split()
        carried: list[str] = []
        length = 0
        for word in reversed(words):
            added = len(word) + (1 if carried else 0)
            if length + added > self.overlap:
                break
            carried.insert(0, word)
            length += added
        return " ".join(carried)

    def _split_long(self, paragraph: str) -> list[str]:
        if len(paragraph) <= self.chunk_size:
            return [paragraph]

        words = paragraph.split(" ")
        pieces: list[str] = []
        current = ""
        for word in words:
            candidate = f"{current} {word}" if current else word
            if not current or len(candidate) <= self.chunk_size:
                current = candidate
            else:
                pieces.append(current)
                current = word
        if current:
            pieces.append(current)
        return pieces

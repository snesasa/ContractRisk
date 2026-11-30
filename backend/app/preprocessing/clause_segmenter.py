import re
from dataclasses import dataclass
from typing import List, Optional
from backend.app.ingestion.pdf_extractor import PageText


@dataclass
class SegmentedClause:
    clause_number: Optional[str]
    section_title: Optional[str]
    page_number: int
    clause_text: str
    start_offset: int
    end_offset: int


# Patterns that signal the start of a new legal clause or section
SECTION_HEADING_RE = re.compile(
    r"^(?:ARTICLE|SECTION|CLAUSE)\s+([IVXLC\d]+(?:\.\d+)*)\s*[:.\-–—]?\s*(.*)$",
    re.IGNORECASE,
)

NUMBERED_CLAUSE_RE = re.compile(
    r"^(\d+(?:\.\d+){0,3})\s*[.)]?\s+(.+)$"
)

LETTERED_SUBCLAUSE_RE = re.compile(
    r"^(\([a-zA-Z0-9]{1,3}\)|[a-zA-Z]\))\s+(.+)$"
)

ALL_CAPS_HEADING_RE = re.compile(r"^[A-Z][A-Z0-9\s,&/\-]{3,60}$")

PAGE_ARTIFACT_RE = re.compile(
    r"^(?:page\s+\d+(?:\s+of\s+\d+)?|\-\s*\d+\s*\-|\d+)$",
    re.IGNORECASE,
)


def _clean_line(line: str) -> str:
    return re.sub(r"[ \t]+", " ", line).strip()


def _is_heading_only(line: str) -> bool:
    if SECTION_HEADING_RE.match(line) and len(line.split()) <= 10:
        return True
    if ALL_CAPS_HEADING_RE.match(line) and not line.endswith("."):
        return True
    return False


def segment_pages_into_clauses(
    pages: List[PageText],
    min_clause_chars: int = 25,
    max_clause_chars: int = 2200,
) -> List[SegmentedClause]:
    """
    Segment extracted PDF pages into individual legal clauses using numbered patterns,
    section headings, paragraph boundaries, and sentence boundaries for oversized blocks.
    Preserves original clause text, page number, section context, and character offsets.
    """
    clauses: List[SegmentedClause] = []
    global_offset = 0
    current_section_title: Optional[str] = None

    for page in pages:
        page_text = page.text or ""
        raw_blocks = re.split(r"\n\s*\n", page_text)

        buffer_lines: List[str] = []
        buffer_clause_num: Optional[str] = None
        buffer_section_title: Optional[str] = current_section_title

        def flush_buffer():
            nonlocal global_offset, buffer_lines, buffer_clause_num, buffer_section_title
            if not buffer_lines:
                return
            combined = re.sub(r"\s+", " ", " ".join(buffer_lines)).strip()
            buffer_lines = []
            if len(combined) < min_clause_chars or PAGE_ARTIFACT_RE.match(combined):
                return

            # Split oversized monolithic blocks at sentence boundaries
            if len(combined) > max_clause_chars:
                sentences = re.split(r"(?<=[.;])\s+(?=[A-Z(])", combined)
                chunk = ""
                sub_idx = 1
                for sent in sentences:
                    if chunk and len(chunk) + len(sent) + 1 > max_clause_chars:
                        start = global_offset
                        end = start + len(chunk)
                        num = f"{buffer_clause_num}.{sub_idx}" if buffer_clause_num else None
                        clauses.append(SegmentedClause(
                            clause_number=num,
                            section_title=buffer_section_title,
                            page_number=page.page_number,
                            clause_text=chunk,
                            start_offset=start,
                            end_offset=end,
                        ))
                        global_offset = end + 1
                        sub_idx += 1
                        chunk = sent
                    else:
                        chunk = f"{chunk} {sent}".strip() if chunk else sent
                if chunk and len(chunk) >= min_clause_chars:
                    start = global_offset
                    end = start + len(chunk)
                    num = f"{buffer_clause_num}.{sub_idx}" if buffer_clause_num and sub_idx > 1 else buffer_clause_num
                    clauses.append(SegmentedClause(
                        clause_number=num,
                        section_title=buffer_section_title,
                        page_number=page.page_number,
                        clause_text=chunk,
                        start_offset=start,
                        end_offset=end,
                    ))
                    global_offset = end + 1
            else:
                start = global_offset
                end = start + len(combined)
                clauses.append(SegmentedClause(
                    clause_number=buffer_clause_num,
                    section_title=buffer_section_title,
                    page_number=page.page_number,
                    clause_text=combined,
                    start_offset=start,
                    end_offset=end,
                ))
                global_offset = end + 1

            buffer_clause_num = None

        for block in raw_blocks:
            lines = [_clean_line(ln) for ln in block.splitlines() if _clean_line(ln)]
            if not lines:
                continue

            for line in lines:
                if PAGE_ARTIFACT_RE.match(line):
                    continue

                sec_match = SECTION_HEADING_RE.match(line)
                num_match = NUMBERED_CLAUSE_RE.match(line)
                sub_match = LETTERED_SUBCLAUSE_RE.match(line)

                if _is_heading_only(line):
                    flush_buffer()
                    current_section_title = line
                    buffer_section_title = current_section_title
                    if sec_match:
                        buffer_clause_num = sec_match.group(1)
                    continue

                if sec_match:
                    flush_buffer()
                    buffer_clause_num = sec_match.group(1)
                    rest = sec_match.group(2).strip()
                    if rest:
                        current_section_title = rest[:120]
                        buffer_section_title = current_section_title
                        buffer_lines.append(line)
                    continue

                if num_match:
                    flush_buffer()
                    buffer_clause_num = num_match.group(1)
                    buffer_section_title = current_section_title
                    buffer_lines.append(line)
                    continue

                if sub_match and buffer_lines and len(" ".join(buffer_lines)) > 80:
                    parent_num = buffer_clause_num or ""
                    flush_buffer()
                    buffer_clause_num = f"{parent_num}{sub_match.group(1)}".strip()
                    buffer_section_title = current_section_title
                    buffer_lines.append(line)
                    continue

                buffer_lines.append(line)

            # Flush at paragraph boundary if it already looks like a complete clause
            if buffer_lines and " ".join(buffer_lines).rstrip().endswith((".", ";", ":")):
                if len(" ".join(buffer_lines)) >= min_clause_chars:
                    flush_buffer()

        flush_buffer()

    return clauses

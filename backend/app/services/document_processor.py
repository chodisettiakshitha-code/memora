import re
from pathlib import Path
from typing import Dict, List, Tuple

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

from docx import Document as DocxDocument
from pptx import Presentation


HEADING_PATTERNS = [
    re.compile(r"^(chapter|unit|module|section|part|lecture|week)\s+[\divx]+[:.\-\s]+(.+)$", re.IGNORECASE),
    re.compile(r"^#{1,4}\s+(.+)$"),
    re.compile(r"^(\d+(?:\.\d+){0,2})[.)\s]+([A-Z][A-Za-z0-9 ,:\-()/&]{3,90})$"),
    re.compile(r"^([A-Z][A-Z0-9 ,:\-/&]{4,75})$"),
]


def _clean_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_text_from_file(file_path: str, file_type: str) -> Tuple[str, List[Dict]]:
    """
    Extract raw text and structural blocks (headings + body) from PDF, PPTX/PPT, DOCX, or TXT.
    Returns (raw_text, raw_blocks) where raw_blocks is a list of {heading, level, content, page_or_slide}.
    """
    ext = file_type.lower().lstrip(".")
    path = Path(file_path)

    if ext == "pdf":
        return _extract_pdf(path)
    if ext in ("pptx", "ppt"):
        return _extract_pptx(path)
    if ext in ("docx", "doc"):
        return _extract_docx(path)
    if ext in ("txt", "md", "notes"):
        raw = path.read_text(encoding="utf-8", errors="replace")
        return _clean_text(raw), _segment_plain_text(raw)

    raise ValueError(f"Unsupported file format: .{ext}")


def _extract_pdf(path: Path) -> Tuple[str, List[Dict]]:
    if fitz is None:
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        pages_text = [page.extract_text() or "" for page in reader.pages]
        raw_text = _clean_text("\n\n".join(pages_text))
        if not raw_text:
            return "", []
        return raw_text, _segment_plain_text(raw_text)

    doc = fitz.open(str(path))
    pages_text = []
    blocks: List[Dict] = []

    # Collect font sizes to detect headings heuristically
    font_sizes = []
    page_spans = []
    for page_idx, page in enumerate(doc, start=1):
        page_dict = page.get_text("dict")
        page_plain = page.get_text("text") or ""
        pages_text.append(page_plain)
        for block in page_dict.get("blocks", []):
            if block.get("type") != 0:
                continue
            for line in block.get("lines", []):
                line_text = "".join(span.get("text", "") for span in line.get("spans", [])).strip()
                if not line_text:
                    continue
                max_size = max((span.get("size", 11.0) for span in line.get("spans", [])), default=11.0)
                is_bold = any("bold" in (span.get("font", "").lower()) for span in line.get("spans", []))
                font_sizes.append(max_size)
                page_spans.append((page_idx, line_text, max_size, is_bold))

    doc.close()
    raw_text = _clean_text("\n\n".join(pages_text))
    if not raw_text:
        return "", []

    median_size = sorted(font_sizes)[len(font_sizes) // 2] if font_sizes else 11.0
    heading_threshold = median_size * 1.15

    current_heading = None
    current_lines: List[str] = []
    current_page = 1

    for page_idx, line_text, size, is_bold in page_spans:
        looks_like_heading = (
            (size >= heading_threshold and len(line_text) <= 110)
            or (is_bold and len(line_text) <= 85 and not line_text.endswith("."))
            or _matches_heading_regex(line_text) is not None
        )
        if looks_like_heading and len(line_text.split()) <= 14:
            if current_heading or current_lines:
                blocks.append({
                    "heading": current_heading or f"Section (Page {current_page})",
                    "level": 1,
                    "content": _clean_text("\n".join(current_lines)),
                    "source": f"Page {current_page}",
                })
            current_heading = line_text.lstrip("# ").strip()
            current_lines = []
            current_page = page_idx
        else:
            current_lines.append(line_text)

    if current_heading or current_lines:
        blocks.append({
            "heading": current_heading or f"Section (Page {current_page})",
            "level": 1,
            "content": _clean_text("\n".join(current_lines)),
            "source": f"Page {current_page}",
        })

    if len(blocks) <= 1:
        return raw_text, _segment_plain_text(raw_text)
    return raw_text, [b for b in blocks if b["content"] or b["heading"]]


def _extract_pptx(path: Path) -> Tuple[str, List[Dict]]:
    prs = Presentation(str(path))
    all_text = []
    blocks: List[Dict] = []

    for idx, slide in enumerate(prs.slides, start=1):
        title_text = ""
        body_lines = []
        if slide.shapes.title and slide.shapes.title.text:
            title_text = slide.shapes.title.text.strip()

        for shape in slide.shapes:
            if not shape.has_text_frame:
                continue
            txt = shape.text_frame.text.strip()
            if not txt or txt == title_text:
                continue
            body_lines.append(txt)

        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                body_lines.append(f"Speaker Notes: {notes}")

        slide_heading = title_text or f"Slide {idx}"
        slide_content = _clean_text("\n".join(body_lines))
        if slide_heading or slide_content:
            all_text.append(f"## {slide_heading}\n{slide_content}")
            blocks.append({
                "heading": slide_heading,
                "level": 1,
                "content": slide_content,
                "source": f"Slide {idx}",
            })

    return _clean_text("\n\n".join(all_text)), blocks


def _extract_docx(path: Path) -> Tuple[str, List[Dict]]:
    doc = DocxDocument(str(path))
    all_lines = []
    blocks: List[Dict] = []

    current_heading = None
    current_lines: List[str] = []
    current_level = 1

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        all_lines.append(text)
        style_name = (para.style.name or "").lower() if para.style else ""
        is_heading = "heading" in style_name or "title" in style_name or _matches_heading_regex(text) is not None

        if is_heading and len(text) <= 130:
            if current_heading or current_lines:
                blocks.append({
                    "heading": current_heading or "Introduction",
                    "level": current_level,
                    "content": _clean_text("\n".join(current_lines)),
                    "source": "Document Section",
                })
            current_heading = text.lstrip("# ").strip()
            current_level = 2 if "2" in style_name or "3" in style_name else 1
            current_lines = []
        else:
            current_lines.append(text)

    # Also extract tables if present
    for table in doc.tables:
        for row in table.rows:
            row_txt = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
            if row_txt:
                all_lines.append(row_txt)
                current_lines.append(row_txt)

    if current_heading or current_lines:
        blocks.append({
            "heading": current_heading or "Document Content",
            "level": current_level,
            "content": _clean_text("\n".join(current_lines)),
            "source": "Document Section",
        })

    raw_text = _clean_text("\n\n".join(all_lines))
    if len(blocks) <= 1:
        return raw_text, _segment_plain_text(raw_text)
    return raw_text, blocks


def _matches_heading_regex(line: str) -> str | None:
    stripped = line.strip()
    if len(stripped) < 3 or len(stripped) > 120:
        return None
    if stripped.endswith((".", "?", "!", ";", ",")):
        return None
    for pat in HEADING_PATTERNS:
        m = pat.match(stripped)
        if m:
            return m.group(m.lastindex or 1).strip()
    return None


def _segment_plain_text(raw_text: str) -> List[Dict]:
    cleaned = _clean_text(raw_text)
    if not cleaned:
        return []

    lines = cleaned.split("\n")
    blocks: List[Dict] = []
    current_heading = None
    current_lines: List[str] = []

    for line in lines:
        s = line.strip()
        if not s:
            if current_lines and current_lines[-1] != "":
                current_lines.append("")
            continue
        matched = _matches_heading_regex(s)
        if matched and len(s.split()) <= 14:
            if current_heading or any(x.strip() for x in current_lines):
                blocks.append({
                    "heading": current_heading or "Overview",
                    "level": 1,
                    "content": _clean_text("\n".join(current_lines)),
                    "source": "Text Section",
                })
            current_heading = s.lstrip("# ").strip()
            current_lines = []
        else:
            current_lines.append(s)

    if current_heading or any(x.strip() for x in current_lines):
        blocks.append({
            "heading": current_heading or "Study Notes",
            "level": 1,
            "content": _clean_text("\n".join(current_lines)),
            "source": "Text Section",
        })

    # If still only 1 huge block, chunk by paragraphs into coherent topic segments
    if len(blocks) == 1 and len(blocks[0]["content"]) > 900:
        paragraphs = [p.strip() for p in blocks[0]["content"].split("\n\n") if p.strip()]
        chunked: List[Dict] = []
        for idx in range(0, len(paragraphs), 2):
            group = "\n\n".join(paragraphs[idx: idx + 2])
            first_sent = re.split(r"[.!?:\n]", group, maxsplit=1)[0].strip()
            heading = first_sent[:70] if 5 <= len(first_sent) <= 75 else f"Topic Segment {idx // 2 + 1}"
            chunked.append({
                "heading": heading,
                "level": 1,
                "content": group,
                "source": f"Segment {idx // 2 + 1}",
            })
        return chunked

    return blocks


def identify_topics_and_subtopics(raw_text: str, raw_blocks: List[Dict]) -> List[Dict]:
    """
    Transform raw extracted blocks into structured candidate topics with subtopics,
    descriptions, and source excerpts for student confirmation.
    """
    if not raw_blocks and raw_text:
        raw_blocks = _segment_plain_text(raw_text)

    topics: List[Dict] = []
    seen_titles = set()

    for block in raw_blocks:
        heading = (block.get("heading") or "").strip()
        content = (block.get("content") or "").strip()
        if not heading and not content:
            continue

        # Merge tiny consecutive blocks if content is too sparse
        if len(content) < 40 and topics:
            prev = topics[-1]
            if heading and heading not in prev["subtopics"] and len(prev["subtopics"]) < 8:
                prev["subtopics"].append(heading)
            if content:
                prev["source_excerpt"] = _clean_text(prev["source_excerpt"] + "\n" + content)
            continue

        clean_title = re.sub(r"^(chapter|unit|module|section|part)\s+[\divx]+[:.\-\s]*", "", heading, flags=re.IGNORECASE).strip()
        if not clean_title:
            clean_title = heading or f"Topic {len(topics) + 1}"

        # Deduplicate title
        base_title = clean_title[:120]
        title = base_title
        suffix = 2
        while title.lower() in seen_titles:
            title = f"{base_title} ({suffix})"
            suffix += 1
        seen_titles.add(title.lower())

        # Extract subtopics from bullet points, numbered items, or key sentences
        subtopics = _extract_subtopics(content)

        # Build concise description from first 1-2 sentences
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", content) if len(s.strip()) > 15]
        description = " ".join(sentences[:2])[:320] if sentences else content[:280]
        if not description:
            description = f"Section extracted from {block.get('source', 'uploaded material')}: {title}."

        topics.append({
            "temp_id": f"topic_{len(topics) + 1}",
            "name": title,
            "chapter_or_source": heading if heading != title else block.get("source", "Document"),
            "description": description,
            "subtopics": subtopics[:6],
            "source_excerpt": content[:4000] if content else title,
            "word_count": len((content or title).split()),
        })

    # Ensure at least one topic if text was non-empty
    if not topics and raw_text.strip():
        first_line = raw_text.strip().splitlines()[0][:80]
        topics.append({
            "temp_id": "topic_1",
            "name": first_line or "Uploaded Study Material",
            "chapter_or_source": "Full Document",
            "description": raw_text[:280],
            "subtopics": _extract_subtopics(raw_text)[:6],
            "source_excerpt": raw_text[:4000],
            "word_count": len(raw_text.split()),
        })

    return topics


def _extract_subtopics(content: str) -> List[str]:
    subtopics: List[str] = []
    for line in content.splitlines():
        s = line.strip()
        if not s:
            continue
        # Bullet or numbered sub-item
        bullet_match = re.match(r"^(?:[-*•▪◦]|\d+[.)]|[a-zA-Z][.)])\s+(.+)$", s)
        if bullet_match:
            item = bullet_match.group(1).strip()
            # Keep short phrase / title part before colon
            if ":" in item and len(item.split(":", 1)[0]) <= 65:
                item = item.split(":", 1)[0].strip()
            if 3 <= len(item) <= 95 and item not in subtopics:
                subtopics.append(item)
        elif ":" in s and len(s.split(":", 1)[0]) <= 55 and not s.lower().startswith(("http", "note:", "speaker notes:")):
            prefix = s.split(":", 1)[0].strip()
            if 2 <= len(prefix.split()) <= 8 and prefix not in subtopics:
                subtopics.append(prefix)

    # Fallback: extract key capitalized phrases or opening clauses if no bullets found
    if not subtopics and content:
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", content) if len(s.strip()) > 20]
        for sent in sentences[:4]:
            clause = sent.split(",")[0].split(" is ")[0].split(" are ")[0].strip()
            if 4 <= len(clause) <= 75 and clause not in subtopics:
                subtopics.append(clause)
    return subtopics

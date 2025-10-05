from typing import List
import re
import hashlib
import unicodedata

WORD_RE = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9\-]+", re.UNICODE)


def strip_headers_footers(text: str) -> str:
    # heurística simple: elimina líneas muy cortas al inicio y final
    lines = text.splitlines()
    # drop up to 5 leading lines with < 5 words
    i = 0
    while i < min(5, len(lines)) and len(WORD_RE.findall(lines[i])) < 3:
        i += 1
    j = len(lines)
    while j > max(0, len(lines)-5) and len(WORD_RE.findall(lines[j-1])) < 3:
        j -= 1
    return '\n'.join(lines[i:j])


def drop_tables_bullets(text: str) -> str:
    # remove lines that look like table rows or bullet lines with many digits/punct
    out = []
    for line in text.splitlines():
        # heurística: si línea contiene más de 40% de caracteres no-letters (digits/punct), drop
        non_letters = sum(1 for ch in line if not ch.isalpha() and not ch.isdigit() and ch not in '-áéíóúüÁÉÍÓÚÜñÑ ')
        if len(line)>0 and (non_letters / max(1,len(line))) > 0.4:
            continue
        out.append(line)
    return '\n'.join(out)


def deduplicate_lines(text: str, thresh: float=0.95) -> str:
    # simple line hash deduplication
    seen = set()
    out = []
    for line in text.splitlines():
        h = hashlib.md5(line.strip().encode('utf-8')).hexdigest()
        if h in seen:
            continue
        seen.add(h)
        out.append(line)
    return '\n'.join(out)


def fix_hyphenation(text: str) -> str:
    """Fix common hyphenation artifacts (soft hyphen and line-break hyphenation).

    - Remove soft hyphen (U+00AD).
    - Merge tokens split across line breaks like "ejérci-\n to" -> "ejército".
    """
    # remove soft hyphen
    text = text.replace('\u00ad', '')
    # normalize common invisible characters and normalize unicode form
    text = text.replace('\u200b', '')  # zero-width space
    text = unicodedata.normalize('NFC', text)

    # join words split by hyphen at end of line (allow spaces/newlines between parts)
    # keep conservative boundaries (require at least 2 chars on both sides), use explicit letter class
    LETTER = r"A-Za-zÁÉÍÓÚÜÑáéíóúüñ"
    text = re.sub(rf"([{LETTER}]{{2,}})-\s*\n\s*([{LETTER}]{{2,}})", r"\1\2", text)

    # Remove intra-word hyphens when both sides are letter sequences (helps final-mente -> finalmente)
    # Keep this conservative: only when both sides are letters (avoid joining acronyms or mixed-case compounds)
    text = re.sub(rf"(?i)(?<=([{LETTER}]))- (?=[{LETTER}])", "", text)
    # also without space
    text = re.sub(rf"(?i)(?<=([{LETTER}]))-(?=([{LETTER}]))", "\1\2", text)

    # Normalize different dash characters to simple hyphen and remove repeated hyphens
    text = text.replace('–', '-').replace('—', '-')
    text = re.sub(r"-{2,}", "-", text)
    return text

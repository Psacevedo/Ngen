#!/usr/bin/env python3
"""score_docs.py - score documents in Programas/ using a lexicon CSV

Usage:
  python score_docs.py --lexicon outputs/lexicon_scores.csv --docs Programas --min_match 30 --out outputs/doc_scores.csv
"""
from pathlib import Path
import argparse
import csv
from collections import Counter
import re

token_re = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9\-]+", re.UNICODE)

WORD_RE = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9\-]+", re.UNICODE)

def tokenize(text: str) -> list[str]:
    return [t.lower() for t in WORD_RE.findall(text)]

def load_lexicon(path: Path):
    scores = {}
    with path.open('r', encoding='utf-8') as f:
        r = csv.DictReader(f)
        for row in r:
            try:
                scores[row['word']] = float(row['score'])
            except Exception:
                continue
    return scores

def score_document_text(text, score_map):
    toks = tokenize(text)
    counts = Counter(toks)
    m = sum(counts.values())
    if m == 0:
        return 0.0, 0, 0.0, 0
    matched = sum(counts[w] for w in counts if w in score_map)
    s = sum((counts[w]/m) * score_map[w] for w in counts if w in score_map)
    coverage = matched / m
    return s, matched, coverage, m

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--lexicon', required=True)
    parser.add_argument('--docs', default='Programas/target')
    parser.add_argument('--min_match', type=int, default=30)
    parser.add_argument('--clean', action='store_true', help='apply optional text cleaning heuristics before tokenization')
    parser.add_argument('--out', default='outputs/doc_scores_raw.csv')
    args = parser.parse_args()

    lex = load_lexicon(Path(args.lexicon))
    docs_dir = Path(args.docs)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    rows = []
    # optional cleaning
    if args.clean:
        try:
            from clean_text_utils import strip_headers_footers, drop_tables_bullets, deduplicate_lines, fix_hyphenation
        except Exception:
            print('clean_text_utils not available; proceeding without cleaning')

    for p in sorted(docs_dir.glob('*.txt')):
        text = p.read_text(encoding='utf-8', errors='ignore')
        if args.clean:
            try:
                text = fix_hyphenation(text)
                text = strip_headers_footers(text)
                text = drop_tables_bullets(text)
                text = deduplicate_lines(text)
            except Exception:
                pass
        s, matched, cov, total = score_document_text(text, lex)
        flag_low = matched < args.min_match
        rows.append({'doc': p.name, 'ideo_score': s, 'matched_tokens': matched, 'coverage': cov, 'flag_low_coverage': flag_low, 'total_tokens': total})

    # Write raw document scores. Per the paper/procedure, the raw output
    # includes only: doc, ideo_score, matched_tokens, coverage, flag_low_coverage.
    # Any additional checks (z-scores, centroids, etc.) should be computed
    # separately and must not influence the main scoring/rescaling pipeline.
    with out_path.open('w', encoding='utf-8', newline='') as f:
        fieldnames=['doc','ideo_score','matched_tokens','coverage','flag_low_coverage','total_tokens']
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            out_row = {k: r[k] for k in fieldnames}
            w.writerow(out_row)

    print('Wrote doc scores to', out_path)

if __name__ == '__main__':
    main()

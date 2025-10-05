#!/usr/bin/env python3
"""build_lexicon.py - build ideological lexicon from corpus/izquierda and corpus/derecha

Usage example:
  python build_lexicon.py --corpus ./corpus --method log_odds_prior --alpha 0.01 --min_df 5 --max_df_prop 0.8 --out ./outputs/lexicon_scores.csv
"""
from pathlib import Path
import argparse
import re
from collections import Counter
import math
import json
import csv
import unicodedata

WORD_RE = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9\-]+", re.UNICODE)

def tokenize(text: str) -> list[str]:
    """Lowercase and tokenize using the project tokenization (preserve accents and hyphens)."""
    return [t.lower() for t in WORD_RE.findall(text)]


def strip_accents(s: str) -> str:
    """Return a lowercase, accent-stripped version of s for normalization/comparisons."""
    if not s:
        return s
    s = s.lower()
    return ''.join(ch for ch in unicodedata.normalize('NFD', s) if unicodedata.category(ch) != 'Mn')

def read_corpus_counts(dir_path: Path):
    counts = Counter()
    total = 0
    docs = 0
    if not dir_path.exists():
        return counts, total, docs
    for p in sorted(dir_path.glob('*.txt')):
        txt = p.read_text(encoding='utf-8', errors='ignore')
        toks = tokenize(txt)
        counts.update(toks)
        total += len(toks)
        docs += 1
    return counts, total, docs

def compute_share_diff(cL, N_L, cR, N_R, min_df, max_df_prop):
    rows = []
    vocab = set(cL.keys()) | set(cR.keys())
    for w in vocab:
        fL = cL.get(w,0)
        fR = cR.get(w,0)
        if fL + fR < min_df:
            continue
        pL = fL / N_L if N_L>0 else 0
        pR = fR / N_R if N_R>0 else 0
        if (pL + pR) > max_df_prop:
            continue
        s = (pR - pL) / (pR + pL) if (pR + pL) > 0 else 0.0
        rows.append((w, s, 'share_diff', fL, fR, pL, pR))
    rows.sort(key=lambda x: -x[1])
    return rows

def read_corpus_doc_counts(dir_path: Path):
    """Read each document in dir and return list of (Counter, m_j) and aggregates."""
    docs = []
    total_counts = Counter()
    total_tokens = 0
    if not dir_path.exists():
        return docs, total_counts, total_tokens
    for p in sorted(dir_path.glob('*.txt')):
        txt = p.read_text(encoding='utf-8', errors='ignore')
        toks = tokenize(txt)
        C = Counter(toks)
        m = sum(C.values())
        docs.append((C, m))
        total_counts.update(C)
        total_tokens += m
    return docs, total_counts, total_tokens


def compute_wordscores(left_docs, right_docs, min_doc_prop=0.005, max_doc_prop=0.8, stop_words=None):
    """Compute Wordscores per the paper: p_w^I = average_j p_wj (each doc equally weighted).

    Filtering based on document presence proportion across all reference docs: remove if
    presence_prop < min_doc_prop or > max_doc_prop.
    """
    # stop_words is expected to be a set of normalized (accent-stripped) lowercase tokens
    stop_words = stop_words or set()
    # Ensure it's normalized (defensive): create set of accent-stripped forms
    stop_words_norm = set(strip_accents(w) for w in stop_words)
    filter_reasons = {
        'total_vocab': 0,
        'removed_stop_policy': 0,
        'removed_min_length': 0,
        'removed_no_letter': 0,
        'removed_all_same': 0,
    'removed_symbols_only': 0,
    'removed_no_vowel': 0,
        'removed_min_doc_prop': 0,
        'removed_max_doc_prop': 0,
        'accepted': 0
    }

    SYMBOLS = set(["-", "–", "—", "•", "·"])

    L = left_docs
    R = right_docs
    nL = len(L)
    nR = len(R)
    total_docs = nL + nR

    # build vocab from all docs
    vocab = set()
    for C, m in L + R:
        vocab.update(C.keys())
    filter_reasons['total_vocab'] = len(vocab)

    rows = []

    # prefilter tokens by simple heuristics
    filtered_vocab = []
    import re
    for w in vocab:
        # accent-insensitive stoplist comparison (stop_words_norm contains stripped forms)
        if strip_accents(w) in stop_words_norm:
            filter_reasons['removed_stop_policy'] += 1
            continue
        # remove tokens that contain digits (e.g., '80s', '1990') - noisy for lexicon
        if re.search(r"\d", w):
            filter_reasons['removed_symbols_only'] += 1
            continue
        # drop tokens that end with a hyphen (likely a line-break split)
        if w.endswith('-'):
            filter_reasons['removed_symbols_only'] += 1
            continue
        # require longer tokens (>=5) to remove short fragments like 'polí','reci' and reduce residual fragments
        if len(w) < 5:
            filter_reasons['removed_min_length'] += 1
            continue
        # exclude single-letter tokens explicitly
        if len(w) == 1:
            filter_reasons['removed_min_length'] += 1
            continue
        # must contain at least one letter
        if not re.search(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]", w):
            filter_reasons['removed_no_letter'] += 1
            continue
        # exclude tokens containing any of the symbol characters
        if any(ch in SYMBOLS for ch in w):
            filter_reasons['removed_symbols_only'] += 1
            continue
        # reject tokens composed of the same character repeated
        if len(set(w)) <= 1:
            filter_reasons['removed_all_same'] += 1
            continue
        # require at least one vowel to avoid broken abbreviations
        if not re.search(r"[aeiouáéíóúü]", w, re.IGNORECASE):
            filter_reasons['removed_no_vowel'] += 1
            continue
        filtered_vocab.append(w)

    # compute per-side average p_w
    # first compute document frequencies (presence)
    for w in filtered_vocab:
        present = 0
        for C, m in L + R:
            if C.get(w, 0) > 0:
                present += 1
        presence_prop = present / max(1, total_docs)
        if presence_prop < min_doc_prop:
            filter_reasons['removed_min_doc_prop'] += 1
            continue
        if presence_prop > max_doc_prop:
            filter_reasons['removed_max_doc_prop'] += 1
            continue

        # compute p_w^L and p_w^R as averages of p_wj over docs in side
        pL = 0.0
        for C, m in L:
            pL += (C.get(w, 0) / m) if m > 0 else 0.0
        pL = (pL / nL) if nL > 0 else 0.0

        pR = 0.0
        for C, m in R:
            pR += (C.get(w, 0) / m) if m > 0 else 0.0
        pR = (pR / nR) if nR > 0 else 0.0

        denom = pR + pL
        if denom <= 0.0:
            # skip neutral/absent
            continue
        # Wordscores per paper: s_w = (pR - pL) / (pR + pL)
        # positive => right-leaning, negative => left-leaning
        s = (pR - pL) / denom

        # skip if token likely a split or abnormal (contains internal hyphen)
        if '-' in w and not w.startswith('-') and not w.endswith('-'):
            # consider these residual hyphenated tokens as noise
            continue

        # skip extreme tokens that only appear on one side (magnitude 1 due to pL==0 or pR==0)
        if abs(s) == 1.0 and (pL == 0.0 or pR == 0.0):
            # token appears only on one side -> likely noisy (e.g., artifacts or OCR)
            continue

        # compute nL/nR as aggregated counts for convenience
        agg_nL = sum(C.get(w, 0) for C, m in L)
        agg_nR = sum(C.get(w, 0) for C, m in R)

        rows.append((w, s, 'wordscores', agg_nL, agg_nR, pL, pR, ''))
        filter_reasons['accepted'] += 1

    rows.sort(key=lambda x: -x[1])
    return rows, filter_reasons

def save_lexicon(rows, out_csv: Path, method, params, bg_counts):
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    hdr = ['word','score','method','nL','nR','pL','pR','z']
    with out_csv.open('w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(hdr)
        for r in rows:
            if r[2] == 'share_diff':
                word, score, method, nL, nR, pL, pR = r
                z = ''
            else:
                word, score, method, nL, nR, pL, pR, z = r
            w.writerow([word, score, method, nL, nR, pL, pR, z])

def save_bg(bg_counts, out_path: Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open('w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(['word','bg_count'])
        for word,count in bg_counts.most_common():
            w.writerow([word,count])

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--corpus', default='Programas')
    parser.add_argument('--method', default='wordscores', choices=['wordscores','share_diff'])
    parser.add_argument('--min_df', type=int, default=10, help='min token count for share_diff')
    parser.add_argument('--max_df_prop', type=float, default=0.02, help='max df prop for share_diff')
    parser.add_argument('--min_doc_prop', type=float, default=0.005, help='min fraction of reference docs that must contain the token (e.g., 0.005 = 0.5%)')
    parser.add_argument('--max_doc_prop', type=float, default=0.8, help='max fraction of reference docs that contain the token')
    parser.add_argument('--stop_policy', default=None, help='path to file with stop words (one per line) to exclude from vocab')
    parser.add_argument('--outdir', default='outputs')
    args = parser.parse_args()

    corpus = Path(args.corpus)
    left_dir = corpus / 'izq'
    right_dir = corpus / 'der'

    # load stop policy (accent-insensitive comparison). If no explicit path was given,
    # look for a repo-local 'stop_policy_minimal.txt' and use it if present.
    stop_words = set()
    stopfile = args.stop_policy
    if not stopfile:
        candidate = Path(__file__).parent / 'stop_policy_minimal.txt'
        if candidate.exists():
            stopfile = str(candidate)
    if stopfile:
        p = Path(stopfile)
        if p.exists():
            for l in p.read_text(encoding='utf-8', errors='ignore').splitlines():
                w = l.strip().lower()
                if w:
                    stop_words.add(w)

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    if args.method == 'share_diff':
        # aggregate counts across side (token-weighted)
        cL, N_L, D_L = read_corpus_counts(left_dir)
        cR, N_R, D_R = read_corpus_counts(right_dir)
        rows = compute_share_diff(cL, N_L, cR, N_R, args.min_df, args.max_df_prop)
        filter_reasons = None
        bg = Counter()
        bg.update(cL)
        bg.update(cR)
    else:
        # wordscores: per-document averages (each doc weights equally)
        left_docs, cL_agg, N_L = read_corpus_doc_counts(left_dir)
        right_docs, cR_agg, N_R = read_corpus_doc_counts(right_dir)
        # pass the stop_words set (it will be normalized inside the function)
        rows, filter_reasons = compute_wordscores(left_docs, right_docs, min_doc_prop=args.min_doc_prop, max_doc_prop=args.max_doc_prop, stop_words=stop_words)
        D_L = len(left_docs)
        D_R = len(right_docs)
        bg = cL_agg + cR_agg

    out_csv = outdir / 'lexicon_scores.csv'
    save_lexicon(rows, out_csv, args.method, vars(args), bg)
    save_bg(bg, outdir / 'background_freq.csv')

    # write filter stats if available
    try:
        if filter_reasons is not None:
            with (outdir / 'lexicon_filter_stats.json').open('w', encoding='utf-8') as f:
                json.dump(filter_reasons, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

    # compute removal percentages
    removal_pct = {}
    try:
        tot = filter_reasons.get('total_vocab', 0) if filter_reasons else 0
        for k,v in (filter_reasons or {}).items():
            if k != 'total_vocab':
                removal_pct[k] = (v / tot * 100.0) if tot>0 else 0.0
    except Exception:
        removal_pct = {}

    params = dict(corpus=str(corpus), method=args.method, min_df=args.min_df,
                  max_df_prop=args.max_df_prop, min_doc_prop=args.min_doc_prop,
                  max_doc_prop=args.max_doc_prop, stop_policy=stopfile,
                  N_L=N_L, N_R=N_R, D_L=D_L, D_R=D_R, token_pattern=WORD_RE.pattern,
                  removal_pct=removal_pct)
    with (outdir / 'params.json').open('w', encoding='utf-8') as f:
        json.dump(params, f, ensure_ascii=False, indent=2)

    print('Saved lexicon to', out_csv)


if __name__ == '__main__':
    main()

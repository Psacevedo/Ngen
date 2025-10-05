#!/usr/bin/env python3
"""rescale_scores.py - re-anchor and rescale raw doc scores to [-1,1] using reference corpora

Inputs:
 - outputs/lexicon_scores.csv
 - Programas/izq/*.txt and Programas/der/*.txt (used to compute S_L and S_R)
 - outputs/doc_scores_raw.csv (from score_docs.py)

Output:
 - outputs/doc_scores_rescaled.csv (includes S_L,S_R,center,halfspan,ideo_rescaled,zscore_within_target)
"""
from pathlib import Path
import argparse
import pandas as pd
from collections import Counter
from build_lexicon import tokenize
import csv


def read_counts_from_dir(d: Path) -> tuple[Counter,int]:
    C = Counter(); N = 0
    for p in sorted(d.glob('*.txt')):
        txt = p.read_text(encoding='utf-8', errors='ignore')
        toks = tokenize(txt)
        C.update(toks)
        N += len(toks)
    return C, N


def load_lexicon_scores(path: Path):
    df = pd.read_csv(path)
    df = df.set_index('word')
    return df


def compute_S_from_counts(C: Counter, N: int, lex_df: pd.DataFrame):
    # S = sum_w p_w^I * s_w
    s = 0.0
    for w, c in C.items():
        if w in lex_df.index:
            p = c / max(1, N)
            s_w = lex_df.at[w, 'score']
            s += p * s_w
    return s


def compute_S_from_lexicon_side(lex_df: pd.DataFrame, side='R'):
    # Compute S_I = sum_w p_w^I * s_w using pL/pR directly from lexicon (Wordscores-style)
    col = 'pR' if side == 'R' else 'pL'
    s = 0.0
    for w, row in lex_df.iterrows():
        p = row.get(col, 0.0)
        s_w = row['score']
        s += p * s_w
    return s


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--lexicon', default='outputs/lexicon_scores.csv')
    parser.add_argument('--corpus', default='Programas')
    parser.add_argument('--in', dest='infile', default='outputs/doc_scores_raw.csv')
    parser.add_argument('--out', default='outputs/doc_scores_rescaled.csv')
    args = parser.parse_args()

    lex_df = load_lexicon_scores(Path(args.lexicon))

    base = Path(args.corpus)
    left_dir = base / 'izq'
    right_dir = base / 'der'


    cL, N_L = read_counts_from_dir(left_dir)
    cR, N_R = read_counts_from_dir(right_dir)

    # compute S_L and S_R using lexicon pL/pR (Martin & Vanberg normalization)
    S_L_lex = compute_S_from_lexicon_side(lex_df, side='L')
    S_R_lex = compute_S_from_lexicon_side(lex_df, side='R')

    # fallback: if lexicon pR sums to zero or is tiny, compute from counts
    if abs(S_R_lex) < 1e-12:
        S_L = compute_S_from_counts(cL, N_L, lex_df)
        S_R = compute_S_from_counts(cR, N_R, lex_df)
    else:
        S_L = S_L_lex
        S_R = S_R_lex

    if S_R == 0.0:
        print('ERROR: S_R is zero — cannot normalize per Martin & Vanberg')
        raise SystemExit(2)

    # load raw docs
    df = pd.read_csv(args.infile)

    # Extra orientation check using reference doc raw scores (more robust):
    # If mean(left refs) > mean(right refs) then the axis is inverted and we flip signs.
    try:
        refs_dir = Path(args.out).parent
        izq_path = refs_dir / 'doc_scores_izq.csv'
        der_path = refs_dir / 'doc_scores_der.csv'
        if izq_path.exists() and der_path.exists():
            izq_scores = pd.read_csv(izq_path)['ideo_score']
            der_scores = pd.read_csv(der_path)['ideo_score']
            mean_L, mean_R = float(izq_scores.mean()), float(der_scores.mean())
            if mean_L > mean_R:
                print('⚠️  Detected inverted ideological axis from reference docs (mean_left > mean_right). Flipping signs to match paper convention.')
                df['ideo_score'] = -df['ideo_score']
                S_L, S_R = -S_L, -S_R
    except Exception as e:
        print('Note: could not auto-detect orientation from reference docs, continuing:', e)

    # compute rescaled per Martin & Vanberg: Score_j = S_j / S_R
    df['S_L'] = S_L
    df['S_R'] = S_R
    # Defensive check: ensure orientation S_L < 0 < S_R. If not, flip signs so that
    # left = negative, right = positive (paper convention). This handles inverted lexica.
    if not (S_L < 0 and S_R > 0):
        print('⚠️  Detected inverted lexicon orientation. Flipping sign to match paper convention.')
        # flip document raw scores and anchors
        df['ideo_score'] = -df['ideo_score']
        S_L, S_R = -S_L, -S_R
    def rescale_row(score):
        return score / S_R
    df['ideo_rescaled'] = df['ideo_score'].apply(rescale_row)
    # zscore within target on rescaled
    mean = df['ideo_rescaled'].mean()
    sd = df['ideo_rescaled'].std(ddof=0)
    df['zscore_within_target'] = df['ideo_rescaled'].apply(lambda x: (x-mean)/sd if sd>0 else 0.0)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    print('Wrote rescaled scores to', out)

if __name__ == '__main__':
    main()

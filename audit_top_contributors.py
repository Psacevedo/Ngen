#!/usr/bin/env python3
"""audit_top_contributors.py - save top positive/negative contributor words per target doc

Outputs: outputs/contributors/<doc>_top_pos.csv and <doc>_top_neg.csv
Columns: word,pwj,s_w,contrib,rank
"""
from pathlib import Path
import argparse
import pandas as pd
from collections import Counter
from build_lexicon import tokenize


def load_lexicon(path: Path):
    df = pd.read_csv(path)
    df = df.set_index('word')
    return df


def score_contributors(text: str, lex_df: pd.DataFrame):
    toks = tokenize(text)
    C = Counter(toks)
    m = sum(C.values())
    rows = []
    for w, c in C.items():
        if w in lex_df.index:
            p_wj = c / max(1, m)
            s_w = float(lex_df.at[w, 'score'])
            contrib = p_wj * s_w
            rows.append((w, p_wj, s_w, contrib))
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--lexicon', required=True)
    parser.add_argument('--docs', default='Programas/target')
    parser.add_argument('--outdir', default='outputs/contributors')
    parser.add_argument('--clean', action='store_true', help='apply text cleaning helpers before tokenization')
    args = parser.parse_args()

    lex_df = load_lexicon(Path(args.lexicon))
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    docs_dir = Path(args.docs)
    for p in sorted(docs_dir.glob('*.txt')):
        txt = p.read_text(encoding='utf-8', errors='ignore')
        if args.clean:
            try:
                from clean_text_utils import strip_headers_footers, drop_tables_bullets, deduplicate_lines, fix_hyphenation
                txt = fix_hyphenation(txt)
                txt = strip_headers_footers(txt)
                txt = drop_tables_bullets(txt)
                txt = deduplicate_lines(txt)
            except Exception:
                pass
        rows = score_contributors(txt, lex_df)
        if not rows:
            continue
        import pandas as pd
        df = pd.DataFrame(rows, columns=['word','pwj','s_w','contrib'])
        df_pos = df[df['contrib']>0].sort_values('contrib', ascending=False).reset_index(drop=True)
        df_neg = df[df['contrib']<0].sort_values('contrib').reset_index(drop=True)
        # add rank
        df_pos['rank'] = df_pos.index + 1
        df_neg['rank'] = df_neg.index + 1
        df_pos = df_pos.head(50)
        df_neg = df_neg.head(50)
        # log top 10
        print(f"Top 10 positive contributors for {p.name}:")
        print(df_pos.head(10).to_string(index=False))
        print(f"Top 10 negative contributors for {p.name}:")
        print(df_neg.head(10).to_string(index=False))
        # save
        base = outdir / p.name
        df_pos.to_csv(str(base) + '_top_pos.csv', index=False)
        df_neg.to_csv(str(base) + '_top_neg.csv', index=False)

    print('Wrote contributor files to', outdir)

if __name__ == '__main__':
    main()

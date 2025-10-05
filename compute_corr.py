#!/usr/bin/env python3
"""compute_corr.py - OPTIONAL DIAGNOSTIC

Computes Pearson correlation between the re-anchored scores and the
centroid cosine differences. This is a diagnostic check only and must not
be used to adjust or calibrate the main scoring/rescaling pipeline.
"""
import pandas as pd
from pathlib import Path
import json

lex = Path('outputs/doc_scores_rescaled.csv')
cent = Path('outputs/centroid_similarity.csv')
if not lex.exists():
    print('Missing', lex)
    raise SystemExit(1)
if not cent.exists():
    print('Missing', cent)
    raise SystemExit(1)

df1 = pd.read_csv(lex)
df2 = pd.read_csv(cent)
df = pd.merge(df1, df2, left_on='doc', right_on='doc', how='inner')
if df.empty:
    print('No overlap between rescaled scores and centroid file')
    raise SystemExit(1)

from scipy.stats import pearsonr
rho, p = pearsonr(df['ideo_rescaled'], df['cos_diff'])
out = {'n': len(df), 'pearson_rho': float(rho), 'pvalue': float(p)}
print(json.dumps(out, indent=2, ensure_ascii=False))
Path('outputs/corr_stats.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
print('Wrote outputs/corr_stats.json')

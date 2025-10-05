#!/usr/bin/env python3
"""run_pipeline.py

Ejecuta la canalización completa en orden usando los scripts existentes:
 1) build_lexicon.py
 2) score_docs.py
 3) rescale_scores.py
 4) audit_top_contributors.py
 Opcionales: centroid_similarity.py y compute_corr.py (solo diagnósticos)

Uso típico:
  python run_pipeline.py --corpus Programas --outdir outputs

El script llama a cada script via subprocess usando el mismo intérprete Python
para evitar reescribir la lógica existente.
"""
from pathlib import Path
import argparse
import subprocess
import sys
import os
import stat


def run(cmd, cwd=None):
    print('\n\n>>> Ejecutando:', ' '.join(cmd))
    res = subprocess.run(cmd, cwd=cwd, text=True)
    if res.returncode != 0:
        raise SystemExit(f"Comando falló (code={res.returncode}): {' '.join(cmd)}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--corpus', default='Programas')
    parser.add_argument('--outdir', default='outputs')
    parser.add_argument('--alpha', type=float, default=0.1)
    parser.add_argument('--min_df', type=int, default=10)
    parser.add_argument('--max_df_prop', type=float, default=0.02)
    parser.add_argument('--method', default='wordscores', choices=['wordscores','share_diff','log_odds_prior'])
    parser.add_argument('--min_doc_prop', type=float, default=0.005)
    parser.add_argument('--max_doc_prop', type=float, default=0.8)
    parser.add_argument('--min_match', type=int, default=30)
    parser.add_argument('--clean', action='store_true')
    parser.add_argument('--year_target', type=int, default=2025)
    parser.add_argument('--all_targets', action='store_true', help='do not filter target files by year; use all files in Programas/target')
    parser.add_argument('--strict_paper', action='store_true', default=True, help='enforce paper-only pipeline (default True)')
    parser.add_argument('--run_diagnostics', action='store_true', help='run centroid and corr diagnostics (opt-in)')
    parser.add_argument('--continue_on_error', action='store_true', help='log and continue on errors')
    args = parser.parse_args()

    script_dir = Path(__file__).parent
    py = sys.executable

    steps = []
    # Pre-validations
    corpus_dir = Path(args.corpus)
    left_dir = corpus_dir / 'izq'
    right_dir = corpus_dir / 'der'
    tgt_dir = corpus_dir / 'target'

    def list_years_in_dir(d):
        years = set()
        for p in d.glob('*.txt'):
            name = p.name
            # try to find a 4-digit year
            import re
            m = re.search(r"(19|20)\d{2}", name)
            if m:
                years.add(int(m.group(0)))
        return years

    lhs_years = list_years_in_dir(left_dir)
    rhs_years = list_years_in_dir(right_dir)
    tgt_years = list_years_in_dir(tgt_dir)

    # validations per spec
    # strict_paper no longer enforces per-year filtering of target files here.
    # We allow using all files in Programas/target to score targets by default.
    if args.strict_paper:
        # warn if target files share years with reference corpora (possible leakage), but do not abort
        overlap = (lhs_years & tgt_years) or (rhs_years & tgt_years)
        if overlap:
            print(f"WARNING: target files contain years that also appear in reference corpora: {sorted(overlap)}")
    # Filter target files to only those matching year_target
    import shutil
    # use a stable temp directory for all targets (no year filtering)
    temp_target_dir = Path(args.outdir) / 'temp_target_all'
    def _on_rm_error(func, path, exc_info):
        # On Windows, files may be read-only or locked by OneDrive; try to make writable and retry
        try:
            os.chmod(path, stat.S_IWRITE)
        except Exception:
            pass
        try:
            func(path)
        except Exception:
            # give up; raise original exception
            raise

    if temp_target_dir.exists():
        try:
            shutil.rmtree(temp_target_dir, onerror=_on_rm_error)
        except PermissionError as e:
            print(f"Warning: could not fully remove {temp_target_dir} due to permissions: {e}")
            print("Try closing any program using files in that folder (Explorer/OneDrive) or delete it manually, then re-run the pipeline.")
            raise
    temp_target_dir.mkdir(parents=True, exist_ok=True)
    matched_files = []
    # copy all files from Programas/target into temp_target_all
    for p in tgt_dir.glob('*.txt'):
        shutil.copy(p, temp_target_dir / p.name)
        matched_files.append(p.name)
    if not matched_files:
        raise SystemExit(f"ERROR: no target files matching year {args.year_target} found in {tgt_dir}")
    else:
        print(f"Using {len(matched_files)} target files for year {args.year_target}: {matched_files[:10]}{'...' if len(matched_files)>10 else ''}")
    # check minimum refs per side
    if len(list(left_dir.glob('*.txt'))) < 2 or len(list(right_dir.glob('*.txt'))) < 2:
        print('WARNING: less than 2 reference texts in one side; results may be fragile')
    # build lexicon
    build_cmd = [py, str(script_dir / 'build_lexicon.py'), '--corpus', args.corpus, '--outdir', args.outdir, '--method', args.method]
    if args.method == 'wordscores':
        build_cmd += ['--min_doc_prop', str(args.min_doc_prop), '--max_doc_prop', str(args.max_doc_prop)]
    else:
        build_cmd += ['--alpha', str(args.alpha), '--min_df', str(args.min_df), '--max_df_prop', str(args.max_df_prop)]
    steps.append(build_cmd)
    # score docs (refs and target)
    steps.append([py, str(script_dir / 'score_docs.py'), '--lexicon', str(Path(args.outdir) / 'lexicon_scores.csv'), '--docs', str(corpus_dir / 'izq'), '--min_match', str(args.min_match), '--clean', '--out', str(Path(args.outdir) / 'doc_scores_izq.csv')])
    steps.append([py, str(script_dir / 'score_docs.py'), '--lexicon', str(Path(args.outdir) / 'lexicon_scores.csv'), '--docs', str(corpus_dir / 'der'), '--min_match', str(args.min_match), '--clean', '--out', str(Path(args.outdir) / 'doc_scores_der.csv')])
    steps.append([py, str(script_dir / 'score_docs.py'), '--lexicon', str(Path(args.outdir) / 'lexicon_scores.csv'), '--docs', str(temp_target_dir), '--min_match', str(args.min_match), '--clean', '--out', str(Path(args.outdir) / 'doc_scores_raw.csv')])
    # rescale
    steps.append([py, str(script_dir / 'rescale_scores.py'), '--lexicon', str(Path(args.outdir) / 'lexicon_scores.csv'), '--corpus', args.corpus, '--in', str(Path(args.outdir) / 'doc_scores_raw.csv'), '--out', str(Path(args.outdir) / 'doc_scores_rescaled.csv')])
    # audit contributors (target) -- use temp_target_dir to ensure correct year filtering
    audit_cmd = [py, str(script_dir / 'audit_top_contributors.py'), '--lexicon', str(Path(args.outdir) / 'lexicon_scores.csv'), '--docs', str(temp_target_dir), '--outdir', str(Path(args.outdir) / 'contributors')]
    if args.clean:
        audit_cmd.append('--clean')
    steps.append(audit_cmd)

    # diagnostics (opt-in). These require optional packages (scikit-learn, scipy).
    if args.run_diagnostics:
        # basic availability check (do not import heavy libs here)
        steps.append([py, str(script_dir / 'centroid_similarity.py'), '--corpus', args.corpus, '--target', str(corpus_dir / 'target'), '--out', str(Path(args.outdir) / 'centroid_similarity.csv')])
        steps.append([py, str(script_dir / 'compute_corr.py')])

    import time, json
    start_all = time.time()
    for cmd in steps:
        try:
            t0 = time.time()
            run(cmd, cwd=str(script_dir))
            print('Done in %.2fs' % (time.time() - t0))
        except Exception as e:
            print('ERROR:', e)
            if args.continue_on_error:
                print('continue_on_error=True -> sigo con el siguiente paso')
                continue
            else:
                raise

    total_time = time.time() - start_all
    print('\n\nPipeline completada en %.2fs. Artefactos escritos en: %s' % (total_time, args.outdir))

    # Generate REPORT
    try:
        import pandas as pd
        lex = pd.read_csv(Path(args.outdir) / 'lexicon_scores.csv')
        n_terms = len(lex)
        # top ±5
        top_pos = lex.sort_values('score', ascending=False).head(5)[['word','score']].to_dict(orient='records')
        top_neg = lex.sort_values('score').head(5)[['word','score']].to_dict(orient='records')
        # read rescaled
        res = pd.read_csv(Path(args.outdir) / 'doc_scores_rescaled.csv')
        S_L = float(res['S_L'].iloc[0]) if 'S_L' in res.columns else None
        S_R = float(res['S_R'].iloc[0]) if 'S_R' in res.columns else None
        center = float(res['center'].iloc[0]) if 'center' in res.columns else None
        halfspan = float(res['halfspan'].iloc[0]) if 'halfspan' in res.columns else None

        report = {
            'n_terms_lexicon': n_terms,
            'S_L': S_L,
            'S_R': S_R,
            'center': center,
            'halfspan': halfspan,
            'top_pos': top_pos,
            'top_neg': top_neg,
        }
        # table of docs
        docs_table = res[['doc','ideo_rescaled','matched_tokens','coverage','flag_low_coverage']].to_dict(orient='records')
        report['docs'] = docs_table

        # write JSON and MD
        with (Path(args.outdir) / 'REPORT.json').open('w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        md_lines = []
        md_lines.append('# Reporte pipeline Ideology Scaling')
        md_lines.append('')
        md_lines.append(f"n_terms_lexicon: {n_terms}")
        md_lines.append(f"S_L: {S_L}")
        md_lines.append(f"S_R: {S_R}")
        md_lines.append(f"center: {center}")
        md_lines.append(f"halfspan: {halfspan}")
        md_lines.append('')
        md_lines.append('Top 5 positivas:')
        for t in top_pos:
            md_lines.append(f"- {t['word']}: {t['score']}")
        md_lines.append('')
        md_lines.append('Top 5 negativas:')
        for t in top_neg:
            md_lines.append(f"- {t['word']}: {t['score']}")
        # diagnostic: count extreme score terms (|s| == 1)
        extreme = (lex['score'].abs() == 1).sum()
        md_lines.append('')
        md_lines.append(f"Términos extremos (|s|=1): {extreme} / {n_terms} ({extreme/n_terms:.2%})")
        md_lines.append('')
        md_lines.append('## Tabla de documentos')
        for d in docs_table:
            md_lines.append(f"- {d['doc']}: ideo_rescaled={d['ideo_rescaled']}, matched={d['matched_tokens']}, coverage={d['coverage']}")

        with (Path(args.outdir) / 'REPORT.md').open('w', encoding='utf-8') as f:
            f.write('\n'.join(md_lines))
    except Exception as e:
        print('Warning: no se pudo generar REPORT:', e)


if __name__ == '__main__':
    main()

"""Data pipeline for AUT-01: LiDAR return reflectance versus range (KITTI subset)."""
import time
from pathlib import Path

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_RAW = BASE_DIR / 'data' / 'lidar_points_raw.csv'
DATA_CLEAN = BASE_DIR / 'data' / 'lidar_points_clean.csv'
TABLES_DIR = BASE_DIR / 'outputs' / 'tables'

REQUIRED_COLUMNS = ['frame_id', 'x', 'y', 'z', 'reflectance']
NUMERIC_COLUMNS = ['x', 'y', 'z', 'reflectance']
RANGE_MIN, RANGE_MAX = 2.0, 80.0          # meters, applied in the filter stage
NEAR_BAND = (2.0, 20.0)                   # meters
FAR_BAND = (40.0, 80.0)                   # meters


class PipelineError(Exception):
    """Expected data problem: missing file, bad columns, too little data."""


# Stage 1: Load
def load_data(path=DATA_RAW):
    if not Path(path).exists():
        raise PipelineError(f'Data file not found: {path}. See the README for how to create it.')
    try:
        df = pd.read_csv(path)
    except (pd.errors.ParserError, pd.errors.EmptyDataError) as e:
        raise PipelineError(f'Could not read the data file: {e}')
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise PipelineError(f'Missing required columns: {missing}')
    if df.empty:
        raise PipelineError('The data file has no rows.')
    return df


# Stage 2: Standardize
def standardize(df):
    """Convert columns to numbers and compute range (m) = sqrt(x^2 + y^2 + z^2)."""
    df = df.copy()
    failures = {}
    for col in NUMERIC_COLUMNS:
        before = int(df[col].isna().sum())
        df[col] = pd.to_numeric(df[col], errors='coerce')
        failures[f'conversion_failures_{col}'] = int(df[col].isna().sum()) - before
    df['range_m'] = np.sqrt(df['x'].to_numpy() ** 2 + df['y'].to_numpy() ** 2 + df['z'].to_numpy() ** 2)
    return df, failures


# Stage 3: Filter (unique filter: range window; frame rule was applied at extraction)
def apply_filter(df):
    keep = (df['range_m'] >= RANGE_MIN) & (df['range_m'] <= RANGE_MAX)
    kept = df[keep].copy()
    return kept, {'rows_before_filter': len(df), 'rows_after_filter': len(kept),
                  'rows_removed_by_filter': len(df) - len(kept)}


def iqr_flags(values):
    """IQR rule: flag values outside [Q1 - 1.5*IQR, Q3 + 1.5*IQR]."""
    q1, q3 = np.percentile(values, [25, 75])
    iqr = q3 - q1
    low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return (values < low) | (values > high), low, high


# Stage 4: Clean
def clean(df):
    """Drop rows with missing values and exact duplicates, remove reflectance outside
    [0, 1] (invalid for this sensor), and FLAG (not remove) IQR outliers."""
    summary = {'rows_into_cleaning': len(df)}
    n = len(df)
    df = df.dropna(subset=NUMERIC_COLUMNS + ['range_m'])
    summary['missing_rows_removed'] = n - len(df)

    n = len(df)
    df = df.drop_duplicates()
    summary['duplicate_rows_removed'] = n - len(df)

    invalid = (df['reflectance'] < 0) | (df['reflectance'] > 1)
    summary['invalid_reflectance_removed'] = int(invalid.sum())
    df = df[~invalid].copy()

    for col in ['reflectance', 'z']:
        flags, low, high = iqr_flags(df[col])
        df[f'{col}_outlier'] = flags
        summary[f'{col}_outliers_flagged'] = int(flags.sum())
        summary[f'{col}_iqr_low'] = round(float(low), 4)
        summary[f'{col}_iqr_high'] = round(float(high), 4)

    summary['rows_after_cleaning'] = len(df)
    return df, summary


# Stage 5: Analyze
def describe(values):
    """Sample statistics (ddof=1). Skewness is the moment coefficient g1 = m3 / m2^1.5."""
    x = np.asarray(values, dtype=float)
    if x.size < 2:
        raise PipelineError('Not enough data to compute statistics.')
    mean = x.mean()
    m2 = np.mean((x - mean) ** 2)
    skew = np.mean((x - mean) ** 3) / m2 ** 1.5 if m2 > 0 else float('nan')
    q1, q3 = np.percentile(x, [25, 75])
    return {'count': int(x.size), 'mean': mean, 'median': float(np.median(x)),
            'std': x.std(ddof=1), 'variance': x.var(ddof=1), 'skewness': skew,
            'min': x.min(), 'max': x.max(), 'range': np.ptp(x), 'iqr': q3 - q1}


def correlations(x, y):
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if x.std() == 0 or y.std() == 0:
        raise PipelineError('Correlation is undefined because one variable is constant.')
    pearson = float(np.corrcoef(x, y)[0, 1])
    spearman = float(np.corrcoef(pd.Series(x).rank().to_numpy(), pd.Series(y).rank().to_numpy())[0, 1])
    return {'n': int(x.size), 'pearson_r': pearson, 'spearman_rho': spearman}


def compare_groups(df):
    rows = []
    for name, (low, high) in {'Near (2-20 m)': NEAR_BAND, 'Far (40-80 m)': FAR_BAND}.items():
        group = df[(df['range_m'] >= low) & (df['range_m'] <= high)]
        if len(group) < 2:
            raise PipelineError(f'Group {name} has too few points.')
        stats = describe(group['reflectance'])
        stats['group'] = name
        rows.append(stats)
    return pd.DataFrame(rows).set_index('group').reset_index()

def band_summary(df):
    edges = [2, 5, 10, 20, 30, 40, 50, 65, 80]
    bands = pd.cut(df['range_m'], bins=edges, include_lowest=True)
    out = df.groupby(bands, observed=True)['reflectance'].agg(
        count='count', mean='mean', median='median',
        share_zero=lambda s: float((s == 0).mean())).reset_index()
    out['range_band_m'] = out['range_m'].astype(str)
    return out.drop(columns='range_m')[['range_band_m', 'count', 'mean', 'median', 'share_zero']]

# Stage 8: Export (stages 6 and 7 come next)
def export_results(clean_df, tables):
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    clean_df.to_csv(DATA_CLEAN, index=False)
    for name, table in tables.items():
        table.to_csv(TABLES_DIR / f'{name}.csv', index=False)


def run_pipeline():
    start = time.perf_counter()
    df = load_data()
    raw_rows = len(df)
    df, conversion = standardize(df)
    df, filter_info = apply_filter(df)
    df, clean_info = clean(df)

    stats = pd.DataFrame([
        {'variable': 'reflectance (0-1)', **describe(df['reflectance'])},
        {'variable': 'range (m)', **describe(df['range_m'])},
    ])
    corr = pd.DataFrame([correlations(df['range_m'], df['reflectance'])])
    groups = compare_groups(df)

    cleaning = pd.Series({'raw_rows': raw_rows, **conversion, **filter_info, **clean_info})
    cleaning = cleaning.rename_axis('step').reset_index(name='value')

    tables = {'descriptive_stats': stats, 'correlation': corr,
              'group_comparison': groups, 'cleaning_summary': cleaning,
              'band_summary': band_summary(df)}
    export_results(df, tables)
    runtime = time.perf_counter() - start
    return {'data': df, 'tables': tables, 'runtime_s': runtime}


if __name__ == '__main__':
    try:
        result = run_pipeline()
    except PipelineError as err:
        print('Pipeline error:', err)
    else:
        for name, table in result['tables'].items():
            print(f'\n== {name} ==')
            print(table.to_string(index=False))
        print(f"\nRuntime: {result['runtime_s']:.2f} s for {len(result['data'])} cleaned rows")
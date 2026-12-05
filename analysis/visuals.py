"""Stage 6 (Visualize): static graphs and Plotly animations for AUT-01."""
import time

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from analysis.pipeline import BASE_DIR, NEAR_BAND, FAR_BAND, run_pipeline

STATIC_DIR = BASE_DIR / 'outputs' / 'static'
ANIM_DIR = BASE_DIR / 'outputs' / 'animations'
EDGES = [2, 5, 10, 20, 30, 40, 50, 65, 80]          # same range bands as the band table
LABELS = [f'{a}-{b}' for a, b in zip(EDGES[:-1], EDGES[1:])]
Y_MAX = 0.35


def add_band(df):
    out = df.copy()
    out['band'] = pd.cut(out['range_m'], bins=EDGES, labels=LABELS, include_lowest=True)
    return out


def group_data(df):
    near = df[(df['range_m'] >= NEAR_BAND[0]) & (df['range_m'] <= NEAR_BAND[1])]
    far = df[(df['range_m'] >= FAR_BAND[0]) & (df['range_m'] <= FAR_BAND[1])]
    return near, far


# ---------- Static graphs ----------
def plot_scatter(df, path):
    sample = df.sample(min(20000, len(df)), random_state=42)
    means = df.groupby('band', observed=True).agg(r=('range_m', 'median'), m=('reflectance', 'mean'))
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.scatter(sample['range_m'], sample['reflectance'], s=3, alpha=0.12,
               color='#4c78a8', label='Points (random sample of 20,000)')
    ax.plot(means['r'], means['m'], 'o-', color='#e45756', label='Mean per range band')
    ax.set_xlabel('Range (m)')
    ax.set_ylabel('Reflectance (0-1)')
    ax.set_title('Reflectance versus range (KITTI LiDAR subset)')
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_histogram(df, path):
    near, far = group_data(df)
    bins = np.linspace(0, 1, 41)
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.hist(near['reflectance'], bins=bins, density=True, alpha=0.6, color='#4c78a8',
            label=f'Near 2-20 m (n={len(near):,})')
    ax.hist(far['reflectance'], bins=bins, density=True, alpha=0.6, color='#e45756',
            label=f'Far 40-80 m (n={len(far):,})')
    ax.set_xlabel('Reflectance (0-1)')
    ax.set_ylabel('Density')
    ax.set_title('Reflectance distribution: near versus far groups')
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_boxplot(df, path):
    data = [df.loc[df['band'] == label, 'reflectance'].to_numpy() for label in LABELS]
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.boxplot(data, showfliers=False)
    ax.set_xticklabels(LABELS)
    ax.set_xlabel('Range band (m)')
    ax.set_ylabel('Reflectance (0-1)')
    ax.set_title('Reflectance by range band (whiskers: 1.5 x IQR, outliers hidden)')
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ---------- Animations ----------
def play_pause(frame_ms=700):
    return [dict(type='buttons', showactive=False, x=0.0, y=1.18, buttons=[
        dict(label='Play', method='animate',
             args=[None, {'frame': {'duration': frame_ms, 'redraw': True},
                          'fromcurrent': True, 'transition': {'duration': 200}}]),
        dict(label='Pause', method='animate',
             args=[[None], {'frame': {'duration': 0, 'redraw': False},
                            'mode': 'immediate', 'transition': {'duration': 0}}]),
    ])]


def slider(names, prefix):
    return [dict(currentvalue={'prefix': prefix}, steps=[
        dict(method='animate', label=n,
             args=[[n], {'mode': 'immediate', 'frame': {'duration': 0, 'redraw': True},
                         'transition': {'duration': 0}}]) for n in names])]


def animation_range_bands(df, path):
    means = df.groupby('band', observed=True)['reflectance'].mean().to_numpy()
    frames = [go.Frame(name=LABELS[k - 1],
                       data=[go.Bar(x=LABELS[:k], y=means[:k], marker_color='#4c78a8')])
              for k in range(1, len(LABELS) + 1)]
    fig = go.Figure(data=[go.Bar(x=LABELS[:1], y=means[:1], marker_color='#4c78a8')], frames=frames)
    fig.update_layout(
        title='Mean reflectance by range band, revealed from near to far',
        xaxis=dict(title='Range band (m)  |  frame variable: band upper limit (m)',
                   categoryorder='array', categoryarray=LABELS),
        yaxis=dict(title='Mean reflectance (0-1)', range=[0, Y_MAX]),
        updatemenus=play_pause(), sliders=slider(LABELS, 'Revealed up to band (m): '))
    fig.write_html(path, include_plotlyjs=True, full_html=True)


def animation_cumulative_frames(df, path, steps=30):
    near, far = group_data(df)
    ids = np.sort(df['frame_id'].unique())

    def cumulative_mean(group):
        s = group.groupby('frame_id')['reflectance'].agg(['sum', 'count'])
        s = s.reindex(ids, fill_value=0)
        return (s['sum'].cumsum() / s['count'].cumsum().replace(0, np.nan)).to_numpy()

    near_m, far_m = cumulative_mean(near), cumulative_mean(far)
    x_all = np.arange(1, len(ids) + 1)
    ks = np.unique(np.linspace(5, len(ids), steps).astype(int))

    def traces(k):
        return [go.Scatter(x=x_all[:k], y=near_m[:k], mode='lines', name='Near 2-20 m'),
                go.Scatter(x=x_all[:k], y=far_m[:k], mode='lines', name='Far 40-80 m')]

    frames = [go.Frame(name=str(k), data=traces(k)) for k in ks]
    fig = go.Figure(data=traces(ks[0]), frames=frames)
    fig.update_layout(
        title='Running mean reflectance as more frames are accumulated',
        xaxis=dict(title='Frames included (count)  |  frame variable: cumulative frames',
                   range=[1, len(ids)]),
        yaxis=dict(title='Mean reflectance (0-1)', range=[0, Y_MAX]),
        updatemenus=play_pause(300), sliders=slider([str(k) for k in ks], 'Frames included: '))
    fig.write_html(path, include_plotlyjs=True, full_html=True)


def generate_all():
    start = time.perf_counter()
    df = add_band(run_pipeline()['data'])
    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    ANIM_DIR.mkdir(parents=True, exist_ok=True)
    plot_scatter(df, STATIC_DIR / 'reflectance_vs_range.png')
    plot_histogram(df, STATIC_DIR / 'reflectance_histogram.png')
    plot_boxplot(df, STATIC_DIR / 'reflectance_boxplot.png')
    animation_range_bands(df, ANIM_DIR / 'animation_range_bands.html')
    animation_cumulative_frames(df, ANIM_DIR / 'animation_cumulative_frames.html')
    return time.perf_counter() - start


if __name__ == '__main__':
    print(f'Done in {generate_all():.1f} s. See the outputs/static and outputs/animations folders.')
"""Run inside a Kaggle notebook with the KITTI dataset attached. Produces lidar_points_raw.csv."""
"""Run inside a Kaggle notebook with the KITTI dataset attached. Produces lidar_points_raw.csv."""
import os
import numpy as np
import pandas as pd

VELO = '/kaggle/input/datasets/garymk/kitti-3d-object-detection-dataset/training/velodyne'

MODULUS = 25
REMAINDER = 1247 % MODULUS      # 22: frames whose ID % 25 == 22 (based on my student number)
POINTS_PER_FRAME = 1000          # random sample of points kept per frame
SEED = 42

rng = np.random.default_rng(SEED)
files = sorted(f for f in os.listdir(VELO) if f.endswith('.bin'))
selected = [f for f in files if int(f[:-4]) % MODULUS == REMAINDER]
print('total frames:', len(files), '| selected frames:', len(selected))

parts = []
for f in selected:
    pts = np.fromfile(os.path.join(VELO, f), dtype=np.float32).reshape(-1, 4)  # x, y, z, reflectance
    idx = rng.choice(len(pts), size=min(POINTS_PER_FRAME, len(pts)), replace=False)
    p = pts[idx]
    parts.append(pd.DataFrame({
        'frame_id': int(f[:-4]),
        'x': p[:, 0].round(3),
        'y': p[:, 1].round(3),
        'z': p[:, 2].round(3),
        'reflectance': p[:, 3].round(3),
    }))

df = pd.concat(parts, ignore_index=True)
df.to_csv('/kaggle/working/lidar_points_raw.csv', index=False)

print('rows:', len(df))
print('unique reflectance values:', df['reflectance'].nunique())
print(df[['x', 'y', 'z', 'reflectance']].describe())
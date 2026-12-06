# LiDAR Return Reflectance versus Range (AUT-01)

Final project for Computer Programming 1, TUP Manila. A Flask web application with
animated authentication and a protected research dashboard.

- **Author:** Fionah Campos (TUPM-26-1247), BSECE-1B
- **Topic ID:** AUT-01 (Autonomous Systems and Robotics, LiDAR Confidence Decay)

## Dataset

- **Source:** KITTI 3D Object Detection benchmark, training split (Velodyne LiDAR).
  Kaggle copy used: https://www.kaggle.com/datasets/garymk/kitti-3d-object-detection-dataset
- **License:** KITTI Vision Benchmark, non-commercial use (CC BY-NC-SA 3.0).
  The raw scans are not included in this repository.
- **Variables:** x, y, z (meters) and reflectance (0 to 1, unitless). Derived: range (m) = sqrt(x^2 + y^2 + z^2).
- **Unique filter:** frames whose ID satisfies `ID mod 25 = 22` (299 frames), 1,000 random
  points per frame (seed 42), then range between 2 and 80 m.
- **Included data:** `data/lidar_points_raw.csv` (the extracted sample) and
  `data/lidar_points_clean.csv` (after cleaning).
- **Recreating the sample:** attach the Kaggle dataset above to a Kaggle notebook and run
  `analysis/extract_kitti_subset.py`, then download `lidar_points_raw.csv` into `data/`.

## Components from Laboratory Activity 10

Flask structure (`app.py`, `models.py`, `forms.py`), Jinja2 templates with a shared layout,
Flask-SQLAlchemy with SQLite, Flask-Login sessions, Flask-WTF forms with validation.

## New features

Animated Sign In, Sign Up and Sign Out pages; password confirmation and duplicate-account
checks; CSRF-protected sign out (POST); a data pipeline (`analysis/pipeline.py`); static
graphs and Plotly animations (`analysis/visuals.py`); a protected dashboard with a Run
Analysis button; protected output files.

## Setup and run (Windows)

1. Install Python 3.10 or newer.
2. Open a terminal in the project folder and create a virtual environment:
3. Secret key: copy `.env.example` to `.env` and set `SECRET_KEY` to any long random string.
4. Database: the SQLite database (`instance/`) is created automatically the first time the
   app starts. To reset it, delete the `instance` folder and restart.
5. Launch:
Then open http://127.0.0.1:5000 in a browser.

## Using the application

- **Register:** open Sign Up, enter an email, a password of at least 8 characters, and
confirm the password. Duplicate emails are rejected. Then sign in.
- **Regenerate the analysis:** on the Dashboard, click **Run Analysis**. This reruns the
pipeline on `data/lidar_points_raw.csv` and rebuilds the tables, graphs and animations.
- **Play the animations:** on the Dashboard, scroll to the animations and use **Play** and
**Pause**, or drag the slider to a specific band or frame count.
- **Sign out:** use the Sign Out button; the session ends and a confirmation page appears.

## Known limitations

- Reflectance is an uncalibrated proxy for return quality; KITTI has no confidence field.
- Results describe one sensor and a sample of 299 frames (1,000 points per frame) only.
- The results show association, not cause; weather labels and timestamps are not available.
- The raw KITTI scans are not included because of the license (see Dataset above).
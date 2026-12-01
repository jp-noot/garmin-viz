# garmin-viz

Personal dashboard for Garmin data: activity history with a sport filter, **3D terrain** map
with animated fly-through (moving dot + travelled path + live counters), statistics (speed, heart rate,
zones, pace per km) and **VO2max** (computed from your runs, compared with Garmin's value).

The user interface is in French.

## Requirements
- **Tested on Linux** (Fedora) only. `lancer.sh` (start) and `arreter.sh` (stop) are shell scripts relying on
  `setsid`, `xdg-open`, `pkill` and `curl`. They are not meant for macOS or Windows: run the Python
  commands manually there (untested).
- **Python 3.12 or newer** (required by `garminconnect`), with the `venv` module. Tested with Python 3.15.
- **git** and an internet connection (Garmin sync, base maps and terrain).
- A **Garmin Connect** account for automatic sync (not needed if you already have `.fit/.gpx` files).

## Installation
    git clone https://github.com/jp-noot/garmin-viz.git
    cd garmin-viz
    python3 -m venv .venv
    source .venv/bin/activate          # Windows: .venv\Scripts\activate
    pip install -r requirements.txt

Run the `python` commands below with this environment activated, from the project folder.

## Connecting your Garmin account
Sync uses `garminconnect`, an **unofficial** API: it may stop working if Garmin changes its service.

1. The first time, in a terminal (you will be asked for your password and MFA code, if enabled):

        python download.py --email YOUR_EMAIL

2. A token is saved in `~/.garminconnect`. After that, nothing to type:

        python download.py              # checks the 30 most recent activities
        python download.py --limit 200  # goes further back in history

Activities are saved to `data/activities/`, along with the last 12 months of VO2max history.
If the token is no longer valid, repeat step 1.
Never share the `~/.garminconnect` folder: it gives access to your account.

## Without sync
- **Full Garmin export** (garmin.com/account/datamanagement): unzip it into `data/`, then run
  `python extract_export.py` to extract the `.fit` files. Avoid mixing it with sync (duplicates):
  the two methods name files with different IDs, so the same activity can be saved twice.
- **USB**: copy `GARMIN/Activity/*.fit` from the watch into `data/activities/`. `.gpx` files are read too.

## VO2max
The VO2max tab computes two estimates for each run, independently of Garmin, and plots them next to
Garmin's value (ml/kg/min):

- **Heart rate + pace**: oxygen cost of the pace (ACSM running equation) divided by the fraction of
  heart rate reserve used (Swain), minute by minute, median per run. The first 6 minutes, stops and
  downhills are ignored; at least 5 usable minutes are needed. Set your maximum and resting heart rate in
  the sidebar (defaults: 190 and 60): the result depends heavily on them.
- **VDOT** (Daniels & Gilbert): from the best 10 to 60 minute effort. It underestimates VO2max unless the
  run was an all-out effort.

The chart also shows the median of the last 5 runs (heart rate + pace, at least 3 runs), to smooth out
good and bad days.

These are estimates, not a lab measurement.

## Running
    ./lancer.sh        # repairs .venv if needed, syncs, starts the app and opens the browser
    ./arreter.sh       # stops the app

The app opens at http://localhost:8501.

Without the scripts, with the environment activated:

    python download.py      # sync (optional)
    streamlit run app.py    # dashboard (`python app.py` does not work); Ctrl+C to stop

Optional desktop launcher (not included in the repository): create
`~/.local/share/applications/garmin-viz.desktop`, replacing `/path/to` with your folder:

    [Desktop Entry]
    Type=Application
    Name=Garmin Viz
    Exec=/path/to/garmin-viz/lancer.sh
    Icon=/path/to/garmin-viz/garmin-viz.svg
    Terminal=true

## Project layout
- `app.py`: Streamlit interface
- `garmin_viz/loader.py`: reads FIT/GPX files into a DataFrame
- `garmin_viz/stats.py`, `plots.py`, `vo2max.py`: computations and charts
- `garmin_viz/terrain.py`: 3D MapLibre map (AWS terrain, Esri/OSM/OpenTopoMap base maps)
- `download.py`: Garmin Connect sync; `extract_export.py`: extraction from the full export
- `lancer.sh`, `arreter.sh`: start and stop (Linux)

## Privacy
`data/` (GPS tracks, Garmin export), generated maps and `.fit/.gpx` files are excluded from git.
Never commit data coming from your export.

- By default the Streamlit server listens on all network interfaces: other devices may reach the
  dashboard if your firewall allows it. To restrict it to your computer:
  `streamlit run app.py --server.address localhost` (or add this option to `lancer.sh`).
- The map loads base maps and terrain from third-party services (AWS, Esri, OSM, OpenTopoMap), which
  therefore see the areas displayed.

## License
MIT, see [LICENSE](LICENSE).

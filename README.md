# garmin-viz

Personal dashboard for Garmin data: activity history with a sport filter, **3D terrain** map
with animated fly-through (moving dot + travelled path + live counters), statistics (speed, heart rate,
zones, pace per km) and **VO2max** (computed from your runs, compared with Garmin's value).

The user interface is in French.

## Requirements
- **Linux or macOS.** The `.sh` scripts (`installer.sh`, `lancer.sh`, `arreter.sh`, `veille.sh`) work on both.
  Developed and used daily on Linux (Fedora). On macOS, the automated tests (including the scripts and the
  auto-stop) and the installer pass in CI on a macOS runner, but the app has **not been used on a real Mac**
  yet (launcher click, browser). Windows: not supported by the scripts (run the Python commands manually,
  untested).
- **Python 3.12 or newer** (required by `garminconnect`), with the `venv` module. Tested with Python 3.15.
  The system Python of macOS is too old: install one with `brew install python` or from python.org.
- **git** (on macOS: `xcode-select --install`) and an internet connection (Garmin sync, base maps and terrain).
- A **Garmin Connect** account for automatic sync (not needed if you already have `.fit/.gpx` files).

## Quick install (Linux and macOS)
    git clone https://github.com/jp-noot/garmin-viz.git
    cd garmin-viz
    ./installer.sh

The script finds a suitable Python, installs the packages, offers to connect your Garmin account
(password and MFA code are typed in the terminal) and creates a launcher: a "Garmin Viz" icon in the
applications menu on Linux, or `~/Applications/Garmin Viz.command` on macOS (double-click it, or drag
it to the Dock). It can be run again safely. Then start the app from the launcher or with `./lancer.sh`.

## Manual installation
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

Sync does not download your full history by default (only new activities among the most recent ones):
use the full Garmin export for that (see "Without sync").

Activities are saved to `data/activities/`, along with the last 12 months of VO2max history.
If the token is no longer valid, repeat step 1.
Never share the `~/.garminconnect` folder: it gives access to your account.

## From a phone (same Wi-Fi)
`./lancer.sh` prints the address to open on your phone, e.g. `http://192.168.0.111:8501`. The layout adapts to
small screens. The PC must stay on, and the firewall must allow port 8501.

To connect your Garmin account **from the phone**, start the app in HTTPS mode so the password is not sent in
clear text over the network:

    GARMIN_VIZ_HTTPS=1 ./lancer.sh

It creates a self-signed certificate in `~/.garmin-viz/` (outside the repository). The browser shows a warning
the first time: accept it (Advanced, then Proceed). Then use "Connexion Garmin" in the sidebar (e-mail, password,
MFA code) and "Synchroniser maintenant". The password is never stored: only the token, on the PC. Without HTTPS,
this form is only available when the browser runs on the PC itself (`localhost`).

## Android app
`android/` contains a small full-screen shell (a WebView, no dependency, no data stored) that displays the
dashboard running on your PC. It is built by GitHub Actions: open the latest run of the **android** workflow
(Actions tab), download the `garmin-viz-apk` artifact, unzip it and install `app-debug.apk` on the phone
(allow "install unknown apps"). On first launch, enter the address printed by `./lancer.sh`. With
`GARMIN_VIZ_HTTPS=1`, the app shows the certificate fingerprint once; compare it with
`openssl x509 -in ~/.garmin-viz/cert.pem -noout -fingerprint -sha256`, then trust it. Android 10 or newer.
The app is not on the Play Store and has not been tested on a real phone yet.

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

## Race predictions
The "Prédictions" tab estimates 5 km, 10 km and half-marathon times in two ways:
- **Conservative** (Riegel): extrapolated from your best recorded 3, 5 and 10 km efforts.
- **Potential** (Daniels): the time matching the median VO2max (heart rate + pace) of your last 5 runs.

Predictions beyond your longest run are fragile.

## Running
    ./lancer.sh        # repairs .venv if needed, syncs, starts the app and opens the browser
    ./arreter.sh       # stops the app

With `lancer.sh`, the server stops by itself about 20 seconds after you close the browser tab
(`GARMIN_VIZ_KEEP=1 ./lancer.sh` disables this). If you change the code while the app runs, restart it.

The app opens at http://localhost:8501.

Without the scripts, with the environment activated:

    python download.py      # sync (optional)
    streamlit run app.py    # dashboard (`python app.py` does not work); Ctrl+C to stop

`installer.sh` creates the launcher. If you move the folder, run it again.

## Demo with Docker
The image contains only **synthetic data** generated by `demo/make_demo.py`: no Garmin credentials,
no personal data, no sync.

    docker build -t garmin-viz-demo .
    docker run --rm -p 127.0.0.1:8501:8501 garmin-viz-demo

Then open http://localhost:8501. Without Docker:

    python demo/make_demo.py
    GARMIN_VIZ_DATA=demo_data GARMIN_VIZ_DEMO=1 streamlit run app.py

## Tests
    pip install -r requirements-dev.txt
    pytest

GitHub Actions runs the tests and builds the Docker image on every push to `main` and on pull requests.

## Project layout
- `app.py`: Streamlit interface
- `garmin_viz/predictions.py`: race time predictions
- `tests/`: pytest tests; `demo/`: synthetic data generator
- `garmin_viz/loader.py`: reads FIT/GPX files into a DataFrame
- `garmin_viz/stats.py`, `plots.py`, `vo2max.py`: computations and charts
- `garmin_viz/terrain.py`: 3D MapLibre map (AWS terrain, Esri/OSM/OpenTopoMap base maps)
- `download.py`: Garmin Connect sync; `extract_export.py`: extraction from the full export
- `installer.sh`, `lancer.sh`, `arreter.sh`, `veille.sh`: install, start, stop, auto-stop on tab close; `common.sh`: helpers shared by the scripts (Linux and macOS)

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

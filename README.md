# Album Tag Editor

A simple web application for editing album-level tags in your MPD music library.

## Setup

### Quick Setup

```bash
./setup.sh
```

### Manual Setup

```bash
# Create virtual environment
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

## Running

```bash
# Activate virtual environment (if not already activated)
source venv/bin/activate

# Run the application (default port 5001)
python app.py

# Or specify a custom port
python app.py 8080

# Or use environment variable
PORT=8080 python app.py
```

The server will start on `http://0.0.0.0:5001` by default.
Set `FLASK_DEBUG=1` to enable Flask debug mode.

## Usage

Access the application with URL parameters:

```
http://localhost:5001/?album=Advent%20Cantatas&albumartist=Collegium%20vocale%2C%20Philippe%20Herreweghe
```

### Features

- Searches MPD for albums by album name and album artist
- Displays all tracks in the album
- Handles multi-disc albums automatically
- Edit album-level tags:
  - Album
  - Album Artist
  - Genre
  - Composer
  - Conductor
  - Disc Number (optional)
- Updates tags in actual music files (FLAC, MP3, M4A/MP4)
- **Special CUE file handling:**
  - Automatically detects CUE sheet virtual tracks
  - Updates CUE file metadata once per album (not per track)
  - Updates TITLE, PERFORMER, REM GENRE, and REM CONDUCTOR fields
- Automatically updates MPD database after editing

## CUE File Support

The application automatically handles albums stored as single FLAC files with CUE sheets:

- **Detection**: Tracks with paths like `album/CDImage.cue/track0001` are recognized as CUE-based
- **Efficient Updates**: The CUE file is updated once, not once per track
- **Metadata Mapping**:
  - Album → `TITLE` in CUE file
  - Album Artist → `PERFORMER` in CUE file
  - Genre → `REM GENRE` in CUE file
  - Composer → `REM COMPOSER` in CUE file
  - Conductor → `REM CONDUCTOR` in CUE file
  - Disc → `REM DISC` in CUE file

When you edit an album with CUE tracks, all tracks in the same CUE file are updated together by modifying the single CUE file metadata.

## Configuration

Configuration is now environment-driven and validated at startup.

- `MYMPD_API_URL` - myMPD JSON-RPC endpoint
- `MUSIC_BASE_PATH` - Base path where music files are stored (default: `/Volumes/Multimedia/Music/clean`)
- `PORT` - Web server port (default: `5001`, also overridable via CLI arg)
- `FLASK_DEBUG` - Enable Flask debug mode when set to `1`
- `FLASK_SECRET_KEY` - Override the default session secret
- `LASTFM_API_KEY` - Optional Last.fm API key
- `DISCOGS_TOKEN` - Optional Discogs token
- `SPOTIFY_CLIENT_ID` / `SPOTIFY_CLIENT_SECRET` - Optional Spotify credentials

Example:

```bash
export MYMPD_API_URL="http://192.168.1.5:8081/api/default"
export MUSIC_BASE_PATH="/Volumes/Multimedia/Music/clean"
export FLASK_SECRET_KEY="replace-me"
python app.py
```

If required settings are invalid, the app exits at startup with a clear configuration error.

## Diagnostics

- Each request now gets a request ID, shown in the UI path-health panel and written to the server logs.
- Tag/artwork operations also get an operation ID in both the session log and server log output.
- The UI shows base-path and album-folder health so mount, path, and permission issues are visible before a write fails.

## Requirements

- Python 3.x
- MPD server
- netcat (nc) command-line tool

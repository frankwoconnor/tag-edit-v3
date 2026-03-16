# CUE File Implementation Summary

## Problem

Some albums in the MPD music database are stored as single FLAC files with CUE sheets. MPD presents these as virtual tracks (e.g., `CDImage.cue/track0001`), but the actual file structure is:
- One FLAC file (e.g., `CDImage.flac`)
- One CUE file (e.g., `CDImage.cue`) containing all metadata

Attempting to update tags on individual virtual tracks would fail because those files don't exist as separate entities.

## Solution

Implemented automatic CUE file detection and handling:

### 1. Detection (app.py:122-124)
```python
def is_cue_track(file_path):
    """Check if this is a CUE sheet virtual track"""
    return '.cue/' in file_path
```

### 2. CUE File Path Extraction (app.py:127-134)
```python
def get_cue_file_path(mpd_file):
    """Extract the CUE file path from a virtual track path"""
    # Path format: "dir/CDImage.cue/track0001"
    # We need: "dir/CDImage.cue"
    if '.cue/' in mpd_file:
        cue_path = mpd_file.split('.cue/')[0] + '.cue'
        return cue_path
    return None
```

### 3. CUE File Metadata Update (app.py:137-218)

The `update_cue_file()` function:
- Reads the CUE file
- Updates metadata fields:
  - `TITLE` → Album name
  - `PERFORMER` → Album artist
  - `REM GENRE` → Genre
  - `REM COMPOSER` → Composer
  - `REM CONDUCTOR` → Conductor
  - `REM DISC` → Disc number
- Writes back the modified CUE file
- Only updates file-level metadata (not per-track fields)

### 4. Intelligent File Grouping (app.py:369-409)

When processing an update request:
1. Separate CUE tracks from regular files
2. Group CUE tracks by their parent CUE file
3. Update each CUE file only once (not once per track)
4. Handle regular files normally

## Example CUE File Format

**Before Update:**
```
REM CONDUCTOR "Collegium vocale, Philippe Herreweghe"
REM DISC 1
REM COMMENT "ExactAudioCopy v1.0b3"
PERFORMER "Collegium vocale, Philippe Herreweghe"
TITLE "Advent Cantatas BWV 36, 61, 62"
REM DATE 1997
REM GENRE "Classical"
FILE "CDImage.flac" WAVE
  TRACK 01 AUDIO
    TITLE "First Track"
    PERFORMER "Artist Name"
    INDEX 01 00:00:00
```

**After Update (album: "New Album", artist: "New Artist", genre: "Baroque"):**
```
REM CONDUCTOR "Collegium vocale, Philippe Herreweghe"
REM DISC 1
REM COMMENT "ExactAudioCopy v1.0b3"
PERFORMER "New Artist"
TITLE "New Album"
REM DATE 1997
REM GENRE "Baroque"
FILE "CDImage.flac" WAVE
  TRACK 01 AUDIO
    TITLE "First Track"
    PERFORMER "Artist Name"
    INDEX 01 00:00:00
```

## Benefits

1. **Efficiency**: Updates CUE file once instead of failing on each virtual track
2. **Correctness**: Actually modifies the metadata source that MPD reads
3. **Transparency**: User doesn't need to know if an album uses CUE files
4. **Mixed Support**: Handles albums with both CUE and regular files

## Testing

Created comprehensive tests:
- `test_cue_handling.py` - Unit tests for CUE detection and updates
- `test_cue_integration.py` - Integration tests for the full update flow
- All tests passing ✅

## Usage

No special steps required - CUE handling is automatic:
1. User searches for and displays an album (CUE or regular)
2. User edits album tags in the web form
3. App detects CUE tracks and updates the CUE file
4. MPD database is refreshed
5. Changes appear in MPD immediately

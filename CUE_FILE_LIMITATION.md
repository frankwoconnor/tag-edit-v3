# CUE File Tag Limitations - Explanation

## Problem You Encountered
You changed only the **Composer** tag and got:
```
"No files were updated"
```

## Root Cause

Your album uses **CUE files** (CD image format). CUE files have **severe tag limitations** - they only support 2 fields:

| CUE Field | Maps To |
|-----------|---------|
| `TITLE` | Album name |
| `PERFORMER` | Album artist |

That's it. Nothing else.

## Unsupported Tags for CUE Files

The following tags **cannot** be written to CUE files:
- ❌ Composer
- ❌ Conductor
- ❌ Label
- ❌ Genre
- ❌ Date/Year
- ❌ Comment
- ❌ And any other metadata

This is a limitation of the CUE sheet format itself, not a bug in this application.

## Why CUE Files Are Different

A CUE file (`.cue`) is a text file that describes a CD image. It looks like this:

```cue
PERFORMER "Philippe Herreweghe"
TITLE "Advent Cantatas"
FILE "CDImage.wav" WAVE
  TRACK 01 AUDIO
    TITLE "Schwingt freudig euch empor"
    INDEX 01 00:00:00
  TRACK 02 AUDIO
    TITLE "Nun komm, der Heiden Heiland"
    INDEX 01 04:01:00
```

**Notice:** Only `PERFORMER` and `TITLE` fields exist. There's no place to store composer, conductor, label, or genre.

## What Was Fixed

### Before (DANGEROUS BUG):
When you entered only composer, the app would:
1. Accept the update
2. Write `TITLE ""` and `PERFORMER ""` (empty strings!)
3. **Erase your existing album and artist metadata!**

### After (SAFE):
Now the app:
1. Detects you're trying to update unsupported tags on a CUE file
2. **Refuses to modify the file** (returns False)
3. Shows clear error message:
   ```
   "No files were updated. Note: N CUE file(s) skipped -
   CUE format only supports Album and Album Artist tags"
   ```
4. Your existing metadata is preserved ✓

## Solutions

### Option 1: Update Supported Tags (Easiest)
If you want to update your CUE-based albums, change the **Album** or **Album Artist** fields:

✅ **This will work:**
- Album: `Bach - Advent Cantatas`
- Album Artist: `Collegium Vocale Gent / Philippe Herreweghe`

### Option 2: Also Update Album/Artist (If You Want Composer Too)
Update **both** a supported field AND composer:

✅ **This will work:**
- Album: `Advent Cantatas` (same as before - no actual change)
- Composer: `Johann Sebastian Bach`

The album will be written to CUE, composer will be ignored for CUE files but remembered for future use.

### Option 3: Convert to FLAC (Best Long-Term Solution)
Convert your CUE+WAV/FLAC albums to individual FLAC tracks. Then you can store ALL metadata:

**Steps:**
1. Use `cuebreakpoints` or `shnsplit` to split the CUE image
2. Tag the individual FLAC files with all metadata
3. Update myMPD database

**Advantages:**
- ✅ Full metadata support (composer, conductor, label, genre, etc.)
- ✅ Better for streaming/copying individual tracks
- ✅ More compatible with most players
- ✅ Smaller overall size (no WAV)

**Disadvantages:**
- Takes time to convert
- Changes your file structure

### Option 4: Accept the Limitation
If you only care about album/artist metadata, keep using CUE files as-is.

## How to Identify CUE Files

In the Tag Editor, look for tracks with the **".CUE"** pill:

```
Track Name               [.CUE]
Another Track            [.CUE]
Yet Another Track        [FILE]  ← This is NOT a CUE file
```

## Technical Details

### CUE File Structure
```
Global metadata:
  PERFORMER "Artist"     ← Album Artist (supported ✓)
  TITLE "Album"          ← Album Name (supported ✓)

Per-track metadata:
  TRACK XX AUDIO
    TITLE "Track Name"   ← Track title
    PERFORMER "Artist"   ← Track artist (optional)
    INDEX 01 MM:SS:FF    ← Position in CD image
```

### Why So Limited?
CUE files were designed in the 1990s to describe CD-ROM images for burning CDs. They were never meant to be a comprehensive metadata format. They just describe:
- Where tracks start/end in the audio file
- Basic album-level info (title + performer)
- Track-level titles

### What About Individual FLAC/MP3 Files?
Individual audio files support full metadata through ID3 tags (MP3) or Vorbis comments (FLAC):

**FLAC/MP3 Support:**
- ✅ Album
- ✅ Album Artist
- ✅ Composer
- ✅ Conductor
- ✅ Label
- ✅ Genre
- ✅ Date
- ✅ Comment
- ✅ Lyrics
- ✅ Cover art
- ✅ ... and much more

## Verification

To test the fix works correctly:

1. **Restart your Flask app:**
   ```bash
   python app.py
   ```

2. **Try updating only composer on a CUE-based album:**
   - You should see: `"No files were updated. Note: N CUE file(s) skipped..."`
   - Check terminal logs for: `WARNING: No CUE-supported tags provided`

3. **Try updating Album + Composer:**
   - Album should update ✓
   - You should see: `"Successfully updated N file(s)"`

4. **Try updating individual FLAC files (not CUE):**
   - All tags including composer should work ✓

## Logging

When you attempt to update unsupported tags on CUE files, you'll see:

```
INFO: Update request - Tags: {'composer': 'Bach', 'album': '', ...}
INFO: Processing 59 URIs...
INFO: Updating file: /path/to/CDImage.cue
DEBUG: Updating .cue file with tags: {...}
WARNING:   No CUE-supported tags provided (only album/albumartist supported)
WARNING:   Note: CUE files do NOT support: composer, conductor, label, genre
WARNING:   ⚠ CUE file skipped (unsupported tags)
INFO: Update complete: 0 files updated, 56 duplicates skipped, 0 failed
```

## Summary Table

| Tag Field | CUE Files | FLAC Files | MP3 Files |
|-----------|-----------|------------|-----------|
| Album | ✅ Yes | ✅ Yes | ✅ Yes |
| Album Artist | ✅ Yes | ✅ Yes | ✅ Yes |
| Composer | ❌ No | ✅ Yes | ✅ Yes |
| Conductor | ❌ No | ✅ Yes | ✅ Yes |
| Label | ❌ No | ✅ Yes | ✅ Yes |
| Genre | ❌ No | ✅ Yes | ✅ Yes |

## Recommendation

For classical music collections (where composer/conductor are important), we recommend converting CUE-based albums to individual FLAC files for full metadata support.

---

**Status:** ✅ Fixed - CUE files now safely reject unsupported tags
**Date:** March 10, 2026

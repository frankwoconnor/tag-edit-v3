# Unified Tag Scheme Refactoring

## What Changed

Merged `TAG_SCHEME` and `CUE_MAP` into a single unified structure that serves as the single source of truth for all tag metadata across all formats (CUE/FLAC/MP3/UI).

## Benefits

### 1. Single Source of Truth
- One place to add/modify/remove tags
- No risk of CUE_MAP and TAG_SCHEME getting out of sync
- Reduced code duplication

### 2. Dynamic UI
- UI automatically shows all tags defined in TAG_SCHEME
- Add a tag to TAG_SCHEME → it appears in the UI automatically
- Remove a tag → it disappears from the UI

### 3. Automatic Format Support
- Each tag specifies its mapping for all formats:
  - `flac`: Vorbis comment name
  - `mp3`: ID3 frame class
  - `cue`: Command, whether it's a REM, and quoting rules
- If a format doesn't support a tag, just omit that key

### 4. New Tags Added
- **disc**: Disc number (FLAC: DISCNUMBER, MP3: TPOS, CUE: REM DISC)
- **work**: Musical work (FLAC: WORK, MP3: TIT1, CUE: REM WORK)
- Both automatically appear in the UI now!

## Structure

```python
TAG_SCHEME = {
    "tag_key": {
        "display_name": "Human-Readable Name",  # Shown in UI
        "flac": "VORBIS_COMMENT_NAME",         # FLAC tag name
        "mp3": ID3FrameClass,                   # ID3 frame class (TALB, TPE2, etc.)
        "cue": {                                 # Optional: only for CUE-supported tags
            "cmd": "COMMAND",                    # CUE command (TITLE, PERFORMER, etc.)
            "is_rem": True/False,               # Whether it's a REM command
            "quoted": True/False                # Whether value should be quoted
        }
    }
}
```

## Example: Adding a New Tag

To add a new tag (e.g., "catalog"):

```python
"catalog": {
    "display_name": "Catalog Number",
    "flac": "CATALOGNUMBER",
    "mp3": TXXX,  # User-defined text frame
    "cue": {"cmd": "CATALOG", "is_rem": True, "quoted": True}
},
```

That's it! The tag will now:
- ✅ Appear in the UI form
- ✅ Write to FLAC files
- ✅ Write to MP3 files
- ✅ Write to CUE files
- ✅ Be included in bulk updates

## Code Changes

### 1. Unified TAG_SCHEME (app.py:16-83)
- Merged all tag definitions into single structure
- Added `cue` nested dict for CUE-supported tags
- Added new tags: `disc`, `work`

### 2. CUE Update Logic (app.py:117-152)
- Changed from `CUE_MAP.items()` to `TAG_SCHEME.items()`
- Added check: `if "cue" not in tag_config: continue`
- Access CUE config via: `tag_config["cue"]`

### 3. MP3 Update Logic (app.py:160-172)
- Simplified to handle all standard ID3 frames generically
- Special case only for COMM frames (comment/discid)
- Now supports TDRC, TPOS, TIT1 automatically

### 4. FLAC Update Logic (app.py:154-158)
- No changes needed - already generic

## Testing

All 21 tests pass:
```bash
python -m pytest test_app.py -v
# 21 passed in 0.18s
```

## What's Now in the UI

The UI form will show these fields (in order):
1. Album
2. Album Artist
3. Composer
4. Conductor
5. Label
6. Genre
7. Date
8. **Disc** ⭐ NEW
9. Disc ID
10. **Work** ⭐ NEW
11. Comment

## Notes

- **WORK vs WORD**: Fixed typo - it's "WORK" not "WORD" in CUE files
- **MP3 Work Tag**: Uses TIT1 (Content group description) - standard for classical works
- **MP3 Disc Tag**: Uses TPOS (Part of a set) - standard disc number frame
- All tags gracefully handle missing format support (e.g., if you don't define `cue`, it just won't write to CUE files)

## Migration Path

No migration needed! The refactoring is backward-compatible:
- Existing CUE files will be updated correctly
- Existing FLAC/MP3 files will be updated correctly
- UI continues to work as before, just with 2 new fields

## Future Enhancements

Easy to add now:
- `arranger`: Arranger name
- `lyricist`: Lyricist name
- `publisher`: Publisher name
- `isrc`: ISRC code
- `barcode`: Barcode/UPC

Just add to TAG_SCHEME and they automatically work everywhere!

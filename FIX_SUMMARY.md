# myMPD API Integration Fix - Summary

## Problem
The application was failing when trying to retrieve tracks for a selected album with the error:
```
ERROR: myMPD API Error: {'method': 'GENERAL_API_UNKNOWN', 'facility': 'general', 'severity': 'error', 'message': 'Invalid API request'}
```

## Root Causes Identified

### 1. **Incorrect Expression Syntax**
The MPD search expression syntax requires each comparison to be wrapped in its own parentheses.

**❌ Wrong:**
```python
'(Album == "value1" AND AlbumArtist == "value2")'
```

**✓ Correct:**
```python
'((Album == "value1") AND (AlbumArtist == "value2"))'
```

### 2. **Wrong API Method**
Initially tried `MYMPD_API_DATABASE_SONG_LIST` which doesn't exist.

**✓ Correct Method:** `MYMPD_API_DATABASE_SEARCH`

### 3. **Field Name Case Mismatch**
- API returns: `uri` (lowercase)
- Template expects: `Uri` (uppercase)

Without transformation, the template couldn't access track URIs.

### 4. **Unsupported Fields**
The `AlbumArtist` field in the song list request caused API rejection in some cases.

## Changes Made

### File: `app.py:108-125`

**Before:**
```python
expr = f'(Album == "{sel_album}" AND AlbumArtist == "{sel_artist}")'
params = {
    "expression": expr,
    "fields": ["Title", "Artist", "Uri", "Album", "AlbumArtist"],
    ...
}
data = mympd_request("MYMPD_API_DATABASE_SONG_LIST", params)
tracks = data.get("result", {}).get("data", []) if data else []
```

**After:**
```python
expr = f'((Album == "{sel_album}") AND (AlbumArtist == "{sel_artist}"))'
params = {
    "expression": expr,
    "fields": ["Title", "Artist", "Uri", "Album"],  # Removed AlbumArtist
    ...
}
data = mympd_request("MYMPD_API_DATABASE_SEARCH", params)
tracks = data.get("result", {}).get("data", []) if data else []

# Transform lowercase 'uri' to uppercase 'Uri' for template compatibility
for track in tracks:
    if 'uri' in track and 'Uri' not in track:
        track['Uri'] = track['uri']
```

### File: `app.py:125-129`

**Before:**
```python
album_info = {
    "album": tracks[0].get("Album", ""),
    "albumartist": tracks[0].get("AlbumArtist", ""),
    "genre": tracks[0].get("Genre", "")
}
```

**After:**
```python
album_info = {
    "album": sel_album,
    "albumartist": sel_artist,
    "genre": tracks[0].get("Genre", "")
}
```

Uses query parameters instead of trying to extract from API response (since AlbumArtist isn't in the fields list).

## Testing

### Unit Tests: `test_app.py`
✓ All 21 tests passing

### Integration Tests: `test_mympd_integration.py`
Created tests to verify:
- ✓ MYMPD_API_DATABASE_ALBUM_LIST works
- ✓ MYMPD_API_DATABASE_SEARCH with correct syntax works
- ✓ AlbumArtist field causes rejection (as expected)

### End-to-End Test: `test_end_to_end.py`
Complete workflow test:
1. ✓ Search for albums
2. ✓ Select album for editing
3. ✓ Retrieve 59 tracks successfully
4. ✓ Verify track data has required fields
5. ✓ CUE file detection working

## Test Results
```
END-TO-END TEST PASSED
Album: Advent Cantatas
Artist: Collegium vocale, Philippe Herreweghe
Tracks: 59
Expression syntax: ((Album == "...") AND (AlbumArtist == "..."))
API Method: MYMPD_API_DATABASE_SEARCH
Field case: uri (lowercase)
```

## Key Learnings

### myMPD API Expression Syntax Rules
1. Each comparison must be wrapped: `(field == "value")`
2. Compound expressions need outer wrapper: `((field1 == "v1") AND (field2 == "v2"))`
3. Use `=~` for regex matching, `==` for exact matching

### Field Handling
1. API returns fields regardless of `fields` parameter request
2. Field names are lowercase in API response (`uri`, not `Uri`)
3. Some fields like `AlbumArtist` may not be available in song search results
4. `AlbumArtist` in album lists is returned as an array: `["Artist Name"]`

### Best Practices
1. Always use correct expression syntax with nested parentheses
2. Transform field names if template expects different case
3. Use minimal field sets to avoid API rejection
4. Extract array elements when needed (e.g., `AlbumArtist[0]`)

## Files Modified
- ✅ `app.py` - Fixed API call and field handling
- ✅ `test_app.py` - Updated unit tests
- ✅ `test_mympd_integration.py` - Added integration tests
- ✅ `test_end_to_end.py` - Created workflow test

## Verification Steps
1. Run unit tests: `pytest test_app.py -v` ✓
2. Run integration tests: `pytest test_mympd_integration.py -v -s` ✓
3. Run end-to-end test: `python test_end_to_end.py` ✓
4. Start Flask app and test manually in browser

## Next Steps
Please restart your Flask application and test the album editing workflow:
1. Search for an album
2. Click "Edit" on an album
3. Verify tracks are displayed
4. Verify CUE/FILE tags are shown correctly
5. Make tag edits and save

The error should now be resolved!

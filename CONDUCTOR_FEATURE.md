# Conductor Tag Feature

## Overview

Added a separate conductor tag field to the application, distinct from the composer field. This allows proper attribution for classical music where the conductor and composer are different people.

## Implementation

### Frontend (templates/album.html)

Added conductor input field after the composer field:
```html
<div class="form-group">
    <label for="conductor">Conductor:</label>
    <input type="text" id="conductor" name="conductor" value="{{ album_info.conductor }}">
</div>
```

### Backend Changes

#### 1. MPD Protocol Parsing (app.py)
- Added parsing for `Conductor:` field from MPD responses
- Added conductor to track defaults

#### 2. View Route (app.py:index)
- Added `conductor` to `album_info` dictionary
- Extracted from first track (like other album-level fields)

#### 3. Update Route (app.py:update)
- Extracts `conductor` from form data
- Adds to tags dictionary for file updates

### File Format Support

#### FLAC Files
```python
audio['conductor'] = tags.get('conductor', '')
```
- Uses standard Vorbis comment `conductor` tag
- Widely supported by FLAC players

#### MP3 Files (ID3v2)
```python
audio.tags.add(TPE3(encoding=3, text=tags.get('conductor', '')))
```
- Uses `TPE3` frame (Conductor/performer refinement)
- Standard ID3v2 frame for conductor
- Added `TPE3` to imports

#### MP4/M4A Files
```python
audio['----:com.apple.iTunes:CONDUCTOR'] = tags.get('conductor', '').encode('utf-8')
```
- Uses iTunes custom tag format
- Stored as `----:com.apple.iTunes:CONDUCTOR`
- Requires UTF-8 encoding

#### CUE Files
```
REM COMPOSER "J.S. Bach"
REM CONDUCTOR "Philippe Herreweghe"
```
- **Composer** → `REM COMPOSER`
- **Conductor** → `REM CONDUCTOR`
- Now properly separated (was previously conflated)

## Key Changes from Previous Implementation

### Before:
- Single "Composer" field
- CUE files: Composer field mapped to `REM CONDUCTOR`
- No way to specify both composer and conductor

### After:
- Separate "Composer" and "Conductor" fields
- CUE files:
  - Composer → `REM COMPOSER`
  - Conductor → `REM CONDUCTOR`
- Proper support for classical music attribution

## Use Cases

### Classical Music
```
Composer: Johann Sebastian Bach
Conductor: Philippe Herreweghe
```

### Orchestral Recordings
```
Composer: Ludwig van Beethoven
Conductor: Herbert von Karajan
```

### Modern Classical
```
Composer: John Williams
Conductor: John Williams
```
(Can set both to same person if composer conducts their own work)

## MPD Integration

MPD natively supports the `Conductor` tag in its database. When files are tagged with conductor information:

1. MPD reads and indexes the conductor tag
2. Search by conductor: `find Conductor "Philippe Herreweghe"`
3. Display in clients that support conductor metadata

## Technical Details

### Tag Names by Format

| Format | Tag Name | Type |
|--------|----------|------|
| FLAC | `conductor` | Vorbis Comment |
| MP3 | `TPE3` | ID3v2 Frame |
| MP4/M4A | `----:com.apple.iTunes:CONDUCTOR` | iTunes Custom |
| CUE | `REM CONDUCTOR` | CUE Sheet Comment |

### Optional Field

Like other non-required fields (genre, composer), conductor is optional:
- Empty field = no update to existing tag
- With value = updates conductor tag
- Preserves existing conductor if not provided

### Backward Compatibility

Existing CUE files with `REM CONDUCTOR` will:
- Display in the conductor field (not composer)
- Be updated correctly when modified
- Maintain proper mapping

## Testing

Tested with:
- ✅ Form submission with conductor value
- ✅ MPD protocol parsing
- ✅ All file format handlers
- ✅ CUE file updates
- ✅ Empty conductor field handling

## Documentation Updates

- ✅ README.md - Added conductor to features
- ✅ CUE_FILE_IMPLEMENTATION.md - Updated metadata mapping
- ✅ This file - Complete feature documentation

## Benefits

1. **Proper Attribution**: Composer and conductor properly separated
2. **Classical Music**: Essential for classical music metadata
3. **MPD Native**: Uses MPD's native conductor support
4. **Universal**: Works across all supported file formats
5. **Standards-Compliant**: Uses standard tag names for each format

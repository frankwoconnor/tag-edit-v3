# Disc Number Editing Feature

## Overview

Added the ability to edit disc numbers for all tracks in an album through the web interface.

## Implementation

### Frontend (templates/album.html)

Added a disc number input field to the edit form:
- Shows current disc number for single-disc albums
- Shows empty field for multi-disc albums (with helpful message)
- Optional field - only updates if a value is provided
- Includes contextual help text for multi-disc albums

### Backend (app.py)

**1. View Route**
- Added `disc` to `album_info` dictionary
- For multi-disc albums, shows empty string (allows user to set a specific disc)
- For single-disc albums, shows the disc number from first track

**2. Update Route**
- Extracts `disc` from form data
- Adds to tags dictionary
- Only applies if disc field is not empty

**3. File Format Support**

#### FLAC Files
- Updates `discnumber` tag
- Standard Vorbis comment field

#### MP3 Files (ID3)
- Updates `TPOS` (Part Of Set) frame
- Standard ID3v2 disc number field

#### MP4/M4A Files
- Updates `disk` tag
- Stored as tuple: (disc_number, total_discs)
- Sets disc_number with 0 for total_discs

#### CUE Files
- Updates `REM DISC` field
- Updates or adds field as needed
- Standard CUE sheet disc indicator

## Usage

### Single Disc Album
1. Field shows current disc number (usually "1")
2. Change if needed or leave as-is
3. Updates all tracks to specified disc number

### Multi-Disc Album
1. Field shows empty (since tracks have different disc numbers)
2. Warning message explains setting will apply to ALL tracks
3. Use case: Renumber all tracks to a specific disc
4. Leave empty to preserve existing disc numbers

### Examples

**Fix missing disc numbers:**
- Disc field: Enter "1"
- Result: All tracks get disc number 1

**Renumber disc:**
- Disc field: Enter "2"
- Result: All tracks changed to disc number 2

**Keep existing:**
- Disc field: Leave empty
- Result: Disc numbers unchanged

## Testing

Created `test_disc_editing.py` with comprehensive tests:
- ✅ CUE file disc updates
- ✅ Empty disc field handling (preserves existing)
- ✅ Disc field addition when missing
- ✅ All file format handlers include disc support

## Technical Notes

### Optional Field Behavior
- Empty or missing disc field is ignored
- Existing disc numbers are preserved
- Only updates when user explicitly provides a value

### Multi-Disc Warning
The UI warns users that setting a disc number on a multi-disc album will apply to ALL tracks. This is intentional for use cases like:
- Splitting a multi-disc album into single discs
- Fixing incorrect disc numbering
- Consolidating discs

### File Format Specifics

**FLAC/Vorbis Comments:**
```python
audio['discnumber'] = '2'
```

**MP3/ID3:**
```python
audio.tags.add(TPOS(encoding=3, text='2'))
```

**MP4:**
```python
audio['disk'] = [(2, 0)]  # (disc_num, total_discs)
```

**CUE:**
```
REM DISC 2
```

## Benefits

1. **Flexibility**: Can renumber discs or set disc numbers
2. **Safety**: Empty field preserves existing values
3. **Universal**: Works with all supported file formats
4. **CUE-Aware**: Properly handles CUE sheet metadata
5. **User-Friendly**: Clear messaging about multi-disc behavior

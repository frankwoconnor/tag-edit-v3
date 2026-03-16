# Debug Instructions - Track Down UI Issue

## Current Situation

✅ **Tests pass** - The update code works correctly in automated tests
❌ **UI doesn't work** - You see "No files were updated" in the browser

This means the problem is likely with:
- What data the browser is actually sending
- Or how the browser request differs from the test

## What I've Added

### 1. Comprehensive Logging
The app now logs EVERY detail of incoming requests:
- Raw form keys
- All form data
- Parsed tags
- Each URI
- Each file being updated
- Success/failure for each operation

### 2. Better Error Messages
- Shows exactly why files weren't updated
- Distinguishes between CUE limitations vs actual errors

## CRITICAL: Try This NOW

### Step 1: Restart Flask with Clean Logs
```bash
# Kill any existing Flask process
pkill -f "python app.py"

# Start fresh
python app.py
```

### Step 2: Reproduce the Issue
1. Open browser to http://localhost:5001 (or your port)
2. Search for an album (e.g., "Advent")
3. Click "Edit" on a result
4. **Change ONLY the Album Artist field** to something like: `TEST ARTIST`
5. Click "Save Changes to Album"

### Step 3: Check Terminal Immediately

You should see output like this:

```
INFO:__main__:======================================================================
INFO:__main__:RAW FORM DATA RECEIVED:
INFO:__main__:  Form keys: ['album', 'albumartist', 'composer', 'conductor', 'label', 'genre', 'uris[]']
INFO:__main__:  All form data: {...}
INFO:__main__:  Form lists: {...}
INFO:__main__:======================================================================
INFO:__main__:PARSED Tags: {'album': '...', 'albumartist': 'TEST ARTIST', ...}
INFO:__main__:PARSED URI count: 59
INFO:__main__:  First URI: ...
INFO:__main__:  Last URI: ...
INFO:__main__:Has tags check: True
INFO:__main__:Processing 59 URIs...
INFO:__main__:Updating file: /path/to/file.cue
DEBUG:__main__:Updating .cue file with tags: {...}
DEBUG:__main__:  Writing PERFORMER = TEST ARTIST
DEBUG:__main__:  Updated CUE file: album=False, albumartist=True
INFO:__main__:  ✓ Successfully updated
INFO:__main__:Update complete: 3 files updated, 56 duplicates skipped, 0 failed
```

### Step 4: Copy and Send Me the Logs

**COPY EVERYTHING from the terminal** starting from:
```
INFO:__main__:======================================================================
```

Send me the logs and I'll see exactly what's happening.

## Common Issues to Check

### Issue 1: Form Data is Empty
If you see:
```
INFO:__main__:PARSED Tags: {'album': '', 'albumartist': '', ...}
INFO:__main__:Has tags check: False
WARNING:__main__:No tag values provided - returning error
```

**This means:** The form is submitting empty values
**Possible causes:**
- Browser autocomplete is interfering
- JavaScript is clearing fields
- Form validation issue
- Browser caching old version

**Try:**
- Hard refresh (Cmd+Shift+R or Ctrl+Shift+R)
- Clear browser cache
- Try in incognito/private mode
- Try a different browser

### Issue 2: URIs are Empty/Wrong
If you see:
```
INFO:__main__:PARSED URI count: 0
```

**This means:** No track URIs were sent
**Possible causes:**
- Template rendering issue
- JavaScript removing hidden fields

**Try:**
- View page source in browser, search for `uris[]`
- Should see: `<input type="hidden" name="uris[]" value="...">`

### Issue 3: CUE File Limitations
If you see:
```
WARNING:__main__:  No CUE-supported tags provided (only album/albumartist supported)
WARNING:__main__:  ⚠ CUE file skipped (unsupported tags)
```

**This means:** You're trying to update composer/conductor/label/genre on CUE files
**Solution:** Also update album or albumartist (the fields CUE supports)

### Issue 4: File Permission Error
If you see:
```
ERROR:__main__:  ✗ Failed to update: /path/to/file
ERROR:__main__:Write error on /path/to/file: Permission denied
```

**This means:** Can't write to files
**Solution:** Check file permissions

## Test Verification

To verify the code itself works, run:

```bash
python -m pytest test_ui_post_simulation.py -v -s
```

You should see:
```
✅ SUCCESS: Update message found in response
   Message: Successfully updated 1 physical file(s) (2 duplicates skipped)
PASSED
```

If the test passes but UI doesn't work, it's definitely a browser/request issue.

## What to Send Me

Please send:
1. **The full terminal logs** from Step 3 above (from === to ===)
2. **The exact error message** you see in the browser
3. **Which field you changed** (album, albumartist, composer, etc.)
4. **What value you entered**
5. **What type of files** the album uses (check if it shows [.CUE] or [FILE] next to tracks)

## Quick Diagnosis Table

| What You See in Browser | What It Means | Check Logs For |
|-------------------------|---------------|----------------|
| "No tag values provided" | Form sent empty fields | `PARSED Tags: {'album': '', ...}` |
| "No files were updated. Note: CUE file(s) skipped" | Tried to update unsupported tags on CUE | `WARNING: No CUE-supported tags` |
| "No files were updated" (no explanation) | Unknown issue - need logs! | Look for errors in logs |
| "Successfully updated N file(s)" | IT WORKS! | N should be > 0 |

## Expected Behavior

**For CUE Files:**
- Changing **Album or Album Artist**: ✅ Should work
- Changing **Composer, Conductor, Label, Genre**: ❌ Will be skipped (not supported by CUE format)

**For Regular Files (.flac, .mp3):**
- Changing **Any field**: ✅ Should work

---

**IMPORTANT:** The logs will tell us EXACTLY what's wrong. Without the logs, I'm just guessing.

Please try the steps above and send me the complete terminal output!

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


collect_ignore_glob = [
    "test_update.py",
    "test_check_fields.py",
    "test_bulk_update_workflow.py",
    "test_bulk_albumartist_fix.py",
    "test_bulk_update_sort.py",
    "test_album_data.py",
    "test_app_search.py",
    "test_find_method.py",
    "test_mpc.py",
    "test_disc_editing.py",
    "test_cue_handling.py",
    "test_end_to_end.py",
    "test_diagnose_update.py",
    "test_cue_integration.py",
    "test_mpd_search.py",
    "test_new_tags.py",
    "test_mpd_protocol.py",
]

#!/bin/bash

echo "================================"
echo "Final Comprehensive Test"
echo "================================"
echo ""

# Activate venv
source venv/bin/activate

echo "1. Testing MPD protocol connection..."
python tests/test_mpd_protocol.py
if [ $? -ne 0 ]; then
    echo "❌ MPD protocol test FAILED"
    exit 1
fi

echo ""
echo "2. Testing app search functionality..."
python tests/test_app_search.py
if [ $? -ne 0 ]; then
    echo "❌ App search test FAILED"
    exit 1
fi

echo ""
echo "3. Testing CUE file handling..."
python tests/test_cue_handling.py
if [ $? -ne 0 ]; then
    echo "❌ CUE file test FAILED"
    exit 1
fi

echo ""
echo "4. Testing CUE integration..."
python tests/test_cue_integration.py
if [ $? -ne 0 ]; then
    echo "❌ CUE integration test FAILED"
    exit 1
fi

echo ""
echo "5. Testing update functionality..."
python tests/test_update.py
if [ $? -ne 0 ]; then
    echo "❌ Update test FAILED"
    exit 1
fi

echo ""
echo "================================"
echo "✅ ALL TESTS PASSED!"
echo "================================"
echo ""
echo "The application is ready to use."
echo ""
echo "To start the server:"
echo "  source venv/bin/activate"
echo "  python app.py 8080"
echo ""
echo "Then visit:"
echo "  http://localhost:8080/?album=Advent%20Cantatas&albumartist=Collegium%20vocale%2C%20Philippe%20Herreweghe"
echo ""

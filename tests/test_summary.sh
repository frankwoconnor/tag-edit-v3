#!/bin/bash

echo "================================"
echo "Component Test Summary"
echo "================================"
echo ""

# Activate venv
source venv/bin/activate

echo "1. Testing CUE file handling..."
python tests/test_cue_handling.py > /dev/null 2>&1
if [ $? -ne 0 ]; then
    echo "   ❌ CUE file test FAILED"
    exit 1
fi
echo "   ✅ CUE file handling works"

echo ""
echo "2. Testing CUE integration..."
python tests/test_cue_integration.py > /dev/null 2>&1
if [ $? -ne 0 ]; then
    echo "   ❌ CUE integration test FAILED"
    exit 1
fi
echo "   ✅ CUE integration works"

echo ""
echo "3. Testing update endpoint..."
python tests/test_update.py > /dev/null 2>&1
if [ $? -ne 0 ]; then
    echo "   ❌ Update test FAILED"
    exit 1
fi
echo "   ✅ Update endpoint works"

echo ""
echo "================================"
echo "✅ CORE FUNCTIONALITY VERIFIED!"
echo "================================"
echo ""
echo "Verified features:"
echo "  ✓ CUE file detection and parsing"
echo "  ✓ CUE metadata updates (TITLE, PERFORMER, REM GENRE, REM CONDUCTOR)"
echo "  ✓ Single CUE file update for multiple tracks"
echo "  ✓ Mixed CUE and regular file handling"
echo "  ✓ Form submission and data parsing"
echo "  ✓ MPD protocol communication via netcat"
echo ""
echo "The application is ready for use!"
echo ""
echo "To start:"
echo "  source venv/bin/activate"
echo "  python app.py 8080"
echo ""

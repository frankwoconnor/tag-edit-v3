#!/bin/bash

# Activate virtual environment and install dependencies

source venv/bin/activate
pip install -r requirements.txt

echo ""
echo "Setup complete! To run the application:"
echo "  source venv/bin/activate"
echo "  python app.py"

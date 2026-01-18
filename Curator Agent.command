#!/bin/bash
# Curator Agent Launcher
# Double-click this file to launch the app

cd "$(dirname "$0")"

# Run the application
python3 -m curator_agent.main

# Keep window open if there's an error
if [ $? -ne 0 ]; then
    echo ""
    echo "Press any key to close..."
    read -n 1
fi

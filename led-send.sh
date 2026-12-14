#!/bin/bash
# Script: led-send.sh
# Version: 1.3.0
# Description: Sends text to the LED matrix via pypixelcolor

# Name of the venv folder
VENV_NAME="led_env"

# 1. Check and activate the virtual environment
if [[ -z "$VIRTUAL_ENV" ]]; then
    if [ -d "$VENV_NAME" ]; then
        source "$VENV_NAME/bin/activate"
    else
        echo "Error: Virtual environment '$VENV_NAME' not found."
        exit 1
    fi
fi

# --- Configuration ---
MAC_ADRESSE="FA:BA:C2:4F:FC:01"
FARBE="000000"
FONT="unifont" #VCR_OSD_MONO"

# --- Input logic ---
# Check whether data is coming in via a pipe (stdin not connected to a terminal)
if [ ! -t 0 ]; then
    TEXT_ZU_SENDEN=$(cat -)
# If there is no pipe, check whether arguments were passed
elif [ $# -gt 0 ]; then
    TEXT_ZU_SENDEN="$*"
else
    echo "Error: No text or command passed."
    echo "Usage: 'cat file.txt | $0' or '$0 \"Hello World\"'"
    exit 1
fi

# Cleanup: remove line breaks for the LED matrix
TEXT_ZU_SENDEN=$(echo "$TEXT_ZU_SENDEN" | tr -d '\n' | tr -d '\r')

echo "Sending (v$VERSION) to $MAC_ADRESSE: '$TEXT_ZU_SENDEN'"

# Call pypixelcolor
pypixelcolor -a "$MAC_ADRESSE" -c send_text "$TEXT_ZU_SENDEN" \
    animation=1 speed=90 bg_color="$FARBE" font="$FONT" font="var_width=true"

#EOF

#!/bin/bash


# Name of the venv folder (adjust here if yours is named differently, e.g. .venv)
VENV_NAME="led_env"

# 1. Check whether the environment is already active
if [[ -n "$VIRTUAL_ENV" ]]; then
    echo "Already in a virtual environment: $VIRTUAL_ENV"
else
    # 2. Check whether the venv folder exists in the current directory
    if [ -d "$VENV_NAME" ]; then
        echo "Activating environment from $VENV_NAME..."
        source "$VENV_NAME/bin/activate"
    else
        echo "Error: No environment '$VENV_NAME' found."
        echo "Do you want to create it with 'python3 -m venv $VENV_NAME'?"
        # Optional: creation could be automated here
    fi
fi

# Here you can start your actual program, e.g.:
# python3 your_script.py




# --- Configuration ---
MAC_ADRESSE="AC:B8:89:3C:67:5B"
FARBE="000000"
FONT="VCR_OSD_MONO"

# --- Input logic ---
# 1. Check whether data is coming in via a pipe (e.g. date | ./led-send.sh)
if [ ! -t 0 ]; then
    TEXT_ZU_SENDEN=$(cat -)
# 2. If there is no pipe, take all arguments (e.g. ./led-send.sh Hello World)
elif [ $# -gt 0 ]; then
    TEXT_ZU_SENDEN="$*"
else
    echo "Error: No text or command passed."
    echo "Usage:"
    echo "  Direct:  $0 Hello World"
    echo "  Command: $0 \$(date +%H:%M)"
    echo "  Pipe:    date | $0"
    exit 1
fi

# Cleanup: remove line breaks (pypixelcolor usually prefers single-line text)
TEXT_ZU_SENDEN=$(echo "$TEXT_ZU_SENDEN" | tr -d '\n')

echo "Sending: '$TEXT_ZU_SENDEN' to $MAC_ADRESSE..."

# The actual pypixelcolor call
pypixelcolor -a "$MAC_ADRESSE" -c send_text "$TEXT_ZU_SENDEN" \
    animation=1 speed=100 bg_color="$FARBE" font="$FONT"
~
~
~

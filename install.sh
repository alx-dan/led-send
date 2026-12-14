#!/bin/bash

# Installation script for led-send.sh
echo "--- Starting installation of led-send ---"

# 1. Install system dependencies
echo "Checking system packages..."
sudo apt-get update && sudo apt-get install -y python3-venv python3-pip bluetooth bluez hcitool

# 2. Set up the virtual environment (matching your VENV_NAME)
VENV_NAME="led_env"
INSTALL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "Creating venv in $INSTALL_DIR/$VENV_NAME..."
python3 -m venv "$INSTALL_DIR/$VENV_NAME"
source "$INSTALL_DIR/$VENV_NAME/bin/activate"

# 3. Install pypixelcolor
echo "Installing pypixelcolor..."
pip install --upgrade pip
pip install pypixelcolor

# 4. Bluetooth scan (optional, to find the MAC address)
echo ""
read -p "Do you want to scan for your matrix's MAC address? (y/n): " do_scan
if [[ "$do_scan" == "y" ]]; then
    echo "Searching for Bluetooth devices..."
    hcitool scan
    echo ""
    echo "Please enter the MAC address you found manually in led-send.sh."
fi

# 5. Set execute permissions
chmod +x "$INSTALL_DIR/led-send.sh"

echo "-------------------------------------------------------"
echo "Installation complete!"
echo "-------------------------------------------------------"

# led-send 🚀

A tool that drastically simplifies using `pypixelcolor`. It automates activation of the Python environment and lets you send text directly from the command line or via pipes.

## ⚡ Installation

1. Clone the repo
2. For Debian & Ubuntu systems, simply
 a. run `./install.sh`.

 b. On CachyOS use `./install-cachy-os.sh`.
 
4. Adjust the MAC address in `led-send.sh`


## Usage

The script automatically detects whether text is passed as an argument or via a pipe.

### As an argument:
./led-send.sh "Hello World"

### Via a pipe:
date +%H:%M | ./led-send.sh

### System status:
echo "CPU Temp: $(vcgencmd measure_temp)" | ./led-send.sh

### Sends the current weather to the matrix :-)
curl wttr.in/Berlin?format=3 | ./led-send.sh 

### To switch the matrix off (dark): 
./led-send.sh " "  



Powered by AI

<a href="https://github.com/o-valo/led-send/raw/refs/heads/main/LED-send-example.mp4">
  <img src="https://github.com/o-valo/led-send/blob/main/images/led-foto-2.png?raw=true" alt="Demo Video" width="200">
</a>
<a href="https://github.com/o-valo/led-send/raw/refs/heads/main/LED-send-example.mp4">
  <img src="https://github.com/o-valo/led-send/blob/main/images/led-foto-1.png?raw=true" alt="Demo Video" width="200">
</a>


<p align="center">
  <video src="https://github.com/o-valo/led-send/raw/refs/heads/main/LED-send-example.mp4" width="600" controls>
    Your browser does not support the video tag.
  </video>
</p>
<BR>
<BR>

![Demo Video](https://github.com/o-valo/led-send/raw/refs/heads/main/LED-send-example.mp4)



<BR>

<BR>
Projects and links:
<BR>
Link:   https://github.com/lucagoc/pypixelcolor   `pypixelcolor` 

Link:   https://github.com/chubin/wttr.in   `Wttr.in`


<BR>

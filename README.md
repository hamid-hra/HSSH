# HSSH - Lightweight SSH Connection Manager

I originally built HSSH as a simple personal script to make my daily SSH connections and server management easier. Over time, it grew with practical features I actually needed—like keeping connections alive during long sessions, handling proxy jumps seamlessly, and using static IDs that don't break when a server is removed. I decided to open-source and share it with the community in hopes that it helps others streamline their workflow just as it did mine.

## ✨ Features

*   **Static IDs:** Servers are assigned persistent numerical IDs. Removing a server won't mess up the IDs of your remaining configurations.
*   **Auto Keep-Alive:** Automatically configures `ServerAliveInterval` and `ServerAliveCountMax` to keep your SSH connections active even after hours of inactivity.
*   **ProxyJump Support:** Easily route your connection through a proxy server (Jump Host).
*   **Custom Identity Files:** Assign specific private keys (`IdentityFile`) for different servers.
*   **Real-Time Ping (`-ls`):** Check the real-time network status and latency of all your saved servers at a glance.
*   **Quick Setup:** Add a server, copy your SSH key, and connect—all in a single command.

## 📋 Prerequisites

*   **Linux/macOS** environment
*   **Python 3.6+**
*   **OpenSSH Client** (`ssh` and `ssh-copy-id`)

*(Note: The deployment script will attempt to automatically install missing dependencies on Debian/Ubuntu-based systems using `apt`).*

## 🚀 Installation

You can install HSSH using our automated deployment script. Just run the following one-liner in your terminal:
```bash
bash <(curl -Ls https://raw.githubusercontent.com/YOUR_USERNAME/hssh/main/deploy.sh)
> **Important:** Make sure to replace `YOUR_USERNAME` in the URL above with your actual GitHub username before running the command or sharing it.

## 📖 Usage

HSSH provides a simple command-line interface. You can interact with your servers using either their **Alias** or their **Static ID**.

### 1. Add and Connect to a New Server
To add a new server, copy your public key, configure settings (like Port, ProxyJump, and IdentityFile), and connect immediately:
bash
hssh username@ip_address
# Example: hssh root@192.168.1.10
# You can also specify a custom port:
hssh root@192.168.1.10 -p 2222

### 2. Connect to a Saved Server
Use the `-c` flag followed by the server's alias or static ID:
bash
hssh -c my-server-alias
# OR use the Static ID:
hssh -c 1

### 3. List All Saved Servers
To view your saved configurations:
bash
hssh -l

### 4. List Servers with Real-Time Ping
To view your saved configurations along with their live network status (latency):
bash
hssh -ls

### 5. Edit a Saved Server
Need to change the IP, port, proxy, or key file? Use the `-e` flag:
bash
hssh -e my-server-alias
# OR use the Static ID:
hssh -e 2

### 6. Remove a Server
To completely remove a server from your SSH configuration:
bash
hssh --remove my-server-alias
# OR use the Static ID:
hssh --remove 3

### 7. Help Menu
To see the quick help menu anytime:
bash
hssh -h

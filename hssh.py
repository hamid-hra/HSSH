#!/usr/bin/env python3

import os
import sys
import subprocess
import socket
import threading
import time
from pathlib import Path

# --- Configuration Paths ---
SSH_DIR = Path.home() / '.ssh'
CONFIG_FILE = SSH_DIR / 'config'

def ensure_ssh_setup():
    SSH_DIR.mkdir(mode=0o700, exist_ok=True)
    if not CONFIG_FILE.exists():
        CONFIG_FILE.touch(mode=0o600)

# --- SSH Config Parser ---
def get_hosts():
    if not CONFIG_FILE.exists():
        return []
    hosts = []
    current = None
    current_id = None
    
    with open(CONFIG_FILE, 'r') as f:
        for line in f:
            line = line.strip()
            
            # Extract custom static ID if available
            if line.startswith('# ID:'):
                current_id = line.split(':', 1)[1].strip()
                continue
                
            if not line or line.startswith('#'): continue
            parts = line.split()
            
            if parts[0].lower() == 'host' and '*' not in parts[1:]:
                if current: hosts.append(current)
                current = {
                    'id': current_id, 'name': parts[1], 'ip': '', 'user': '', 
                    'port': '22', 'proxy': '', 'key': ''
                }
                current_id = None # Reset for next
            elif current:
                key = parts[0].lower()
                val = parts[1] if len(parts) > 1 else ''
                if key == 'hostname': current['ip'] = val
                elif key == 'user': current['user'] = val
                elif key == 'port': current['port'] = val
                elif key == 'proxyjump': current['proxy'] = val
                elif key == 'identityfile': current['key'] = val
    if current:
        hosts.append(current)
        
    # Assign auto-IDs for those missing it (for backward compatibility)
    used_ids = [h['id'] for h in hosts if h['id'] and h['id'].isdigit()]
    next_id = 1
    for h in hosts:
        if not h['id']:
            while str(next_id) in used_ids:
                next_id += 1
            h['id'] = str(next_id)
            used_ids.append(h['id'])
            
    return hosts

def remove_host(target_alias, silent=False):
    if not CONFIG_FILE.exists(): return
    lines = CONFIG_FILE.read_text().splitlines()
    new_lines = []
    skip = False
    found = False
    
    # We also want to remove the `# ID: ` line immediately preceding the host
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.lower().startswith('host '):
            parts = stripped.split()
            if len(parts) > 1 and parts[1] == target_alias:
                skip = True
                found = True
                # Remove preceding ID comment if exists
                if new_lines and new_lines[-1].strip().startswith('# ID:'):
                    new_lines.pop()
            else:
                skip = False
        if not skip:
            new_lines.append(line)
            
    CONFIG_FILE.write_text('\n'.join(new_lines) + '\n')
    if not silent:
        if found:
            print(f"[SUCCESS] Server '{target_alias}' has been removed.")
        else:
            print(f"[ERROR] Server '{target_alias}' not found.")

def save_host(host_id, alias, ip, user, port, proxy="", key=""):
    remove_host(alias, silent=True) # Remove if exists to prevent duplicates
    
    config_block = f"\n# ID: {host_id}\nHost {alias}\n    HostName {ip}\n    User {user}\n    Port {port}\n"
    # Keep-Alive Settings (+2 Hours)
    config_block += "    ServerAliveInterval 60\n"
    config_block += "    ServerAliveCountMax 120\n"
    
    if proxy:
        config_block += f"    ProxyJump {proxy}\n"
    if key:
        config_block += f"    IdentityFile {key}\n"
        
    with open(CONFIG_FILE, 'a') as f:
        f.write(config_block)
    CONFIG_FILE.chmod(0o600)

def resolve_target(target):
    hosts = get_hosts()
    # Try resolving by exact Alias first
    for h in hosts:
        if h['name'] == target:
            return h['name']
    
    # Try resolving by static ID
    for h in hosts:
        if h['id'] == target:
            return h['name']
            
    print(f"[ERROR] Target '{target}' not found (neither as Alias nor as ID).")
    sys.exit(1)

# --- Core Functions ---
def print_row(h, status=None):
    if status is None:
        print(f"[{h['id']:<5}] {h['name']:<15} {h['ip']:<16} {h['port']:<6} {h['user']:<12} {h['proxy']:<15}")
    else:
        color = "\033[32m" if status == "ready" else "\033[31m" if status == "not respond" else "\033[33m"
        reset = "\033[0m"
        print(f"[{h['id']:<5}] {h['name']:<15} {h['ip']:<16} {h['port']:<6} {h['user']:<12} {color}{status:<15}{reset}")

def check_tcp_status(ip, port, result_dict, idx):
    try:
        sock = socket.create_connection((ip, int(port)), timeout=2.0)
        sock.close()
        result_dict[idx] = "ready"
    except Exception:
        result_dict[idx] = "not respond"

def list_hosts(check_status=False):
    hosts = get_hosts()
    if not hosts:
        print("No servers saved yet.")
        return

    # Print Header
    header_extra = "status" if check_status else "proxy/jump"
    print(f"{'[ID]':<7} {'name':<15} {'ip':<16} {'port':<6} {'user':<12} {header_extra}")
    print("-" * 85)

    if not check_status:
        for h in hosts:
            print_row(h)
        return

    statuses = {i: "connecting..." for i in range(len(hosts))}
    threads = []
    
    for i, h in enumerate(hosts):
        t = threading.Thread(target=check_tcp_status, args=(h['ip'], h['port'], statuses, i))
        t.daemon = True
        t.start()
        threads.append(t)

    for i, h in enumerate(hosts):
        print_row(h, statuses[i])

    sys.stdout.write('\033[?25l')
    try:
        while any(t.is_alive() for t in threads):
            time.sleep(0.15)
            sys.stdout.write(f"\033[{len(hosts)}A")
            for i, h in enumerate(hosts):
                sys.stdout.write("\033[K")
                print_row(h, statuses[i])
        
        sys.stdout.write(f"\033[{len(hosts)}A")
        for i, h in enumerate(hosts):
            sys.stdout.write("\033[K")
            print_row(h, statuses[i])
    finally:
        sys.stdout.write('\033[?25h')
        sys.stdout.flush()

def add_and_connect(args):
    user_ip = args[0]
    if '@' not in user_ip:
        print("[ERROR] Invalid format. Use: user@ip")
        sys.exit(1)
        
    user, ip = user_ip.split('@', 1)
    port = '22'
    
    if '-p' in args:
        try:
            port_idx = args.index('-p')
            port = args[port_idx + 1]
        except IndexError:
            print("[ERROR] Port number is missing after -p flag.")
            sys.exit(1)

    key_rsa = SSH_DIR / 'id_rsa'
    key_ed = SSH_DIR / 'id_ed25519'
    if not key_rsa.exists() and not key_ed.exists():
        print("[INFO] No SSH key found. Generating a new ED25519 key...")
        subprocess.run(['ssh-keygen', '-t', 'ed25519', '-f', str(key_ed), '-N', ''], check=True)

    alias = input("Enter a friendly name (alias) [e.g., gpu-srv]: ").strip()
    if not alias:
        print("[ERROR] Alias name cannot be empty!")
        sys.exit(1)

    # Automatically calculate the next available ID
    existing_hosts = get_hosts()
    used_ids = [int(h['id']) for h in existing_hosts if h['id'] and h['id'].isdigit()]
    default_id = str(max(used_ids) + 1) if used_ids else "1"
    
    host_id = input(f"Enter Static ID (Leave blank for {default_id}): ").strip() or default_id
    proxy = input("Enter ProxyJump (Leave blank if none, e.g., user@proxy-server:port): ").strip()
    
    print(f"\nCopying SSH key to {ip} on port {port}. You may be asked for the server password...")
    
    cmd = ['ssh-copy-id', '-p', port, user_ip]
    if proxy:
        cmd = ['ssh-copy-id', '-o', f'ProxyJump={proxy}', '-p', port, user_ip]
        
    try:
        subprocess.run(cmd, check=True)
        print("\n[SUCCESS] SSH Key copied successfully!")
    except subprocess.CalledProcessError:
        print("\n[ERROR] Failed to copy SSH key. Check your password, port, network, or proxy.")
        sys.exit(1)

    save_host(host_id, alias, ip, user, port, proxy)
    print(f"[INFO] Profile '{alias}' saved with ID '{host_id}'.")
    print(f"[INFO] In the future, run: hssh -c {alias} OR hssh -c {host_id}")
    print(f"[INFO] Connecting to {alias} right now...\n")
    time.sleep(1)
    
    os.execlp('ssh', 'ssh', alias)

def edit_host(target):
    alias = resolve_target(target)
    hosts = get_hosts()
    host_data = next((h for h in hosts if h['name'] == alias), None)
    
    if not host_data:
        print(f"[ERROR] Server '{alias}' not found.")
        sys.exit(1)

    print(f"Editing profile: {alias} (ID: {host_data['id']})")
    
    new_id = input(f"Static ID [{host_data['id']}]: ").strip() or host_data['id']
    new_ip = input(f"IP Address [{host_data['ip']}]: ").strip() or host_data['ip']
    new_user = input(f"Username [{host_data['user']}]: ").strip() or host_data['user']
    new_port = input(f"Port [{host_data['port']}]: ").strip() or host_data['port']
    new_proxy = input(f"ProxyJump [{host_data['proxy']}]: ").strip() or host_data['proxy']
    new_key = input(f"IdentityFile [{host_data['key']}]: ").strip() or host_data['key']
    
    save_host(new_id, alias, new_ip, new_user, new_port, new_proxy, new_key)
    print(f"[SUCCESS] Profile '{alias}' updated successfully!")

def connect_host(target):
    alias = resolve_target(target)
    print(f"Connecting to {alias}...")
    os.execlp('ssh', 'ssh', alias)

def show_help():
    print("hssh - SSH Connection Manager (Enhanced)\n")
    print("Usage:")
    print("  hssh user@ip [-p port]   : Copy key, save config (with keep-alive/proxy), and CONNECT")
    print("  hssh -c <alias or ID>    : Connect to a saved server")
    print("  hssh -e <alias or ID>    : Edit a saved server")
    print("  hssh -l                  : List all saved servers")
    print("  hssh -ls                 : List all saved servers with realtime status")
    print("  hssh --remove <alias/ID> : Remove a saved server")
    print("  hssh -h                  : Show this help menu")

# --- Main Logic ---
def main():
    ensure_ssh_setup()
    args = sys.argv[1:]
    
    if not args or '-h' in args or '--help' in args:
        show_help()
        sys.exit(0)

    cmd = args[0]
    
    if '@' in cmd:
        add_and_connect(args)
    elif cmd == '-l':
        list_hosts(check_status=False)
    elif cmd == '-ls':
        list_hosts(check_status=True)
    elif cmd == '-c':
        if len(args) < 2:
            print("[ERROR] Target alias or ID required!")
            sys.exit(1)
        connect_host(args[1])
    elif cmd == '-e':
        if len(args) < 2:
            print("[ERROR] Target alias or ID required!")
            sys.exit(1)
        edit_host(args[1])
    elif cmd == '--remove':
        if len(args) < 2:
            print("[ERROR] Target alias or ID required!")
            sys.exit(1)
        remove_host(resolve_target(args[1]))
    else:
        print(f"[ERROR] Unknown command: {cmd}")
        show_help()

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        sys.stdout.write('\033[?25h')
        print("\nOperation cancelled.")
        sys.exit(1)

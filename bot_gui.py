import tkinter as tk
from tkinter import ttk
import ttkbootstrap as ttk_bs
from ttkbootstrap.constants import *
import subprocess
import threading
import time
import requests
import json
from tkinter import messagebox
from bot import ADBBot
from adb_scanner import ADBScanner

class RouterAPI:
    def __init__(self, base_url="http://192.168.5.1:9000"):
        self.base_url = base_url
    
    def get_devices(self):
        try:
            response = requests.get(f"{self.base_url}/api/devices")
            return response.json()
        except Exception as e:
            print(f"Error getting devices: {e}")
            return {"data": []}
    
    def update_proxy(self, proxy_configs):
        try:
            print(f"Router API - Sending proxy config: {proxy_configs}")
            print(f"Router API - Number of devices in payload: {len(proxy_configs)}")
            response = requests.post(
                f"{self.base_url}/api/update_proxy",
                headers={"Content-Type": "application/json"},
                json=proxy_configs,
                timeout=10
            )
            result = response.json()
            print(f"Router API - Response: {result}")
            return result
        except Exception as e:
            print(f"Error updating proxy: {e}")
            return {"success": False, "message": str(e)}

class ADBDeviceManager:
    def __init__(self, root):
        self.root = root
        self.root.title("🤖 BOT TOKPED ™ALPROJECT™")
        self.root.geometry("1200x700")  # Increased size for better layout
        self.root.minsize(1000, 650)    # Increased minimum size
        self.root.configure(bg='#f0f0f0')  # Light background
        
        # Device data storage
        self.devices_data = []
        self.device_vars = {}  # For checkboxes
        self.device_names = {}  # For custom device names
        self.device_proxy_buttons = {}  # For individual proxy toggle buttons
        self.device_proxy_status = {}  # Track proxy status for each device
        
        # Concurrent execution settings
        self.max_concurrent_workers = 20  # Default: 20 concurrent devices
        
        # Initialize bot with concurrent support
        self.bot = ADBBot(log_callback=self.add_bot_log, max_workers=self.max_concurrent_workers)
        
        # Initialize ADB Scanner
        self.adb_scanner = ADBScanner()
        
        # Initialize Router API for proxy management
        self.router_api = RouterAPI()
        
        self.device_rows = {}  # Store reference to device rows for updates
        self.max_workers = 20  # Initialize max_workers
        # Track proxy connection status
        self.proxy_connected = False
        
        # Create status variables
        self.status_var = tk.StringVar()
        self.status_var.set("Ready")
        
        self.setup_ui()
        self.load_devices()
        
    
    def setup_ui(self):
        """Setup the main user interface"""
        # Configure root
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        
        # Main container with better padding and styling
        main_container = ttk_bs.Frame(self.root, style='Card.TFrame')
        main_container.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        main_container.columnconfigure(0, weight=1)
        main_container.rowconfigure(2, weight=1)  # Content frame gets weight
        
        # URL section (full width)
        self.setup_url_section(main_container)
        
        # Proxy section (full width)
        self.setup_proxy_section(main_container)
        
        # Create two-column layout for device table and bot section
        content_frame = ttk_bs.Frame(main_container, style='Card.TFrame')
        content_frame.grid(row=2, column=0, sticky="nsew", pady=(10, 0))
        content_frame.columnconfigure(0, weight=0, minsize=450)  # Device table - slightly larger
        content_frame.columnconfigure(1, weight=1, minsize=350)  # Right side - flexible
        content_frame.rowconfigure(0, weight=1)
        
        # Device table section (left side)
        self.setup_table_section(content_frame)
        
        # Create right column frame for OTG and BOT sections
        right_column_frame = ttk_bs.Frame(content_frame, style='Card.TFrame')
        right_column_frame.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        right_column_frame.columnconfigure(0, weight=1)
        right_column_frame.rowconfigure(0, weight=0)  # OTG section - fixed height
        right_column_frame.rowconfigure(1, weight=1)  # BOT section gets more space
        
        # OTG section (top of right side)
        self.setup_otg_section(right_column_frame)
        
        # BOT section (bottom of right side)
        self.setup_bot_section(right_column_frame)
        
        # Status section (full width)
        self.setup_status_section(main_container)
    
    def setup_url_section(self, parent):
        """Setup URL section"""
        url_frame = ttk_bs.Labelframe(parent, text="🌐 URL", padding=5)  # Reduced padding
        url_frame.grid(row=0, column=0, sticky="ew", pady=(0, 5))  # Reduced padding
        
        # Configure grid columns for better proportions
        url_frame.columnconfigure(0, weight=0)  # Label column (fixed width)
        url_frame.columnconfigure(1, weight=1)  # Entry column (expandable)
        url_frame.columnconfigure(2, weight=0)  # Button column (fixed width)
        
        # URL label
        url_label = ttk_bs.Label(url_frame, text="Enter URL:", font=('Arial', 8))  # Smaller font
        url_label.grid(row=0, column=0, padx=(0, 5), sticky="w")  # Reduced padding
        
        # URL entry
        self.url_var = tk.StringVar()
        self.url_entry = ttk_bs.Entry(url_frame, textvariable=self.url_var, font=('Arial', 8))  # Smaller font
        self.url_entry.grid(row=0, column=1, padx=(0, 5), sticky="ew")  # Reduced padding
        self.url_entry.bind('<Return>', lambda event: self.open_link())
        
        # Open Link button
        self.open_link_btn = ttk_bs.Button(url_frame, text="🔗 Open url", 
                                          command=self.open_link, width=11)  # Smaller width
        self.open_link_btn.grid(row=0, column=2, sticky="w")
    
    def open_link(self):
        """Open URL in selected devices using am start"""
        # Clear log terlebih dahulu
        self.clear_bot_log()
        
        url = self.url_var.get().strip()
        if not url:
            self.update_status("Please enter a URL", "warning")
            self.add_bot_log("❌ No URL entered")
            return
        
        # Add http:// if no protocol specified
        if not url.startswith(('http://', 'https://')):
            url = 'https://' + url
            self.url_var.set(url)  # Update the field to show the corrected URL
        
        selected_devices = self.get_selected_devices()
        
        if not selected_devices:
            self.update_status("No devices selected for opening URL", "warning")
            self.add_bot_log("❌ No devices selected for opening URL")
            return
        
        self.update_status(f"🌐 Opening URL on {len(selected_devices)} device(s)...", "info")
        self.add_bot_log(f"🌐 Opening URL '{url}' on {len(selected_devices)} device(s)")
        
        def open_url_single_device(device):
            """Open URL on a single device (worker function)"""
            device_id = device['id']
            device_name = device['name']
            
            try:
                # Thread-safe log update
                self.root.after(0, lambda name=device_name: self.add_bot_log(f"🌐 Opening URL on {name}..."))
                
                # Use am start to open URL in browser
                result = subprocess.run([
                    'adb', '-s', device_id, 'shell', 'am', 'start', 
                    '-a', 'android.intent.action.VIEW', 
                    '-d', url
                ], capture_output=True, text=True, timeout=15)
                
                if result.returncode == 0:
                    self.root.after(0, lambda name=device_name: self.add_bot_log(f"✅ {name} URL opened successfully"))
                    return True
                else:
                    error_msg = result.stderr.strip() if result.stderr else "Unknown error"
                    self.root.after(0, lambda name=device_name, err=error_msg: self.add_bot_log(f"❌ {name} URL open failed: {err}"))
                    return False
                    
            except subprocess.TimeoutExpired:
                self.root.after(0, lambda name=device_name: self.add_bot_log(f"⏰ {name} URL open timeout"))
                return False
            except Exception as e:
                self.root.after(0, lambda name=device_name, err=str(e): self.add_bot_log(f"❌ {name} URL open error: {err}"))
                return False
        
        def open_url_thread():
            """Main thread function for concurrent URL opening"""
            from concurrent.futures import ThreadPoolExecutor, as_completed
            
            results = {}
            total_devices = len(selected_devices)
            
            # Use ThreadPoolExecutor for concurrent execution
            with ThreadPoolExecutor(max_workers=min(self.max_concurrent_workers, total_devices)) as executor:
                # Submit all tasks
                future_to_device = {
                    executor.submit(open_url_single_device, device): device 
                    for device in selected_devices
                }
                
                # Collect results as they complete
                completed_count = 0
                
                for future in as_completed(future_to_device):
                    device = future_to_device[future]
                    completed_count += 1
                    
                    try:
                        success = future.result()
                        results[device['id']] = success
                        
                        # Progress logging
                        self.root.after(0, lambda: self.add_bot_log(f"📊 Progress: {completed_count}/{total_devices} devices completed"))
                        
                    except Exception as e:
                        self.root.after(0, lambda err=str(e): self.add_bot_log(f"❌ URL open failed: {err}"))
                        results[device['id']] = False
            
            # Final summary
            success_count = sum(1 for success in results.values() if success)
            failed_count = len(results) - success_count
            
            # Thread-safe status update
            self.root.after(0, lambda: self.add_bot_log(f"📊 URL open operation completed: {success_count} success, {failed_count} failed"))
            self.root.after(0, lambda: self.update_status(f"🌐 URL open completed - {success_count} success, {failed_count} failed", 
                                                         "success" if failed_count == 0 else "warning"))
        
        threading.Thread(target=open_url_thread, daemon=True).start()
    
    def setup_proxy_section(self, parent):
        """Setup proxy configuration section"""
        proxy_frame = ttk_bs.Labelframe(parent, text="🔒 Proxy Configuration", padding=5)  # Reduced padding
        proxy_frame.grid(row=1, column=0, sticky="ew", pady=(0, 5))  # Reduced padding
        
        # Configure grid columns for better layout
        proxy_frame.columnconfigure(1, weight=1)  # Proxy input column (expandable)
        
        # Batch proxy section
        batch_label = ttk_bs.Label(proxy_frame, text="Batch Proxy:", font=('Arial', 8))  # Smaller font
        batch_label.grid(row=0, column=0, padx=(0, 5), sticky="w")  # Reduced padding
        
        self.batch_proxy_var = tk.StringVar()
        self.batch_proxy_entry = ttk_bs.Entry(proxy_frame, textvariable=self.batch_proxy_var, font=('Arial', 8))  # Smaller font
        self.batch_proxy_entry.grid(row=0, column=1, padx=(0, 5), sticky="ew")  # Reduced padding
        self.batch_proxy_entry.insert(0, "192.168.5.119:40000")
        
        # Proxy type dropdown
        self.batch_proxy_type = ttk_bs.Combobox(proxy_frame, values=["HTTP", "SOCKS5"], 
                                               state="readonly", width=8)  # Smaller width
        self.batch_proxy_type.set("SOCKS5")
        self.batch_proxy_type.grid(row=0, column=2, padx=(0, 5), sticky="w")  # Reduced padding
        
        # Single toggle button for Connect/Disconnect  
        self.proxy_toggle_btn = ttk_bs.Button(proxy_frame, text="CONNECT", 
                                             command=self.toggle_proxy_connection, width=10)
        self.proxy_toggle_btn.grid(row=0, column=3, padx=(0, 3), sticky="w")
    
    def toggle_proxy_connection(self):
        """Toggle proxy connection - Connect or Disconnect"""
        if not self.proxy_connected:
            # Currently disconnected, so connect
            self.connect_proxy()
        else:
            # Currently connected, so disconnect
            self.disconnect_proxy()
    
    def connect_proxy(self):
        """Connect proxy configuration to all devices"""
        proxy_string = self.batch_proxy_var.get().strip()
        if not proxy_string:
            messagebox.showwarning("Missing Input", "Please enter proxy string for batch update")
            return
            
        # Get connected devices from router API
        devices_data = self.router_api.get_devices()
        connected_devices = [device for device in devices_data.get("data", []) if device.get("connected", False)]
        
        if not connected_devices:
            messagebox.showwarning("No Devices", "No connected devices found on router")
            return
            
        try:
            parts = proxy_string.split(":")
            if len(parts) >= 2:
                server, port = parts[0], parts[1]
                
                # Initialize username and password as empty (for host:port format)
                username, password = "", ""
                
                # If 4 parts provided, use username and password (for host:port:username:password format)
                if len(parts) >= 4:
                    username, password = parts[2], parts[3]
                
                # Get the selected proxy type
                proxy_type = self.batch_proxy_type.get().lower()
                
                # Create payload with all connected device IPs, excluding 192.168.5.119
                payload = {}
                excluded_count = 0
                
                for device in connected_devices:
                    ip = device.get("ip", "").strip()
                    if ip:
                        # Skip IP 192.168.5.119
                        if ip == "192.168.5.119":
                            excluded_count += 1
                            self.add_bot_log(f"🚫 Skipping proxy configuration for IP: {ip}")
                            continue
                            
                        payload[ip] = {
                            "type": proxy_type,
                            "server": server,
                            "port": int(port),
                            "username": username,
                            "password": password,
                            "udp": True
                        }
                
                if not payload:
                    messagebox.showwarning("No Valid IPs", "No valid IP addresses found (all excluded)")
                    return
                    
                # Update proxy for all devices at once
                self.add_bot_log(f"🔌 Connecting proxy for ALL devices (batch operation): {len(payload)} devices")
                response = self.router_api.update_proxy(payload)
                if response.get("success", False):
                    message = f"Proxy configuration connected for {len(payload)} devices"
                    if excluded_count > 0:
                        message += f" ({excluded_count} device(s) excluded)"
                    
                    # Update button state to connected
                    self.proxy_connected = True
                    self.update_proxy_button_state()
                    self.add_bot_log(f"✅ Batch proxy connected for {len(payload)} devices")
                else:
                    messagebox.showerror("Error", "Failed to connect proxy configuration")
                    self.add_bot_log("❌ Failed to connect batch proxy")
            else:
                messagebox.showwarning("Invalid Format", "Proxy format should be host:port or host:port:username:password")
        except Exception as e:
            messagebox.showerror("Error", f"Error processing proxy string: {str(e)}")
            self.add_bot_log(f"❌ Proxy error: {str(e)}")
    
    def disconnect_proxy(self):
        """Disconnect proxy configuration from all devices"""
        # Get connected devices from router API
        devices_data = self.router_api.get_devices()
        connected_devices = [device for device in devices_data.get("data", []) if device.get("connected", False)]
        
        if not connected_devices:
            messagebox.showwarning("No Devices", "No connected devices found on router")
            return
            
        try:
            # Create payload with all connected device IPs, excluding 192.168.5.119
            payload = {}
            excluded_count = 0
            
            for device in connected_devices:
                ip = device.get("ip", "").strip()
                if ip:
                    # Skip IP 192.168.5.119
                    if ip == "192.168.5.119":
                        excluded_count += 1
                        self.add_bot_log(f"🚫 Skipping proxy disconnect for IP: {ip}")
                        continue
                        
                    payload[ip] = {
                        "type": "",
                        "server": "",
                        "port": 0,
                        "username": "",
                        "password": "",
                        "udp": False
                    }
            
            if not payload:
                messagebox.showwarning("No Valid IPs", "No valid IP addresses found (all excluded)")
                return
                
            # Clear proxy for all devices at once
            response = self.router_api.update_proxy(payload)
            if response.get("success", False):
                message = f"Proxy configuration disconnected from {len(payload)} devices"
                if excluded_count > 0:
                    message += f" ({excluded_count} device(s) excluded)"
                
                # Update button state to disconnected
                self.proxy_connected = False
                self.update_proxy_button_state()
            else:
                messagebox.showerror("Error", "Failed to disconnect proxy configuration")
                self.add_bot_log("❌ Failed to disconnect proxy")
        except Exception as e:
            messagebox.showerror("Error", f"Error disconnecting proxy: {str(e)}")
            self.add_bot_log(f"❌ Disconnect proxy error: {str(e)}")
    
    def update_proxy_button_state(self):
        """Update proxy toggle button appearance based on connection state"""
        if self.proxy_connected:
            # Connected state - Red button for disconnect
            self.proxy_toggle_btn.config(
                text="DISCONNECT",
                style="danger.TButton"
            )
        else:
            # Disconnected state - Green button for connect  
            self.proxy_toggle_btn.config(
                text="CONNECT",
                style="success.TButton"
            )
    
    def get_device_ip_from_adb_id(self, adb_device_id):
        """Get IP address from ADB device ID"""
        try:
            # If device ID already contains IP (like 192.168.5.132:5555), extract IP
            if ":" in adb_device_id and adb_device_id.count(".") == 3:
                ip = adb_device_id.split(":")[0]
                self.add_bot_log(f"🔍 Found IP {ip} for device {adb_device_id}")
                return ip
            
            # For physical devices, try to get IP from router API
            devices_data = self.router_api.get_devices()
            connected_devices = devices_data.get("data", [])
            
            # Try to match by hostname or other identifier
            for device in connected_devices:
                device_ip = device.get("ip", "").strip()
                device_hostname = device.get("hostname", "").strip()
                
                # If we can match by hostname or other means
                if device_hostname and adb_device_id in device_hostname:
                    self.add_bot_log(f"🔍 Found IP {device_ip} for physical device {adb_device_id} via hostname {device_hostname}")
                    return device_ip
                    
            # If no match found, log it
            self.add_bot_log(f"⚠️ No IP found for device {adb_device_id} (physical device - proxy not available)")
            return None
            
        except Exception as e:
            self.add_bot_log(f"❌ Error getting IP for device {adb_device_id}: {str(e)}")
            return None
    
    def toggle_device_proxy(self, device_id):
        """Toggle proxy connection for individual device"""
        try:
            # Get proxy configuration from batch proxy input
            proxy_string = self.batch_proxy_var.get().strip()
            if not proxy_string:
                messagebox.showwarning("Missing Input", "Please enter proxy string first")
                return
            
            # Parse proxy string
            parts = proxy_string.split(":")
            if len(parts) < 2:
                messagebox.showwarning("Invalid Format", "Proxy format should be host:port or host:port:username:password")
                return
            
            server, port = parts[0], parts[1]
            username, password = "", ""
            
            # If 4 parts provided, use username and password
            if len(parts) >= 4:
                username, password = parts[2], parts[3]
            
            # Get the selected proxy type
            proxy_type = self.batch_proxy_type.get().lower()
            
            # Get IP address from ADB device ID
            device_ip = self.get_device_ip_from_adb_id(device_id)
            if not device_ip:
                messagebox.showerror("Error", f"Could not find IP address for device: {device_id}")
                self.add_bot_log(f"❌ No IP found for device: {device_id}")
                return
            
            # Skip if IP is excluded
            if device_ip == "192.168.5.119":
                messagebox.showwarning("Excluded IP", f"Device IP {device_ip} is excluded from proxy configuration")
                self.add_bot_log(f"🚫 Skipping proxy for excluded IP: {device_ip}")
                return
            
            # Check current proxy status for this device
            is_connected = self.device_proxy_status.get(device_id, False)
            
            # Get all currently connected devices from router to preserve their proxy status
            devices_data = self.router_api.get_devices()
            connected_devices = [device for device in devices_data.get("data", []) if device.get("connected", False)]
            
            # Build payload that preserves other devices' proxy status
            payload = {}
            
            # Add all connected devices with their current proxy status
            for device in connected_devices:
                ip = device.get("ip", "").strip()
                if ip and ip != "192.168.5.119":  # Skip excluded IP
                    # Check if this is our target device
                    if ip == device_ip:
                        # This is our target device - toggle its status
                        if is_connected:
                            # Disconnect this device
                            payload[ip] = {
                                "type": "",
                                "server": "",
                                "port": 0,
                                "username": "",
                                "password": "",
                                "udp": False
                            }
                        else:
                            # Connect this device
                            payload[ip] = {
                                "type": proxy_type,
                                "server": server,
                                "port": int(port),
                                "username": username,
                                "password": password,
                                "udp": True
                            }
                    else:
                        # This is another device - preserve its current proxy status
                        # We need to determine if it currently has proxy or not
                        # For now, we'll assume it has proxy if it's in our tracking
                        other_device_id = None
                        for tracked_id, tracked_ip in self.device_proxy_status.items():
                            if self.get_device_ip_from_adb_id(tracked_id) == ip:
                                other_device_id = tracked_id
                                break
                        
                        if other_device_id and self.device_proxy_status.get(other_device_id, False):
                            # Other device has proxy - preserve it
                            payload[ip] = {
                                "type": proxy_type,
                                "server": server,
                                "port": int(port),
                                "username": username,
                                "password": password,
                                "udp": True
                            }
                        else:
                            # Other device doesn't have proxy - keep it disconnected
                            payload[ip] = {
                                "type": "",
                                "server": "",
                                "port": 0,
                                "username": "",
                                "password": "",
                                "udp": False
                            }
            
            if is_connected:
                self.add_bot_log(f"🔌 Disconnecting proxy for individual device: {device_id} (IP: {device_ip}) - preserving others")
            else:
                self.add_bot_log(f"🔌 Connecting proxy for individual device: {device_id} (IP: {device_ip}) - preserving others")
            
            response = self.router_api.update_proxy(payload)
            if response.get("success", False):
                # Update only our target device status
                self.device_proxy_status[device_id] = not is_connected
                self.update_device_proxy_button(device_id)
                
                if is_connected:
                    self.add_bot_log(f"✅ Proxy disconnected for device: {device_id} (IP: {device_ip}) - others preserved")
                else:
                    self.add_bot_log(f"✅ Proxy connected for device: {device_id} (IP: {device_ip}) - others preserved")
            else:
                error_msg = response.get("message", "Unknown error")
                messagebox.showerror("Error", f"Failed to toggle proxy for device: {device_id}\nError: {error_msg}")
                self.add_bot_log(f"❌ Failed to toggle proxy for {device_id}: {error_msg}")
                    
        except Exception as e:
            messagebox.showerror("Error", f"Error toggling proxy for device {device_id}: {str(e)}")
            self.add_bot_log(f"❌ Proxy toggle error for {device_id}: {str(e)}")
    
    def connect_selected_proxy(self):
        """Connect proxy for selected devices only"""
        try:
            # Get proxy configuration from batch proxy input
            proxy_string = self.batch_proxy_var.get().strip()
            if not proxy_string:
                messagebox.showwarning("Missing Input", "Please enter proxy string first")
                return
            
            # Parse proxy string
            parts = proxy_string.split(":")
            if len(parts) < 2:
                messagebox.showwarning("Invalid Format", "Proxy format should be host:port or host:port:username:password")
                return
            
            server, port = parts[0], parts[1]
            username, password = "", ""
            
            # If 4 parts provided, use username and password
            if len(parts) >= 4:
                username, password = parts[2], parts[3]
            
            # Get the selected proxy type
            proxy_type = self.batch_proxy_type.get().lower()
            
            # Get selected devices
            selected_devices = []
            for device_id, var in self.device_vars.items():
                if var.get():  # If checkbox is checked
                    selected_devices.append(device_id)
            
            if not selected_devices:
                messagebox.showwarning("No Selection", "Please select at least one device")
                return
            
            # Get all currently connected devices from router to preserve their proxy status
            devices_data = self.router_api.get_devices()
            connected_devices = [device for device in devices_data.get("data", []) if device.get("connected", False)]
            
            # Build payload that preserves other devices' proxy status
            payload = {}
            selected_count = 0
            
            # Add all connected devices with their current proxy status
            for device in connected_devices:
                ip = device.get("ip", "").strip()
                if ip and ip != "192.168.5.119":  # Skip excluded IP
                    # Check if this device is selected
                    device_id = None
                    for selected_id in selected_devices:
                        if self.get_device_ip_from_adb_id(selected_id) == ip:
                            device_id = selected_id
                            break
                    
                    if device_id:
                        # This is a selected device - connect proxy
                        payload[ip] = {
                            "type": proxy_type,
                            "server": server,
                            "port": int(port),
                            "username": username,
                            "password": password,
                            "udp": True
                        }
                        selected_count += 1
                    else:
                        # This is another device - preserve its current proxy status
                        other_device_id = None
                        for tracked_id in self.device_proxy_status.keys():
                            if self.get_device_ip_from_adb_id(tracked_id) == ip:
                                other_device_id = tracked_id
                                break
                        
                        if other_device_id and self.device_proxy_status.get(other_device_id, False):
                            # Other device has proxy - preserve it
                            payload[ip] = {
                                "type": proxy_type,
                                "server": server,
                                "port": int(port),
                                "username": username,
                                "password": password,
                                "udp": True
                            }
                        else:
                            # Other device doesn't have proxy - keep it disconnected
                            payload[ip] = {
                                "type": "",
                                "server": "",
                                "port": 0,
                                "username": "",
                                "password": "",
                                "udp": False
                            }
            
            if selected_count == 0:
                messagebox.showwarning("No Valid Devices", "No valid selected devices found (all excluded or no IP)")
                return
            
            self.add_bot_log(f"🔌 Connecting proxy for {selected_count} selected devices - preserving others")
            response = self.router_api.update_proxy(payload)
            
            if response.get("success", False):
                # Update status for selected devices
                for device_id in selected_devices:
                    device_ip = self.get_device_ip_from_adb_id(device_id)
                    if device_ip and device_ip != "192.168.5.119":
                        self.device_proxy_status[device_id] = True
                        self.update_device_proxy_button(device_id)
                
                self.add_bot_log(f"✅ Proxy connected for {selected_count} selected devices - others preserved")
                messagebox.showinfo("Success", f"Proxy connected for {selected_count} selected device(s)")
            else:
                error_msg = response.get("message", "Unknown error")
                messagebox.showerror("Error", f"Failed to connect proxy for selected devices\nError: {error_msg}")
                self.add_bot_log(f"❌ Failed to connect proxy for selected devices: {error_msg}")
                
        except Exception as e:
            messagebox.showerror("Error", f"Error connecting proxy for selected devices: {str(e)}")
            self.add_bot_log(f"❌ Connect selected proxy error: {str(e)}")
    
    def disconnect_selected_proxy(self):
        """Disconnect proxy for selected devices only"""
        try:
            # Get selected devices
            selected_devices = []
            for device_id, var in self.device_vars.items():
                if var.get():  # If checkbox is checked
                    selected_devices.append(device_id)
            
            if not selected_devices:
                messagebox.showwarning("No Selection", "Please select at least one device")
                return
            
            # Get all currently connected devices from router to preserve their proxy status
            devices_data = self.router_api.get_devices()
            connected_devices = [device for device in devices_data.get("data", []) if device.get("connected", False)]
            
            # Build payload that preserves other devices' proxy status
            payload = {}
            selected_count = 0
            
            # Add all connected devices with their current proxy status
            for device in connected_devices:
                ip = device.get("ip", "").strip()
                if ip and ip != "192.168.5.119":  # Skip excluded IP
                    # Check if this device is selected
                    device_id = None
                    for selected_id in selected_devices:
                        if self.get_device_ip_from_adb_id(selected_id) == ip:
                            device_id = selected_id
                            break
                    
                    if device_id:
                        # This is a selected device - disconnect proxy
                        payload[ip] = {
                            "type": "",
                            "server": "",
                            "port": 0,
                            "username": "",
                            "password": "",
                            "udp": False
                        }
                        selected_count += 1
                    else:
                        # This is another device - preserve its current proxy status
                        other_device_id = None
                        for tracked_id in self.device_proxy_status.keys():
                            if self.get_device_ip_from_adb_id(tracked_id) == ip:
                                other_device_id = tracked_id
                                break
                        
                        if other_device_id and self.device_proxy_status.get(other_device_id, False):
                            # Other device has proxy - preserve it (we need proxy config for this)
                            # Get proxy config from batch proxy input
                            proxy_string = self.batch_proxy_var.get().strip()
                            if proxy_string:
                                parts = proxy_string.split(":")
                                if len(parts) >= 2:
                                    server, port = parts[0], parts[1]
                                    username, password = "", ""
                                    if len(parts) >= 4:
                                        username, password = parts[2], parts[3]
                                    proxy_type = self.batch_proxy_type.get().lower()
                                    
                                    payload[ip] = {
                                        "type": proxy_type,
                                        "server": server,
                                        "port": int(port),
                                        "username": username,
                                        "password": password,
                                        "udp": True
                                    }
                        else:
                            # Other device doesn't have proxy - keep it disconnected
                            payload[ip] = {
                                "type": "",
                                "server": "",
                                "port": 0,
                                "username": "",
                                "password": "",
                                "udp": False
                            }
            
            if selected_count == 0:
                messagebox.showwarning("No Valid Devices", "No valid selected devices found (all excluded or no IP)")
                return
            
            self.add_bot_log(f"🔌 Disconnecting proxy for {selected_count} selected devices - preserving others")
            response = self.router_api.update_proxy(payload)
            
            if response.get("success", False):
                # Update status for selected devices
                for device_id in selected_devices:
                    device_ip = self.get_device_ip_from_adb_id(device_id)
                    if device_ip and device_ip != "192.168.5.119":
                        self.device_proxy_status[device_id] = False
                        self.update_device_proxy_button(device_id)
                
                self.add_bot_log(f"✅ Proxy disconnected for {selected_count} selected devices - others preserved")
                messagebox.showinfo("Success", f"Proxy disconnected for {selected_count} selected device(s)")
            else:
                error_msg = response.get("message", "Unknown error")
                messagebox.showerror("Error", f"Failed to disconnect proxy for selected devices\nError: {error_msg}")
                self.add_bot_log(f"❌ Failed to disconnect proxy for selected devices: {error_msg}")
                
        except Exception as e:
            messagebox.showerror("Error", f"Error disconnecting proxy for selected devices: {str(e)}")
            self.add_bot_log(f"❌ Disconnect selected proxy error: {str(e)}")
    
    def update_device_proxy_button(self, device_id):
        """Update individual device proxy button appearance"""
        if device_id in self.device_proxy_buttons:
            button = self.device_proxy_buttons[device_id]
            is_connected = self.device_proxy_status.get(device_id, False)
            
            if is_connected:
                # Connected state - Red button for disconnect
                button.config(
                    text="DISCONNECT",
                    style="danger.TButton"
                )
            else:
                # Disconnected state - Green button for connect
                button.config(
                    text="CONNECT",
                    style="success.TButton"
                )
    
    def setup_table_section(self, parent):
        """Setup device table section with control buttons above"""
        table_frame = ttk_bs.Labelframe(parent, text="📱 Connected ADB Devices", padding=5)  # Reduced padding
        table_frame.grid(row=0, column=0, sticky="nsew", pady=(0, 5))  # Reduced padding
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(1, weight=1)  # Scrollable table gets weight
        
        # Control buttons section (directly in table frame, above the table)
        control_buttons_frame = ttk_bs.Frame(table_frame)
        control_buttons_frame.grid(row=0, column=0, sticky="ew", pady=(0, 5))  # Reduced padding
        
        # Configure grid for 4 columns
        control_buttons_frame.columnconfigure(0, weight=1)
        control_buttons_frame.columnconfigure(1, weight=1)
        control_buttons_frame.columnconfigure(2, weight=1)
        control_buttons_frame.columnconfigure(3, weight=1)
        
        # Load devices button
        self.load_btn = ttk_bs.Button(control_buttons_frame, text="LOAD", 
                                     command=self.load_devices, width=12)  # Smaller width
        self.load_btn.grid(row=0, column=0, padx=2, pady=2, sticky="ew")  # Reduced padding
        
        # Toggle select button
        self.toggle_btn = ttk_bs.Button(control_buttons_frame, text="SELECT ALL", 
                                       command=self.toggle_selection, width=12)  # Smaller width
        self.toggle_btn.grid(row=0, column=1, padx=2, pady=2, sticky="ew")  # Reduced padding
        
        # Connect selected button
        self.connect_selected_btn = ttk_bs.Button(control_buttons_frame, text="CONNECT SELECTED", 
                                                 command=self.connect_selected_proxy, width=12,
                                                 style="success.TButton")
        self.connect_selected_btn.grid(row=0, column=2, padx=2, pady=2, sticky="ew")  # Reduced padding
        
        # Disconnect selected button
        self.disconnect_selected_btn = ttk_bs.Button(control_buttons_frame, text="DISCONNECT SELECTED", 
                                                    command=self.disconnect_selected_proxy, width=12,
                                                    style="danger.TButton")
        self.disconnect_selected_btn.grid(row=0, column=3, padx=2, pady=2, sticky="ew")  # Reduced padding
        
        # Track selection state
        self.all_selected = False
        
        # Create scrollable area for device table
        self.setup_scrollable_table(table_frame)
    
    def setup_scrollable_table(self, parent):
        """Setup scrollable table with canvas"""
        # Create canvas and scrollbars
        self.canvas = tk.Canvas(parent, highlightthickness=0, bg='white')
        v_scrollbar = ttk_bs.Scrollbar(parent, orient="vertical", command=self.canvas.yview)
        h_scrollbar = ttk_bs.Scrollbar(parent, orient="horizontal", command=self.canvas.xview)
        
        # Scrollable frame
        self.scrollable_frame = ttk_bs.Frame(self.canvas)
        
        # Configure main scrollable frame columns to match table structure
        self.scrollable_frame.columnconfigure(0, weight=1)  # Main table column
        
        # Configure scrolling - PENTING untuk update scroll region
        def configure_scroll_region(event=None):
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        
        self.scrollable_frame.bind("<Configure>", configure_scroll_region)
        
        # Create window di canvas
        self.canvas_window = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        
        # Configure canvas scrollbars
        self.canvas.configure(yscrollcommand=v_scrollbar.set, xscrollcommand=h_scrollbar.set)
        
        # Grid layout - now starting from row 1 (row 0 is for control buttons)
        self.canvas.grid(row=1, column=0, sticky="nsew")
        v_scrollbar.grid(row=1, column=1, sticky="ns")
        h_scrollbar.grid(row=2, column=0, sticky="ew")
        
        # Configure grid weights
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)  # Changed from row 0 to row 1
        
        # Bind canvas resize untuk menyesuaikan lebar frame
        def configure_canvas_width(event):
            canvas_width = event.width
            self.canvas.itemconfig(self.canvas_window, width=canvas_width)
        
        self.canvas.bind('<Configure>', configure_canvas_width)
        
        # Mouse wheel scroll functions - IMPROVED
        def on_mousewheel(event):
            self.canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        
        def on_shift_mousewheel(event):
            self.canvas.xview_scroll(int(-1*(event.delta/120)), "units")
        
        # Bind scroll events ke semua widgets - KUNCI UTAMA
        def bind_to_mousewheel(widget):
            """Bind mousewheel events to widget and all its children"""
            widget.bind("<MouseWheel>", on_mousewheel)
            widget.bind("<Shift-MouseWheel>", on_shift_mousewheel)
            
            # Recursively bind to all children
            for child in widget.winfo_children():
                bind_to_mousewheel(child)
        
        # Store function untuk binding nanti
        self.bind_to_mousewheel = bind_to_mousewheel
        
        # Bind mouse wheel events
        self.canvas.bind("<MouseWheel>", on_mousewheel)
        self.canvas.bind("<Shift-MouseWheel>", on_shift_mousewheel)
        
        # Bind ke scrollable_frame
        bind_to_mousewheel(self.scrollable_frame)
        
        # Create table headers
        self.create_table_headers()
        
        # Force update scroll region after creating headers
        self.root.after(100, configure_scroll_region)
    
    def configure_canvas_background(self):
        """Configure canvas background to match system theme"""
        try:
            # Get the background color from the current theme
            bg_color = self.root.cget('bg')
            self.canvas.configure(bg=bg_color)
        except:
            # Fallback to a neutral color
            self.canvas.configure(bg='#f0f0f0')
    
    def setup_status_section(self, parent):
        """Setup status section"""
        status_frame = ttk_bs.Frame(parent)
        status_frame.grid(row=3, column=0, sticky="ew", pady=(5, 0))  # Adjusted row and padding
        
        # Status label with modern styling
        self.status_label = ttk_bs.Label(status_frame, text="Ready", 
                                        font=('Segoe UI', 8))  # Smaller font
        self.status_label.pack(side=tk.LEFT, padx=(0, 5))  # Reduced padding
        
        # Device count label
        self.device_count_label = ttk_bs.Label(status_frame, text="Devices: 0", 
                                              font=('Segoe UI', 8))  # Smaller font
        self.device_count_label.pack(side=tk.RIGHT)
    
    def create_table_headers(self):
        """Create table headers"""
        # Clear existing widgets
        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()
        
        # Create header frame dengan background
        header_frame = ttk_bs.Frame(self.scrollable_frame)
        header_frame.grid(row=0, column=0, sticky="ew", padx=0, pady=0)
        
        # Configure column weights - more compact
        header_frame.columnconfigure(0, weight=0, minsize=30)   # No column - very small
        header_frame.columnconfigure(1, weight=0, minsize=35)   # Pilih column - very small
        header_frame.columnconfigure(2, weight=0, minsize=120)  # Serial column - main content
        header_frame.columnconfigure(3, weight=0, minsize=50)   # Status column - very small
        header_frame.columnconfigure(4, weight=0, minsize=40)   # Proxy toggle column - smaller
        
        # Create header labels
        headers = [
            ("No", "center", 0),     # Using string literals for anchor
            ("Pilih", "center", 1),
            ("Serial", "w", 2),
            ("Status", "center", 3),
            ("Proxy", "center", 4)
        ]
        
        for header_text, anchor, col in headers:
            header_label = ttk_bs.Label(header_frame, text=header_text, 
                                       font=('Arial', 9, 'bold'),  # Reduced from 11
                                       anchor="w")
            header_label.grid(row=0, column=col, padx=2, pady=2, sticky="ew")  # Minimal padding
        
        # Add horizontal separator below header saja
        h_separator = ttk_bs.Separator(self.scrollable_frame, orient='horizontal')
        h_separator.grid(row=1, column=0, sticky="ew", padx=0, pady=0)
        
        # BIND MOUSE WHEEL ke header frame juga
        if hasattr(self, 'bind_to_mousewheel'):
            self.bind_to_mousewheel(header_frame)
            self.bind_to_mousewheel(h_separator)
    
    def get_adb_devices(self):
        """Get list of connected ADB devices"""
        try:
            result = subprocess.run(['adb', 'devices'], 
                                  capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                lines = result.stdout.strip().split('\n')[1:]  # Skip header
                devices = []
                for line in lines:
                    if line.strip() and '\t' in line:
                        device_id, status = line.strip().split('\t')
                        devices.append({'id': device_id, 'status': status})
                
                # Sort devices by IP address (prioritize numeric order)
                def sort_key(device):
                    device_id = device['id']
                    # Extract IP address from device ID (e.g., "192.168.5.138:5555" -> "192.168.5.138")
                    if ':' in device_id:
                        ip_part = device_id.split(':')[0]
                        # Convert IP to tuple of integers for proper numeric sorting
                        try:
                            return tuple(map(int, ip_part.split('.')))
                        except ValueError:
                            # If not a valid IP, put at the end
                            return (999, 999, 999, 999)
                    else:
                        # If not IP format, put at the end
                        return (999, 999, 999, 999)
                
                devices.sort(key=sort_key)
                return devices
            else:
                return []
        except (subprocess.TimeoutExpired, FileNotFoundError, Exception):
            return []
    
    def get_device_hostname(self, device_id):
        """Get device hostname to identify specific devices"""
        try:
            result = subprocess.run(['adb', '-s', device_id, 'shell', 'getprop', 'net.hostname'], 
                                  capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                hostname = result.stdout.strip()
                return hostname if hostname else None
            return None
        except Exception:
            return None
    
    def get_device_status(self, device_id):
        """Get detailed status of a device"""
        try:
            result = subprocess.run(['adb', '-s', device_id, 'get-state'], 
                                  capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                state = result.stdout.strip()
                return {
                    'device': 'Online',
                    'recovery': 'Recovery',
                    'bootloader': 'Bootloader',
                    'offline': 'Offline'
                }.get(state, 'Unknown')
            else:
                return 'Offline'
        except Exception:
            return 'Offline'
    
    def get_device_action_status(self, device_id):
        """Get action status of device with improved detection"""
        try:
            # Check device state first
            state_result = subprocess.run(['adb', '-s', device_id, 'get-state'], 
                                        capture_output=True, text=True, timeout=5)
            
            if state_result.returncode != 0:
                return 'Offline'
            
            state = state_result.stdout.strip()
            
            if state == 'recovery':
                return 'Recovery Mode'
            elif state == 'bootloader':
                return 'Bootloader'
            elif state == 'device':
                # Device is online, check if it's fully booted and responsive
                try:
                    # Check if device is still booting by checking system properties
                    boot_check = subprocess.run(['adb', '-s', device_id, 'shell', 'getprop', 'sys.boot_completed'], 
                                              capture_output=True, text=True, timeout=3)
                    
                    if boot_check.returncode == 0:
                        boot_completed = boot_check.stdout.strip()
                        if boot_completed != '1':
                            return 'Booting...'
                    
                    # Test basic responsiveness
                    test_result = subprocess.run(['adb', '-s', device_id, 'shell', 'echo', 'test'], 
                                               capture_output=True, text=True, timeout=3)
                    
                    if test_result.returncode == 0:
                        # Check if device is busy with package manager or other system operations
                        pm_check = subprocess.run(['adb', '-s', device_id, 'shell', 'ps', '|', 'grep', 'packagemanager'], 
                                                capture_output=True, text=True, timeout=2)
                        
                        # For now, just return Idle if responsive
                        return 'Idle'
                    else:
                        return 'Busy'
                        
                except subprocess.TimeoutExpired:
                    return 'Booting...'
                except Exception:
                    return 'Busy'
            else:
                return 'Unknown'
                
        except subprocess.TimeoutExpired:
            return 'Timeout'
        except Exception:
            return 'Offline'
    
    def load_devices(self):
        """Load ADB devices in a separate thread"""
        self.update_status("Loading devices...", "info")
        self.load_btn.config(state='disabled', text="🔄 LOADING...")
        
        def load_thread():
            devices = self.get_adb_devices()
            self.root.after(0, lambda: self.update_device_list(devices))
        
        threading.Thread(target=load_thread, daemon=True).start()
    
    def update_device_list(self, devices):
        """Update the device list display"""
        self.devices_data = devices
        self.device_vars.clear()
        self.device_names.clear()
        self.device_proxy_buttons.clear()
        self.device_proxy_status.clear()
        
        # Reset toggle button state
        self.all_selected = False
        self.toggle_btn.config(text=" SELECT ALL")
        
        # Clear existing device rows (keep header)
        widgets_to_remove = []
        for widget in self.scrollable_frame.winfo_children():
            if widget.grid_info() and widget.grid_info().get('row', 0) > 0:
                widgets_to_remove.append(widget)
        
        for widget in widgets_to_remove:
            widget.destroy()
        
        if not devices:
            # No devices found
            self.show_no_devices_message()
            self.update_status("No devices found", "danger")
            self.device_count_label.config(text="Devices: 0")
        else:
            # Display devices
            proxy_available_count = 0
            for i, device in enumerate(devices, 1):
                self.create_device_row(i, device)
                # Count devices that can use proxy
                device_ip = self.get_device_ip_from_adb_id(device['id'])
                if device_ip and device_ip != "192.168.5.119":
                    proxy_available_count += 1
            
            self.update_status(f"Found {len(devices)} device(s)", "success")
            self.device_count_label.config(text=f"Devices: {len(devices)}")
            self.add_bot_log(f"📱 Loaded {len(devices)} devices, {proxy_available_count} can use proxy")
        
        # Re-enable load button
        self.load_btn.config(state='normal', text="LOAD DEVICES")
        
        # PENTING: Update scroll region setelah menambah/menghapus devices
        self.root.after(100, lambda: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
    
    def show_no_devices_message(self):
        """Show no devices found message"""
        message_frame = ttk_bs.Frame(self.scrollable_frame)
        message_frame.grid(row=2, column=0, pady=15, padx=2, sticky="ew")  # Reduced from 20
        
        ttk_bs.Label(message_frame, text="No ADB devices found", 
                 font=('Arial', 11, 'bold')).pack(pady=8)  # Reduced from 12, 10
        ttk_bs.Label(message_frame, text="Make sure devices are connected and USB debugging is enabled", 
                 font=('Arial', 8)).pack(pady=4)  # Reduced from 9, 5
        
        # Add separator below message
        h_separator = ttk_bs.Separator(self.scrollable_frame, orient='horizontal')
        h_separator.grid(row=3, column=0, sticky="ew", padx=2, pady=1)
    
    def create_device_row(self, row_num, device):
        """Create a row for a device - clean design like the example"""
        device_id = device['id']
        
        # Create row frame
        row_frame = ttk_bs.Frame(self.scrollable_frame)
        row_frame.grid(row=row_num+1, column=0, sticky="ew", padx=0, pady=0)
        
        # Configure column weights sama dengan header
        row_frame.columnconfigure(0, weight=0, minsize=30)   # No column - very small
        row_frame.columnconfigure(1, weight=0, minsize=35)   # Pilih column - very small
        row_frame.columnconfigure(2, weight=0, minsize=120)  # Serial column - main content
        row_frame.columnconfigure(3, weight=0, minsize=50)   # Status column - very small
        row_frame.columnconfigure(4, weight=0, minsize=100)   # Proxy toggle column - visible
        
        # Nomor (No) - center aligned
        no_label = ttk_bs.Label(row_frame, text=str(row_num), anchor="center", 
                               font=('Arial', 8))  # Smaller font
        no_label.grid(row=0, column=0, padx=2, pady=2, sticky="ew")  # Minimal padding
        
        # Checkbox (Pilih) - center aligned
        var = tk.BooleanVar()
        self.device_vars[device_id] = var
        var.trace_add('write', lambda *args: self.update_toggle_button_state())
        check_btn = ttk_bs.Checkbutton(row_frame, variable=var)
        check_btn.grid(row=0, column=1, padx=2, pady=2, sticky="")  # Minimal padding
        
        # Serial (Device ID) - left aligned
        id_label = ttk_bs.Label(row_frame, text=device_id, anchor="w", font=('Arial', 8))  # Smaller font
        id_label.grid(row=0, column=2, padx=3, pady=2, sticky="ew")  # Minimal padding
        
        # Status - center aligned
        status_label = ttk_bs.Label(row_frame, text="Checking...", anchor="center", 
                                   font=('Arial', 7, 'bold'))  # Smaller font
        status_label.grid(row=0, column=3, padx=3, pady=3, sticky="ew")  # Reduced padding
        
        # Proxy toggle button - center aligned (only for devices with IP)
        device_ip = self.get_device_ip_from_adb_id(device_id)
        if device_ip and device_ip != "192.168.5.119":
            # Device has valid IP, show proxy button
            proxy_btn = ttk_bs.Button(row_frame, text="CONNECT", 
                                     command=lambda: self.toggle_device_proxy(device_id),
                                     style="success.TButton",
                                     width=3)
            proxy_btn.grid(row=0, column=4, padx=1, pady=1, sticky="ew")
            
            # Store proxy button reference and initialize status
            self.device_proxy_buttons[device_id] = proxy_btn
            self.device_proxy_status[device_id] = False
        else:
            # Device has no IP or is excluded, show disabled button
            proxy_btn = ttk_bs.Button(row_frame, text="N/A", 
                                     state="disabled",
                                     style="secondary.TButton",
                                     width=3)
            proxy_btn.grid(row=0, column=4, padx=1, pady=1, sticky="ew")
            
            # Don't store in proxy buttons dict since it's disabled
        
        # Store device name for compatibility
        name_var = tk.StringVar(value=f"Device_{row_num}")
        self.device_names[device_id] = name_var
        
        # Add horizontal separator below each row (seperti contoh)
        h_separator = ttk_bs.Separator(self.scrollable_frame, orient='horizontal')
        h_separator.grid(row=row_num+2, column=0, sticky="ew", padx=0, pady=0)
        
        # BIND MOUSE WHEEL ke semua widgets di row ini
        if hasattr(self, 'bind_to_mousewheel'):
            self.bind_to_mousewheel(row_frame)
            self.bind_to_mousewheel(h_separator)
        
        # Update status in background
        def update_status():
            online_status = self.get_device_status(device_id)
            
            # Convert status to match format
            if online_status == 'Online':
                display_status = 'device'
            elif online_status == 'Recovery':
                display_status = 'recovery'
            else:
                display_status = online_status.lower()
            
            # Safe update
            def safe_update():
                try:
                    if status_label.winfo_exists():
                        status_label.config(text=display_status)
                except tk.TclError:
                    pass
                except Exception as e:
                    print(f"Error updating device row status: {e}")
            
            self.root.after(0, safe_update)
        
        threading.Thread(target=update_status, daemon=True).start()
    
    def update_toggle_button_state(self):
        """Update toggle button text based on current selection state"""
        if not self.device_vars:
            return
        
        selected_count = sum(1 for var in self.device_vars.values() if var.get())
        total_devices = len(self.device_vars)
        
        if selected_count == 0:
            self.toggle_btn.config(text="SELECT ALL")
        elif selected_count == total_devices:
            self.toggle_btn.config(text="CLEAR ALL")
        else:
            self.toggle_btn.config(text=f"SELECT ALL ({selected_count}/{total_devices})")
    
    def setup_bot_section(self, parent):
        """Setup BOT section with menu categories"""
        bot_frame = ttk_bs.Labelframe(parent, text="🤖 BOT", padding=5)  # Reduced padding
        bot_frame.grid(row=1, column=0, sticky="nsew", padx=(5, 0))  # Reduced padding
        bot_frame.columnconfigure(0, weight=1)
        
        # Store reference for description label updates
        self.bot_frame = bot_frame
        
        # Menu button frame (moved to top)
        menu_frame = ttk_bs.Frame(bot_frame)
        menu_frame.grid(row=0, column=0, sticky="ew", pady=(0, 5))  # Reduced padding
        menu_frame.columnconfigure(0, weight=1)
        menu_frame.columnconfigure(1, weight=1)
        menu_frame.columnconfigure(2, weight=1)
        
        # Menu buttons - compact and at the top - removed bootstyle parameters
        self.ritual_btn = ttk_bs.Button(menu_frame, text="🎭 Ritual", 
                                       command=self.show_ritual_menu, width=8)  # Smaller width
        self.ritual_btn.grid(row=0, column=0, padx=1, pady=1, sticky="ew")
        
        self.bot_btn = ttk_bs.Button(menu_frame, text="🤖 Bot", 
                                    command=self.show_bot_menu, width=8)  # Smaller width
        self.bot_btn.grid(row=0, column=1, padx=1, pady=1, sticky="ew")

        self.reboot_btn = ttk_bs.Button(menu_frame, text="🔄 Reboot", 
                                       command=self.show_reboot_menu, width=8)  # Smaller width
        self.reboot_btn.grid(row=0, column=2, padx=1, pady=1, sticky="ew")
        
        # BOT description with concurrent info (moved down)
        desc_text = f"Operasi untuk device yang dipilih (Max {self.max_concurrent_workers} devices bersamaan):"
        desc_label = ttk_bs.Label(bot_frame, text=desc_text, font=('Arial', 7))  # Smaller font
        desc_label.grid(row=1, column=0, pady=(0, 5), sticky="w")  # Reduced padding
        
        # Concurrent settings frame (moved down)
        settings_frame = ttk_bs.Frame(bot_frame)
        settings_frame.grid(row=2, column=0, sticky="ew", pady=(0, 5))  # Reduced padding
        settings_frame.columnconfigure(1, weight=1)
        
        # Max workers label and entry
        workers_label = ttk_bs.Label(settings_frame, text="Max Concurrent:", font=('Arial', 7))  # Smaller font
        workers_label.grid(row=0, column=0, padx=(0, 3), sticky="w")  # Reduced padding
        
        self.workers_var = tk.StringVar(value=str(self.max_concurrent_workers))
        workers_entry = ttk_bs.Entry(settings_frame, textvariable=self.workers_var, width=6, font=('Arial', 7))  # Smaller
        workers_entry.grid(row=0, column=1, padx=(0, 5), sticky="w")  # Reduced padding
        workers_entry.bind('<Return>', self.update_concurrent_workers)
        
        # Connect button - removed bootstyle parameter
        connect_btn = ttk_bs.Button(settings_frame, text="🔄Connect", 
                                   command=self.connect_devices, width=12)  # Smaller width
        connect_btn.grid(row=0, column=2, sticky="w")
        
        # Button container untuk submenu (moved down)
        self.button_container = ttk_bs.Frame(bot_frame)
        self.button_container.grid(row=3, column=0, sticky="ew")
        self.button_container.columnconfigure(0, weight=1)
        
        # BOT status/activity area (moved down)
        status_frame = ttk_bs.Frame(bot_frame)
        status_frame.grid(row=4, column=0, sticky="nsew", pady=(8, 0))  # Reduced padding
        status_frame.columnconfigure(0, weight=1)
        status_frame.rowconfigure(1, weight=1)
        bot_frame.rowconfigure(4, weight=1)
        
        # Status label
        status_title = ttk_bs.Label(status_frame, text="BOT Activity:", font=('Arial', 8, 'bold'))  # Smaller font
        status_title.grid(row=0, column=0, sticky="w", pady=(0, 3))  # Reduced padding
        
        # Activity log area
        log_frame = ttk_bs.Frame(status_frame)
        log_frame.grid(row=1, column=0, sticky="nsew")
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        
        # Text widget for activity log
        self.bot_log_text = tk.Text(log_frame, height=5, wrap=tk.WORD,  # Smaller height
                                   font=('Consolas', 7), bg='#f8f9fa',  # Smaller font
                                   relief='solid', borderwidth=1)
        
        # Scrollbar for log
        log_scrollbar = ttk_bs.Scrollbar(log_frame, orient="vertical", command=self.bot_log_text.yview)
        self.bot_log_text.configure(yscrollcommand=log_scrollbar.set)
        
        # Grid the text and scrollbar
        self.bot_log_text.grid(row=0, column=0, sticky="nsew")
        log_scrollbar.grid(row=0, column=1, sticky="ns")
        
        # Initial message
        self.bot_log_text.insert(tk.END, f"BOT ready. Max {self.max_concurrent_workers} concurrent devices. Select devices and choose operation.\n")
        self.bot_log_text.config(state='disabled')
        
        # Show default menu (Bot)
        self.show_bot_menu()
    
    def update_concurrent_workers(self, event=None):
        """Update the maximum concurrent workers setting"""
        try:
            new_workers = int(self.workers_var.get())
            if new_workers <= 0:
                raise ValueError("Must be positive number")
            if new_workers > 50:  # Reasonable limit
                raise ValueError("Too many workers (max 50)")
            
            self.max_concurrent_workers = new_workers
            
            # Update bot configuration
            self.bot.max_workers = new_workers
            
            # Update description label
            desc_text = f"Operasi untuk device yang dipilih (Max {self.max_concurrent_workers} devices bersamaan):"
            # Find and update the description label - we need to find it first
            for widget in self.bot_frame.winfo_children():
                if isinstance(widget, ttk_bs.Label) and "Operasi untuk device" in widget.cget('text'):
                    widget.config(text=desc_text)
                    break
            
            self.add_bot_log(f"⚙️ Updated max concurrent workers to {new_workers}")
            self.update_status(f"Concurrent workers updated to {new_workers}", "success")
            
        except ValueError as e:
            self.update_status(f"Invalid workers value: {str(e)}", "danger")
            self.workers_var.set(str(self.max_concurrent_workers))  # Reset to current value
    
    def show_ritual_menu(self):
        """Show Ritual submenu buttons"""
        self.clear_button_container()
        self.update_menu_button_states("ritual")
        
        # Configure button container for 3 columns
        for i in range(3):
            self.button_container.columnconfigure(i, weight=1)
        
        # Ritual Reboot button - removed bootstyle parameter
        ritual_reboot_btn = ttk_bs.Button(self.button_container, text="🎭 Ritual Reboot", 
                                         command=self.ritual_reboot, width=8)  # Smaller width
        ritual_reboot_btn.grid(row=0, column=0, padx=1, pady=2, sticky="ew")  # Reduced padding
        
        # Ritual Tanpa Reboot button - removed bootstyle parameter
        ritual_no_reboot_btn = ttk_bs.Button(self.button_container, text="🎯 Ritual Tanpa Reboot", 
                                            command=self.ritual_no_reboot, width=8)  # Smaller width
        ritual_no_reboot_btn.grid(row=0, column=1, padx=1, pady=2, sticky="ew")  # Reduced padding
    
    def show_bot_menu(self):
        """Show Bot submenu buttons"""
        self.clear_button_container()
        self.update_menu_button_states("bot")
        
        # Configure button container for 3 columns
        for i in range(3):
            self.button_container.columnconfigure(i, weight=1)
        
        # First row - removed bootstyle parameters and reduced sizes
        # Login Hotmail button
        login_hotmail_btn = ttk_bs.Button(self.button_container, text=" Login Hotmail", 
                                         command=self.login_hotmail, width=8)  # Smaller width
        login_hotmail_btn.grid(row=0, column=0, padx=1, pady=2, sticky="ew")  # Reduced padding
        
        # QRIS button
        qris_btn = ttk_bs.Button(self.button_container, text=" QRIS", 
                                command=self.qris_operation, width=8)  # Smaller width
        qris_btn.grid(row=0, column=1, padx=1, pady=2, sticky="ew")  # Reduced padding
        
        # Isi Alamat button
        isi_alamat_btn = ttk_bs.Button(self.button_container, text=" Alamat Asli", 
                                      command=self.isi_alamat, width=8)  # Smaller width
        isi_alamat_btn.grid(row=0, column=2, padx=1, pady=2, sticky="ew")  # Reduced padding
        
        # Second row
        # Register Tokped button
        register_tokped_btn = ttk_bs.Button(self.button_container, text=" Register Tokped", 
                                           command=self.register_tokped, width=8)  # Smaller width
        register_tokped_btn.grid(row=1, column=0, padx=1, pady=2, sticky="ew")  # Reduced padding
        
        # IsiAlamatReg button
        isi_alamat_reg_btn = ttk_bs.Button(self.button_container, text=" Alamat Random", 
                                         command=self.isi_alamat_reg, width=8)  # Smaller width
        isi_alamat_reg_btn.grid(row=1, column=1, padx=1, pady=2, sticky="ew")  # Reduced padding
        
        # TRANSAKSI button
        transaksi_btn = ttk_bs.Button(self.button_container, text="💳 TRANSAKSI", 
                                     command=self.transaksi_operation, width=8)  # Smaller width
        transaksi_btn.grid(row=1, column=2, padx=1, pady=2, sticky="ew")  # Reduced padding
    
    def show_reboot_menu(self):
        """Show Reboot submenu buttons"""
        self.clear_button_container()
        self.update_menu_button_states("reboot")
        
        # Configure button container for 3 columns
        for i in range(3):
            self.button_container.columnconfigure(i, weight=1)
        
        # Reboot button - removed bootstyle parameter
        reboot_btn = ttk_bs.Button(self.button_container, text="🔄 Reboot", 
                                  command=self.bot_reboot_selected, width=8)  # Smaller width
        reboot_btn.grid(row=0, column=0, padx=1, pady=2, sticky="ew")  # Reduced padding
        
        # Reboot to Recovery button - removed bootstyle parameter
        reboot_recovery_btn = ttk_bs.Button(self.button_container, text="🛠️ Reboot to Recovery", 
                                           command=self.bot_reboot_to_recovery, width=8)  # Smaller width
        reboot_recovery_btn.grid(row=0, column=1, padx=1, pady=2, sticky="ew")  # Reduced padding
    
    def clear_button_container(self):
        """Clear all buttons from button container"""
        for widget in self.button_container.winfo_children():
            widget.destroy()
    
    def update_menu_button_states(self, active_menu):
        """Update menu button states to show which is active"""
        # Simple approach - no visual highlighting needed since submenu buttons show active state
        pass
    
    def clear_bot_log(self):
        """Clear BOT activity log"""
        try:
            if hasattr(self, 'bot_log_text') and self.bot_log_text.winfo_exists():
                self.bot_log_text.config(state='normal')
                self.bot_log_text.delete(1.0, tk.END)
                self.bot_log_text.config(state='disabled')
        except tk.TclError:
            pass  # Widget destroyed, ignore
        except Exception as e:
            print(f"Error clearing bot log: {e}")
    
    def add_bot_log(self, message):
        """Add message to BOT activity log"""
        try:
            if hasattr(self, 'bot_log_text') and self.bot_log_text.winfo_exists():
                self.bot_log_text.config(state='normal')
                self.bot_log_text.insert(tk.END, f"{message}\n")
                self.bot_log_text.see(tk.END)  # Auto-scroll to bottom
                self.bot_log_text.config(state='disabled')
        except tk.TclError:
            pass  # Widget destroyed, ignore
        except Exception as e:
            print(f"Error adding bot log: {e}")
    
    def ritual_reboot(self):
        """Execute ritual with reboot for selected devices"""
        # Clear log terlebih dahulu
        self.clear_bot_log()
        
        selected_devices = self.get_selected_devices()
        
        if not selected_devices:
            self.update_status("No devices selected for ritual reboot", "warning")
            self.add_bot_log("❌ No devices selected for ritual reboot")
            return
        
        # Filter out DESKTOP-GJ3SO2S devices
        filtered_devices, excluded_count = self.filter_desktop_devices(selected_devices)
        
        if not filtered_devices:
            self.update_status("All selected devices were excluded (DESKTOP-GJ3SO2S)", "warning")
            self.add_bot_log("❌ All selected devices were excluded from ritual reboot")
            return

        self.update_status(f"🎭 Bot: Starting ritual reboot on {len(filtered_devices)} device(s)...", "info")
        self.add_bot_log(f"🎭 Starting ritual reboot on {len(filtered_devices)} device(s)")
        
        def ritual_reboot_thread():
            try:
                # Extract device IDs from filtered devices
                device_ids = [device['id'] for device in filtered_devices]
                
                # Call bot function
                results = self.bot.ritual_reboot(device_ids)
                
                # Process results
                success_count = sum(1 for success in results.values() if success)
                failed_count = len(results) - success_count
                
                # Thread-safe status update
                if failed_count == 0:
                    self.root.after(0, lambda: self.update_status("🎭 Ritual reboot completed successfully", "success"))
                else:
                    self.root.after(0, lambda: self.update_status(f"🎭 Ritual reboot completed - {success_count} success, {failed_count} failed", "warning"))
                
            except Exception as e:
                self.root.after(0, lambda: self.add_bot_log(f"❌ Ritual reboot error: {str(e)}"))
                self.root.after(0, lambda: self.update_status("Ritual reboot failed", "danger"))
        
        threading.Thread(target=ritual_reboot_thread, daemon=True).start()
    
    def ritual_no_reboot(self):
        """Execute ritual without reboot for selected devices"""
        # Clear log terlebih dahulu
        self.clear_bot_log()
        
        selected_devices = self.get_selected_devices()
        
        if not selected_devices:
            self.update_status("No devices selected for ritual (no reboot)", "warning")
            self.add_bot_log("❌ No devices selected for ritual (no reboot)")
            return
        
        # Filter out DESKTOP-GJ3SO2S devices
        filtered_devices, excluded_count = self.filter_desktop_devices(selected_devices)
        
        if not filtered_devices:
            self.update_status("All selected devices were excluded (DESKTOP-GJ3SO2S)", "warning")
            self.add_bot_log("❌ All selected devices were excluded from ritual (no reboot)")
            return

        self.update_status(f"🎯 Bot: Starting ritual (no reboot) on {len(filtered_devices)} device(s)...", "info")
        self.add_bot_log(f"🎯 Starting ritual (no reboot) on {len(filtered_devices)} device(s)")
        
        def ritual_no_reboot_thread():
            try:
                # Extract device IDs from filtered devices
                device_ids = [device['id'] for device in filtered_devices]
                
                # Call bot function
                results = self.bot.ritual_no_reboot(device_ids)
                
                # Process results
                success_count = sum(1 for success in results.values() if success)
                failed_count = len(results) - success_count
                
                # Thread-safe status update
                if failed_count == 0:
                    self.root.after(0, lambda: self.update_status("🎯 Ritual completed successfully", "success"))
                else:
                    self.root.after(0, lambda: self.update_status(f"🎯 Ritual completed - {success_count} success, {failed_count} failed", "warning"))
                
            except Exception as e:
                self.root.after(0, lambda: self.add_bot_log(f"❌ Ritual error: {str(e)}"))
                self.root.after(0, lambda: self.update_status("Ritual failed", "danger"))
        
        threading.Thread(target=ritual_no_reboot_thread, daemon=True).start()
    
    def login_hotmail(self):
        """Execute login hotmail operation using bot.py"""
        # Clear log terlebih dahulu
        self.clear_bot_log()
        
        selected_devices = self.get_selected_devices()
        
        if not selected_devices:
            self.update_status("No devices selected for Hotmail login", "warning")
            self.add_bot_log("❌ No devices selected for Hotmail login operation")
            return
        
        self.update_status(f"📧 Bot: Starting Hotmail login on {len(selected_devices)} device(s)...", "info")
        self.add_bot_log(f"📧 Starting Hotmail login operation on {len(selected_devices)} device(s)")
        
        def login_hotmail_thread():
            try:
                # Extract device IDs
                device_ids = [device['id'] for device in selected_devices]
                
                # Call bot function
                results = self.bot.login_hotmail(device_ids)
                
                # Process results
                success_count = sum(1 for success in results.values() if success)
                failed_count = len(results) - success_count
                
                # Thread-safe status update
                if failed_count == 0:
                    self.root.after(0, lambda: self.update_status("📧 Hotmail login completed successfully", "success"))
                else:
                    self.root.after(0, lambda: self.update_status(f"📧 Hotmail login completed - {success_count} success, {failed_count} failed", "warning"))
                
            except Exception as e:
                self.root.after(0, lambda: self.add_bot_log(f"❌ Hotmail login error: {str(e)}"))
                self.root.after(0, lambda: self.update_status("Hotmail login failed", "danger"))
        
        threading.Thread(target=login_hotmail_thread, daemon=True).start()
    
    def register_tokped(self):
        """Execute register tokped operation using bot.py"""
        # Clear log terlebih dahulu
        self.clear_bot_log()
        
        selected_devices = self.get_selected_devices()
        
        if not selected_devices:
            self.update_status("No devices selected for Tokped registration", "warning")
            self.add_bot_log("❌ No devices selected for Tokped registration operation")
            return
        
        self.update_status(f"🛒 Bot: Starting Tokped registration on {len(selected_devices)} device(s)...", "info")
        self.add_bot_log(f"🛒 Starting Tokped registration operation on {len(selected_devices)} device(s)")
        
        def register_tokped_thread():
            try:
                # Extract device IDs
                device_ids = [device['id'] for device in selected_devices]
                
                # Call bot function
                results = self.bot.register_tokped(device_ids)
                
                # Process results
                success_count = sum(1 for success in results.values() if success)
                failed_count = len(results) - success_count
                
                # Thread-safe status update
                if failed_count == 0:
                    self.root.after(0, lambda: self.update_status("🛒 Tokped registration completed successfully", "success"))
                else:
                    self.root.after(0, lambda: self.update_status(f"🛒 Tokped registration completed - {success_count} success, {failed_count} failed", "warning"))
                
            except Exception as e:
                self.root.after(0, lambda: self.add_bot_log(f"❌ Tokped registration error: {str(e)}"))
                self.root.after(0, lambda: self.update_status("Tokped registration failed", "danger"))
        
        threading.Thread(target=register_tokped_thread, daemon=True).start()
    
    def isi_alamat(self):
        """Execute isi alamat operation using bot.py"""
        # Clear log terlebih dahulu
        self.clear_bot_log()
        
        selected_devices = self.get_selected_devices()
        
        if not selected_devices:
            self.update_status("No devices selected for Isi Alamat", "warning")
            self.add_bot_log("❌ No devices selected for Isi Alamat operation")
            return
        
        self.update_status(f"📍 Bot: Starting Isi Alamat on {len(selected_devices)} device(s)...", "info")
        self.add_bot_log(f"📍 Starting Isi Alamat operation on {len(selected_devices)} device(s)")
        
        def isi_alamat_thread():
            try:
                # Extract device IDs
                device_ids = [device['id'] for device in selected_devices]
                
                # Call bot function
                results = self.bot.isi_alamat(device_ids)
                
                # Process results
                success_count = sum(1 for success in results.values() if success)
                failed_count = len(results) - success_count
                
                # Thread-safe status update
                if failed_count == 0:
                    self.root.after(0, lambda: self.update_status("📍 Isi Alamat completed successfully", "success"))
                else:
                    self.root.after(0, lambda: self.update_status(f"📍 Isi Alamat completed - {success_count} success, {failed_count} failed", "warning"))
                
            except Exception as e:
                self.root.after(0, lambda: self.add_bot_log(f"❌ Isi Alamat error: {str(e)}"))
                self.root.after(0, lambda: self.update_status("Isi Alamat failed", "danger"))
        
        threading.Thread(target=isi_alamat_thread, daemon=True).start()
    
    def isi_alamat_reg(self):
        """
        Fill address using alamat2.txt for selected devices concurrently
        """
        selected_devices = self.get_selected_devices()
        if not selected_devices:
            self.update_status("❌ Tidak ada device yang dipilih", "danger")
            return
        
        self.update_status(f"📍 Memulai isi alamat reg untuk {len(selected_devices)} device...", "info")
        
        def isi_alamat_reg_thread():
            try:
                from bot import ADBBot
                
                # Initialize bot with log callback
                bot = ADBBot(
                    log_callback=self.add_bot_log,
                    max_workers=self.max_concurrent_workers
                )
                
                # Extract device IDs properly (same as other bot methods)
                device_ids = [device['id'] for device in selected_devices]
                
                # Execute isi alamat reg
                results = bot.isi_alamat_reg(device_ids)
                
                # Update status based on results
                success_count = sum(1 for success in results.values() if success)
                failed_count = len(results) - success_count
                
                if success_count > 0:
                    self.update_status(f"✅ Isi alamat reg selesai: {success_count} berhasil, {failed_count} gagal", "success")
                else:
                    self.update_status(f"❌ Isi alamat reg gagal untuk semua device", "danger")
                    
            except Exception as e:
                self.update_status(f"❌ Error: {str(e)}", "danger")
                self.add_bot_log(f"❌ Error isi alamat reg: {str(e)}")
        
        # Run in separate thread to avoid blocking UI
        thread = threading.Thread(target=isi_alamat_reg_thread)
        thread.daemon = True
        thread.start()
    
    def bot_reboot_selected(self):
        """Reboot all selected devices"""
        # Clear log terlebih dahulu
        self.clear_bot_log()
        
        selected_devices = self.get_selected_devices()
        
        if not selected_devices:
            self.update_status("No devices selected for reboot", "warning")
            self.add_bot_log("❌ No devices selected for reboot operation")
            return
        
        self.update_status(f"BOT: Rebooting {len(selected_devices)} device(s)...", "info")
        self.add_bot_log(f"🔄 Starting reboot operation on {len(selected_devices)} device(s)")
        
        def reboot_thread():
            success_count = 0
            failed_devices = []
            
            for device in selected_devices:
                device_id = device['id']
                device_name = device['name']
                
                try:
                    # Fix lambda closure issue
                    self.root.after(0, lambda name=device_name: self.add_bot_log(f"🔄 Rebooting {name}..."))
                    
                    result = subprocess.run(['adb', '-s', device_id, 'reboot'], 
                                          capture_output=True, text=True, timeout=10)
                    
                    if result.returncode == 0:
                        success_count += 1
                        self.root.after(0, lambda name=device_name: self.add_bot_log(f"✅ {name} reboot command sent successfully"))
                    else:
                        failed_devices.append(device_name)
                        error_msg = result.stderr.strip() if result.stderr else "Unknown error"
                        self.root.after(0, lambda name=device_name, err=error_msg: self.add_bot_log(f"❌ {name} reboot failed: {err}"))
                        
                except subprocess.TimeoutExpired:
                    failed_devices.append(device_name)
                    self.root.after(0, lambda name=device_name: self.add_bot_log(f"⏰ {name} reboot timeout"))
                except Exception as e:
                    failed_devices.append(device_name)
                    self.root.after(0, lambda name=device_name, err=str(e): self.add_bot_log(f"❌ {name} reboot error: {err}"))
                
                # Small delay between operations
                time.sleep(1)
            
            # Final summary - thread-safe
            self.root.after(0, lambda: self.add_bot_log(f"📊 Reboot operation completed: {success_count} success, {len(failed_devices)} failed"))
            self.root.after(0, lambda: self.update_status(f"BOT: Reboot completed - {success_count} success, {len(failed_devices)} failed", 
                                                         "success" if len(failed_devices) == 0 else "warning"))
        
        threading.Thread(target=reboot_thread, daemon=True).start()
    
    def bot_reboot_to_recovery(self):
        """Reboot all selected devices to recovery mode"""
        # Clear log terlebih dahulu
        self.clear_bot_log()
        
        selected_devices = self.get_selected_devices()
        
        if not selected_devices:
            self.update_status("No devices selected for recovery reboot", "warning")
            self.add_bot_log("❌ No devices selected for recovery reboot operation")
            return
        
        self.update_status(f"BOT: Rebooting {len(selected_devices)} device(s) to recovery...", "info")
        self.add_bot_log(f"🛠️ Starting recovery reboot operation on {len(selected_devices)} device(s)")
        
        def recovery_reboot_thread():
            success_count = 0
            failed_devices = []
            
            for device in selected_devices:
                device_id = device['id']
                device_name = device['name']
                
                try:
                    # Fix lambda closure issue
                    self.root.after(0, lambda name=device_name: self.add_bot_log(f"🛠️ Rebooting {name} to recovery..."))
                    
                    result = subprocess.run(['adb', '-s', device_id, 'reboot', 'recovery'], 
                                          capture_output=True, text=True, timeout=10)
                    
                    if result.returncode == 0:
                        success_count += 1
                        self.root.after(0, lambda name=device_name: self.add_bot_log(f"✅ {name} recovery reboot command sent successfully"))
                    else:
                        failed_devices.append(device_name)
                        error_msg = result.stderr.strip() if result.stderr else "Unknown error"
                        self.root.after(0, lambda name=device_name, err=error_msg: self.add_bot_log(f"❌ {name} recovery reboot failed: {err}"))
                        
                except subprocess.TimeoutExpired:
                    failed_devices.append(device_name)
                    self.root.after(0, lambda name=device_name: self.add_bot_log(f"⏰ {name} recovery reboot timeout"))
                except Exception as e:
                    failed_devices.append(device_name)
                    self.root.after(0, lambda name=device_name, err=str(e): self.add_bot_log(f"❌ {name} recovery reboot error: {err}"))
                
                # Small delay between operations
                time.sleep(1)
            
            # Final summary - thread-safe
            self.root.after(0, lambda: self.add_bot_log(f"📊 Recovery reboot operation completed: {success_count} success, {len(failed_devices)} failed"))
            self.root.after(0, lambda: self.update_status(f"BOT: Recovery reboot completed - {success_count} success, {len(failed_devices)} failed", 
                                                         "success" if len(failed_devices) == 0 else "warning"))
        
        threading.Thread(target=recovery_reboot_thread, daemon=True).start()
    
    def toggle_selection(self):
        """Toggle selection of all devices"""
        if not self.device_vars:
            self.update_status("No devices to select", "warning")
            return
        
        # Check current selection state
        selected_count = sum(1 for var in self.device_vars.values() if var.get())
        total_devices = len(self.device_vars)
        
        # If all are selected, clear all. Otherwise, select all
        if selected_count == total_devices:
            # Clear all
            for var in self.device_vars.values():
                var.set(False)
            self.toggle_btn.config(text="☑️ SELECT ALL")
            self.update_status("Cleared all selections", "info")
            self.all_selected = False
        else:
            # Select all
            for var in self.device_vars.values():
                var.set(True)
            self.toggle_btn.config(text="❌ CLEAR ALL")
            self.update_status(f"Selected all {total_devices} devices", "info")
            self.all_selected = True
    
    def get_selected_devices(self):
        """Get list of selected devices"""
        selected = []
        for device_id, var in self.device_vars.items():
            if var.get():
                device_name = self.device_names[device_id].get()
                selected.append({
                    'id': device_id,
                    'name': device_name
                })
        return selected
    
    def filter_desktop_devices(self, devices):
        """Filter out DESKTOP-GJ3SO2S devices from the list"""
        filtered_devices = []
        excluded_count = 0
        
        for device in devices:
            hostname = self.get_device_hostname(device['id'])
            if hostname == "DESKTOP-GJ3SO2S":
                excluded_count += 1
                self.add_bot_log(f"🚫 Skipping device {device['id']} (hostname: {hostname})")
            else:
                filtered_devices.append(device)
        
        if excluded_count > 0:
            self.add_bot_log(f"ℹ️ Excluded {excluded_count} DESKTOP-GJ3SO2S device(s) from operation")
        
        return filtered_devices, excluded_count
    
    def update_status(self, message, style="secondary"):
        """Update status message with bootstrap style"""
        self.status_label.config(text=message)  # Removed bootstyle parameter
    
    def connect_devices(self):
        """Execute device disconnect then reconnect using bot.py"""
        # Clear log terlebih dahulu
        self.clear_bot_log()
        
        selected_devices = self.get_selected_devices()
        
        if not selected_devices:
            self.update_status("No devices selected for disconnect/reconnect", "warning")
            self.add_bot_log("❌ No devices selected for disconnect/reconnect")
            return
        
        # Filter out DESKTOP-GJ3SO2S devices
        filtered_devices, excluded_count = self.filter_desktop_devices(selected_devices)
        
        if excluded_count > 0:
            self.add_bot_log(f"ℹ️ Excluded {excluded_count} DESKTOP-GJ3SO2S device(s) from connection")
        
        if not filtered_devices:
            self.update_status("All selected devices were excluded (DESKTOP-GJ3SO2S)", "warning")
            self.add_bot_log("❌ All selected devices were excluded from connection")
            return
        
        self.update_status(f"🔌 Bot: Disconnect & reconnecting {len(filtered_devices)} device(s)...", "info")
        self.add_bot_log(f"🔌 Starting disconnect & reconnect operation on {len(filtered_devices)} device(s)")
        
        def disconnect_reconnect_thread():
            try:
                # Extract device IDs from filtered devices
                device_ids = [device['id'] for device in filtered_devices]
                
                # Step 1: Disconnect all devices first
                self.root.after(0, lambda: self.add_bot_log("🔓 Step 1: Disconnecting all selected devices..."))
                
                disconnect_results = {}
                for device_id in device_ids:
                    try:
                        # Disconnect from bot's device storage
                        self.bot.disconnect_device(device_id)
                        disconnect_results[device_id] = True
                        self.root.after(0, lambda did=device_id: self.add_bot_log(f"🔓 Disconnected from {did}"))
                    except Exception as e:
                        disconnect_results[device_id] = False
                        self.root.after(0, lambda did=device_id, err=str(e): self.add_bot_log(f"❌ Failed to disconnect {did}: {err}"))
                
                # Small delay between disconnect and reconnect
                import time
                time.sleep(2)
                
                # Step 2: Reconnect all devices
                self.root.after(0, lambda: self.add_bot_log("🔌 Step 2: Reconnecting all devices..."))
                
                # Call bot function for reconnection
                connect_results = self.bot.connect_devices(device_ids)
                
                # Process final results
                success_count = sum(1 for success in connect_results.values() if success)
                failed_count = len(connect_results) - success_count
                
                # Thread-safe status update
                if failed_count == 0:
                    self.root.after(0, lambda: self.update_status("🔌 Disconnect & reconnect completed successfully", "success"))
                    self.root.after(0, lambda: self.add_bot_log(f"✅ All devices successfully disconnected and reconnected"))
                else:
                    self.root.after(0, lambda: self.update_status(f"🔌 Disconnect & reconnect completed - {success_count} success, {failed_count} failed", "warning"))
                    self.root.after(0, lambda: self.add_bot_log(f"📊 Final result: {success_count} success, {failed_count} failed"))
                
            except Exception as e:
                self.root.after(0, lambda: self.add_bot_log(f"❌ Disconnect & reconnect error: {str(e)}"))
                self.root.after(0, lambda: self.update_status("Disconnect & reconnect failed", "danger"))
        
        threading.Thread(target=disconnect_reconnect_thread, daemon=True).start()
    
    def qris_operation(self):
        """Execute QRIS operation using bot.py"""
        # Clear log terlebih dahulu
        self.clear_bot_log()
        
        selected_devices = self.get_selected_devices()
        
        if not selected_devices:
            self.update_status("No devices selected for QRIS operation", "warning")
            self.add_bot_log("❌ No devices selected for QRIS operation")
            return
        
        # Filter out DESKTOP-GJ3SO2S devices
        filtered_devices, excluded_count = self.filter_desktop_devices(selected_devices)
        
        if excluded_count > 0:
            self.add_bot_log(f"ℹ️ Excluded {excluded_count} DESKTOP-GJ3SO2S device(s) from QRIS operation")
        
        if not filtered_devices:
            self.update_status("All selected devices were excluded (DESKTOP-GJ3SO2S)", "warning")
            self.add_bot_log("❌ All selected devices were excluded from QRIS operation")
            return

        self.update_status(f"💳 Bot: Starting QRIS operation on {len(filtered_devices)} device(s)...", "info")
        self.add_bot_log(f"💳 Starting QRIS operation on {len(filtered_devices)} device(s)")
        
        def qris_operation_thread():
            try:
                # Extract device IDs from filtered devices
                device_ids = [device['id'] for device in filtered_devices]
                
                # Call bot function
                results = self.bot.qris(device_ids)
                
                # Process results
                success_count = sum(1 for success in results.values() if success)
                failed_count = len(results) - success_count
                
                # Thread-safe status update
                if failed_count == 0:
                    self.root.after(0, lambda: self.update_status("💳 QRIS operation completed successfully", "success"))
                else:
                    self.root.after(0, lambda: self.update_status(f"💳 QRIS operation completed - {success_count} success, {failed_count} failed", "warning"))
                
            except Exception as e:
                self.root.after(0, lambda: self.add_bot_log(f"❌ QRIS operation error: {str(e)}"))
                self.root.after(0, lambda: self.update_status("QRIS operation failed", "danger"))
        
        threading.Thread(target=qris_operation_thread, daemon=True).start()
    
    def setup_otg_section(self, parent):
        """Setup OTG section with Connect, Scan, and SCRCPY buttons"""
        otg_frame = ttk_bs.Labelframe(parent, text="🔌 OTG Network Scanner", padding=5)  # Reduced padding
        otg_frame.grid(row=0, column=0, sticky="ew", pady=(0, 5))  # Reduced padding
        otg_frame.columnconfigure(0, weight=1)
        otg_frame.columnconfigure(1, weight=1)
        otg_frame.columnconfigure(2, weight=1)  # Add third column
        
        # CONNECT OTG button - removed bootstyle parameter
        connect_otg_btn = ttk_bs.Button(otg_frame, text="🔗 CONNECT OTG", 
                                       command=self.connect_otg, width=10)  # Smaller width
        connect_otg_btn.grid(row=0, column=0, padx=1, pady=2, sticky="ew")  # Reduced padding
        
        # SCAN OTG button - removed bootstyle parameter
        scan_otg_btn = ttk_bs.Button(otg_frame, text="🔍 SCAN OTG", 
                                    command=self.scan_otg, width=10)  # Smaller width
        scan_otg_btn.grid(row=0, column=1, padx=1, pady=2, sticky="ew")  # Reduced padding
        
        # SCRCPY button - new button
        scrcpy_btn = ttk_bs.Button(otg_frame, text="📱 SCRCPY", 
                                  command=self.run_scrcpy, width=10)  # Smaller width
        scrcpy_btn.grid(row=0, column=2, padx=1, pady=2, sticky="ew")  # Reduced padding
    
    def connect_otg(self):
        """Execute Connect OTG operation (function 1 from adb_scanner)"""
        # Clear log terlebih dahulu
        self.clear_bot_log()
        
        self.update_status("🔗 OTG: Starting Detect & Connect All operation...", "info")
        self.add_bot_log("🔗 Starting OTG Detect & Connect All operation")
        
        def connect_otg_thread():
            try:
                # Call detect_and_connect_all from adb_scanner (function 1)
                success = self.adb_scanner.detect_and_connect_all()
                
                # Thread-safe status update
                if success:
                    self.root.after(0, lambda: self.update_status("🔗 OTG Connect operation completed successfully", "success"))
                    self.root.after(0, lambda: self.add_bot_log("✅ OTG Detect & Connect All completed successfully"))
                else:
                    self.root.after(0, lambda: self.update_status("🔗 OTG Connect operation completed with issues", "warning"))
                    self.root.after(0, lambda: self.add_bot_log("⚠️ OTG Detect & Connect All completed with some issues"))
                
                # Refresh device list after OTG connection
                self.root.after(1000, self.load_devices)  # Delay 1 second then refresh
                
            except Exception as e:
                self.root.after(0, lambda: self.add_bot_log(f"❌ OTG Connect error: {str(e)}"))
                self.root.after(0, lambda: self.update_status("🔗 OTG Connect operation failed", "danger"))
        
        threading.Thread(target=connect_otg_thread, daemon=True).start()
    
    def scan_otg(self):
        """Execute Scan OTG operation (function 2 from adb_scanner)"""
        # Clear log terlebih dahulu
        self.clear_bot_log()
        
        self.update_status("🔍 OTG: Starting Scan Only operation...", "info")
        self.add_bot_log("🔍 Starting OTG Scan Only operation")
        
        def scan_otg_thread():
            try:
                # Call scan_only from adb_scanner (function 2)
                detected_devices = self.adb_scanner.scan_only()
                
                # Thread-safe status update
                device_count = len(detected_devices)
                if device_count > 0:
                    self.root.after(0, lambda: self.update_status(f"🔍 OTG Scan completed - Found {device_count} device(s)", "success"))
                    self.root.after(0, lambda: self.add_bot_log(f"✅ OTG Scan completed - Found {device_count} device(s)"))
                else:
                    self.root.after(0, lambda: self.update_status("🔍 OTG Scan completed - No devices found", "warning"))
                    self.root.after(0, lambda: self.add_bot_log("⚠️ OTG Scan completed - No devices found"))
                
            except Exception as e:
                self.root.after(0, lambda: self.add_bot_log(f"❌ OTG Scan error: {str(e)}"))
                self.root.after(0, lambda: self.update_status("🔍 OTG Scan operation failed", "danger"))
        
        threading.Thread(target=scan_otg_thread, daemon=True).start()
    
    def run_scrcpy(self):
        """Execute tes.py script"""
        # Clear log terlebih dahulu
        self.clear_bot_log()
        
        self.update_status("📱 SCRCPY: Starting tes.py script...", "info")
        self.add_bot_log("📱 Starting tes.py script execution")
        
        def run_scrcpy_thread():
            try:
                # Execute tes.py script
                self.root.after(0, lambda: self.add_bot_log("📱 Executing tes.py script..."))
                
                result = subprocess.run([
                    'python', 'tes.py'
                ], capture_output=True, text=True, timeout=30)
                
                if result.returncode == 0:
                    self.root.after(0, lambda: self.add_bot_log("✅ tes.py script executed successfully"))
                    if result.stdout.strip():
                        # Show output if any
                        output_lines = result.stdout.strip().split('\n')
                        for line in output_lines:
                            if line.strip():
                                self.root.after(0, lambda msg=line.strip(): self.add_bot_log(f"📝 {msg}"))
                    self.root.after(0, lambda: self.update_status("📱 tes.py script completed successfully", "success"))
                else:
                    error_msg = result.stderr.strip() if result.stderr else "Unknown error"
                    self.root.after(0, lambda err=error_msg: self.add_bot_log(f"❌ tes.py script failed: {err}"))
                    self.root.after(0, lambda: self.update_status("📱 tes.py script failed", "danger"))
                
            except subprocess.TimeoutExpired:
                self.root.after(0, lambda: self.add_bot_log("⏰ tes.py script timeout (30 seconds)"))
                self.root.after(0, lambda: self.update_status("📱 tes.py script timeout", "warning"))
            except Exception as e:
                self.root.after(0, lambda err=str(e): self.add_bot_log(f"❌ tes.py script error: {err}"))
                self.root.after(0, lambda: self.update_status("📱 tes.py script failed", "danger"))
        
        threading.Thread(target=run_scrcpy_thread, daemon=True).start()
    
    def transaksi_operation(self):
        """Navigate to Tokopedia transaction list URL on selected devices"""
        # Clear log terlebih dahulu
        self.clear_bot_log()
        
        selected_devices = self.get_selected_devices()
        
        if not selected_devices:
            self.update_status("No devices selected for Transaksi operation", "warning")
            self.add_bot_log("❌ No devices selected for Transaksi operation")
            return
        
        # The URL to navigate to
        url = "https://www.tokopedia.com/order-list?page=1"
        
        self.update_status(f"💳 Bot: Opening Transaksi URL on {len(selected_devices)} device(s)...", "info")
        self.add_bot_log(f"💳 Opening Transaksi URL '{url}' on {len(selected_devices)} device(s)")
        
        def open_transaksi_single_device(device):
            """Open Transaksi URL on a single device (worker function)"""
            device_id = device['id']
            device_name = device['name']
            
            try:
                # Thread-safe log update
                self.root.after(0, lambda name=device_name: self.add_bot_log(f"💳 Opening Transaksi URL on {name}..."))
                
                # Use am start to open URL in browser
                result = subprocess.run([
                    'adb', '-s', device_id, 'shell', 'am', 'start', 
                    '-a', 'android.intent.action.VIEW', 
                    '-d', url
                ], capture_output=True, text=True, timeout=15)
                
                if result.returncode == 0:
                    self.root.after(0, lambda name=device_name: self.add_bot_log(f"✅ {name} Transaksi URL opened successfully"))
                    return True
                else:
                    error_msg = result.stderr.strip() if result.stderr else "Unknown error"
                    self.root.after(0, lambda name=device_name, err=error_msg: self.add_bot_log(f"❌ {name} Transaksi URL open failed: {err}"))
                    return False
                    
            except subprocess.TimeoutExpired:
                self.root.after(0, lambda name=device_name: self.add_bot_log(f"⏰ {name} Transaksi URL open timeout"))
                return False
            except Exception as e:
                self.root.after(0, lambda name=device_name, err=str(e): self.add_bot_log(f"❌ {name} Transaksi URL open error: {err}"))
                return False
        
        def open_transaksi_thread():
            """Main thread function for concurrent Transaksi URL opening"""
            from concurrent.futures import ThreadPoolExecutor, as_completed
            
            results = {}
            total_devices = len(selected_devices)
            
            # Use ThreadPoolExecutor for concurrent execution
            with ThreadPoolExecutor(max_workers=min(self.max_concurrent_workers, total_devices)) as executor:
                # Submit all tasks
                future_to_device = {
                    executor.submit(open_transaksi_single_device, device): device 
                    for device in selected_devices
                }
                
                # Collect results as they complete
                completed_count = 0
                
                for future in as_completed(future_to_device):
                    device = future_to_device[future]
                    completed_count += 1
                    
                    try:
                        success = future.result()
                        results[device['id']] = success
                        
                        # Progress logging
                        self.root.after(0, lambda: self.add_bot_log(f"📊 Progress: {completed_count}/{total_devices} devices completed"))
                        
                    except Exception as e:
                        self.root.after(0, lambda err=str(e): self.add_bot_log(f"❌ Transaksi URL open failed: {err}"))
                        results[device['id']] = False
            
            # Final summary
            success_count = sum(1 for success in results.values() if success)
            failed_count = len(results) - success_count
            
            # Thread-safe status update
            self.root.after(0, lambda: self.add_bot_log(f"📊 Transaksi URL operation completed: {success_count} success, {failed_count} failed"))
            self.root.after(0, lambda: self.update_status(f"💳 Transaksi URL completed - {success_count} success, {failed_count} failed", 
                                                         "success" if failed_count == 0 else "warning"))
        
        threading.Thread(target=open_transaksi_thread, daemon=True).start()

def main():
    """Main application entry point"""
    # Create ttkbootstrap window with modern theme
    root = ttk_bs.Window(
        title="ADB Device Manager",
        themename="flatly",  # Modern theme
        size=(950, 600),     # Reduced size
        minsize=(800, 550),  # Reduced minimum size
        resizable=(True, True)
    )
    
    # Create application
    app = ADBDeviceManager(root)
    
    # Center window on screen
    root.place_window_center()
    
    # Start application
    root.mainloop()

if __name__ == "__main__":
    main()

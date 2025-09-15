#!/usr/bin/env python3
"""
ADB TCP/IP Scanner and Connector
Scans IP range 192.168.5.100-192.168.5.255 and connects Android devices via ADB
Makes devices available for scrcpy usage
"""

import subprocess
import threading
import time
import ipaddress
from concurrent.futures import ThreadPoolExecutor, as_completed
import sys
import json
from typing import List, Dict, Tuple

class ADBScanner:
    def __init__(self, ip_range_start="192.168.5.100", ip_range_end="192.168.5.255", port=5555):
        self.ip_range_start = ip_range_start
        self.ip_range_end = ip_range_end
        self.port = port
        self.connected_devices = []
        self.scan_results = []
        
    def check_adb_installed(self) -> bool:
        """Check if ADB is installed and accessible"""
        try:
            result = subprocess.run(['adb', 'version'], 
                                 capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                print(f"✓ ADB found: {result.stdout.split()[4]}")
                return True
        except (subprocess.TimeoutExpired, FileNotFoundError, subprocess.SubprocessError):
            pass
        
        print("❌ ADB not found. Please install Android Debug Bridge (ADB)")
        print("Download from: https://developer.android.com/studio/releases/platform-tools")
        return False
    
    def generate_ip_range(self) -> List[str]:
        """Generate list of IP addresses in the specified range"""
        start_ip = ipaddress.IPv4Address(self.ip_range_start)
        end_ip = ipaddress.IPv4Address(self.ip_range_end)
        
        ip_list = []
        current_ip = start_ip
        while current_ip <= end_ip:
            ip_list.append(str(current_ip))
            current_ip += 1
        
        return ip_list
    
    def ping_device(self, ip: str) -> bool:
        """Check if device responds to ping"""
        try:
            # Use different ping command based on OS
            if sys.platform.startswith('win'):
                cmd = ['ping', '-n', '1', '-w', '1000', ip]
            else:
                cmd = ['ping', '-c', '1', '-W', '1', ip]
            
            result = subprocess.run(cmd, capture_output=True, timeout=3)
            return result.returncode == 0
        except (subprocess.TimeoutExpired, subprocess.SubprocessError):
            return False
    
    def enable_tcpip_on_device(self, device: str) -> Dict:
        """Enable TCP/IP mode on a single device"""
        result = {
            'device': device,
            'success': False,
            'message': ''
        }
        
        try:
            print(f"🔧 Enabling TCP/IP on {device}...")
            
            # Enable TCP/IP mode
            tcpip_result = subprocess.run(
                ['adb', '-s', device, 'tcpip', str(self.port)],
                capture_output=True, text=True, timeout=10
            )
            
            if tcpip_result.returncode == 0:
                result['success'] = True
                result['message'] = f"✓ TCP/IP enabled on {device}"
                print(result['message'])
            else:
                result['message'] = f"❌ Failed to enable TCP/IP on {device}: {tcpip_result.stderr}"
                print(result['message'])
                
        except (subprocess.TimeoutExpired, subprocess.SubprocessError) as e:
            result['message'] = f"❌ Error enabling TCP/IP on {device}: {str(e)}"
            print(result['message'])
        
        return result
    
    def enable_wireless_debugging_parallel(self) -> bool:
        """Enable wireless debugging on all USB devices simultaneously"""
        try:
            # Get connected USB devices
            result = subprocess.run(['adb', 'devices'], capture_output=True, text=True)
            devices = []
            
            for line in result.stdout.split('\n')[1:]:
                if line.strip() and 'device' in line:
                    device = line.split()[0]
                    if not ':' in device:  # USB device (no IP:port)
                        devices.append(device)
            
            if not devices:
                print("❌ No USB devices found. Please connect device via USB first.")
                return False
            
            print(f"📱 Found {len(devices)} USB devices: {devices}")
            print("🚀 Enabling TCP/IP on all devices simultaneously...")
            
            # Enable TCP/IP mode on all devices simultaneously
            results = []
            with ThreadPoolExecutor(max_workers=len(devices)) as executor:
                # Submit all enable tasks
                future_to_device = {executor.submit(self.enable_tcpip_on_device, device): device for device in devices}
                
                # Collect results as they complete
                for future in as_completed(future_to_device):
                    device = future_to_device[future]
                    enable_result = future.result()
                    results.append(enable_result)
            
            # Summary
            success_count = len([r for r in results if r['success']])
            print(f"\n📊 Enable TCP/IP Summary:")
            print(f"✅ Successfully enabled: {success_count}/{len(devices)} devices")
            
            if success_count > 0:
                print("🎯 Devices ready for wireless connection:")
                for result in results:
                    if result['success']:
                        print(f"  📱 {result['device']} - Ready")
                return True
            else:
                print("❌ Failed to enable TCP/IP on any device")
                return False
                
        except (subprocess.TimeoutExpired, subprocess.SubprocessError) as e:
            print(f"❌ Error enabling wireless debugging: {e}")
            return False
    
    def detect_adb_device(self, ip: str, disconnect_after_scan: bool = True) -> Dict:
        """Detect if ADB is available on device with option to preserve connection"""
        result = {
            'ip': ip,
            'ping': False,
            'adb_available': False,
            'device_info': None
        }
        
        # Check if device responds to ping
        if self.ping_device(ip):
            result['ping'] = True
            print(f"🔍 {ip} - Device responding")
            
            # Check if ADB port is open
            try:
                # Try connection to check ADB availability
                test_result = subprocess.run(
                    ['adb', 'connect', f'{ip}:{self.port}'],
                    capture_output=True, text=True, timeout=5
                )
                
                if "connected" in test_result.stdout.lower() or "already connected" in test_result.stdout.lower():
                    result['adb_available'] = True
                    print(f"✓ {ip}:{self.port} - ADB available")
                    
                    # Get device information
                    try:
                        device_info_result = subprocess.run(
                            ['adb', '-s', f'{ip}:{self.port}', 'shell', 'getprop', 'ro.product.model'],
                            capture_output=True, text=True, timeout=3
                        )
                        if device_info_result.returncode == 0:
                            result['device_info'] = device_info_result.stdout.strip()
                            print(f"📱 {ip} - Device: {result['device_info']}")
                    except:
                        pass
                    
                    # Only disconnect if requested (not in scan-only mode)
                    if disconnect_after_scan:
                        subprocess.run(
                            ['adb', 'disconnect', f'{ip}:{self.port}'],
                            capture_output=True, text=True, timeout=3
                        )
                else:
                    print(f"❌ {ip}:{self.port} - ADB not available")
                    
            except (subprocess.TimeoutExpired, subprocess.SubprocessError) as e:
                print(f"❌ {ip}:{self.port} - ADB check failed: {str(e)}")
        else:
            print(f"⚪ {ip} - No response")
        
        return result
    
    def connect_to_device(self, ip: str) -> Dict:
        """Connect to a specific device"""
        result = {
            'ip': ip,
            'connected': False,
            'response': '',
            'device_info': None
        }
        
        try:
            # Connect to device
            connect_result = subprocess.run(
                ['adb', 'connect', f'{ip}:{self.port}'],
                capture_output=True, text=True, timeout=10
            )
            
            if "connected" in connect_result.stdout.lower() or "already connected" in connect_result.stdout.lower():
                result['connected'] = True
                result['response'] = connect_result.stdout.strip()
                print(f"✅ {ip}:{self.port} - Connected successfully")
                
                # Get device information
                try:
                    device_info_result = subprocess.run(
                        ['adb', '-s', f'{ip}:{self.port}', 'shell', 'getprop', 'ro.product.model'],
                        capture_output=True, text=True, timeout=5
                    )
                    if device_info_result.returncode == 0:
                        result['device_info'] = device_info_result.stdout.strip()
                except:
                    pass
            else:
                result['response'] = connect_result.stdout.strip()
                print(f"❌ {ip}:{self.port} - Connection failed: {result['response']}")
                
        except (subprocess.TimeoutExpired, subprocess.SubprocessError) as e:
            result['response'] = str(e)
            print(f"❌ {ip}:{self.port} - Connection error: {str(e)}")
        
        return result
    
    def connect_all_devices(self, detected_devices: List[Dict], max_workers=10) -> List[Dict]:
        """Connect to all detected devices simultaneously"""
        if not detected_devices:
            print("❌ No devices to connect to")
            return []
        
        print(f"\n🔗 PHASE 2: Connecting to {len(detected_devices)} detected devices simultaneously...")
        print("=" * 60)
        
        connected_results = []
        self.connected_devices = []  # Reset connected devices list
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all connection tasks
            future_to_ip = {executor.submit(self.connect_to_device, device['ip']): device for device in detected_devices}
            
            # Collect results as they complete
            for future in as_completed(future_to_ip):
                device_data = future_to_ip[future]
                connection_result = future.result()
                connected_results.append(connection_result)
                
                # If connected successfully, add to connected devices
                if connection_result['connected']:
                    self.connected_devices.append({
                        'ip': connection_result['ip'],
                        'ping': True,
                        'adb_connected': True,
                        'adb_response': connection_result['response'],
                        'device_info': connection_result['device_info'] or device_data.get('device_info')
                    })
        
        print(f"\n📊 Connection Summary:")
        print(f"✅ Successfully connected: {len(self.connected_devices)}/{len(detected_devices)} devices")
        
        return connected_results
    
    def save_connected_devices(self, filename="connected_devices.json"):
        """Save connected device IPs to persistent storage"""
        try:
            # Load existing connected devices if file exists
            existing_devices = self.load_connected_devices(filename)
            
            # Create a set of existing IPs to avoid duplicates
            existing_ips = {device['ip'] for device in existing_devices}
            
            # Add new connected devices
            new_devices = []
            for device in self.connected_devices:
                if device['ip'] not in existing_ips:
                    new_devices.append(device)
                    existing_ips.add(device['ip'])
            
            # Combine existing and new devices
            all_devices = existing_devices + new_devices
            
            # Save to file
            with open(filename, 'w') as f:
                json.dump({
                    'last_updated': time.time(),
                    'total_devices': len(all_devices),
                    'connected_devices': all_devices
                }, f, indent=2)
            
            if new_devices:
                print(f"💾 {len(new_devices)} new device(s) saved to {filename}")
            else:
                print(f"💾 Device list updated (no new devices)")
                
        except Exception as e:
            print(f"❌ Error saving connected devices: {e}")
    
    def load_connected_devices(self, filename="connected_devices.json") -> List[Dict]:
        """Load previously connected device IPs from storage"""
        try:
            with open(filename, 'r') as f:
                data = json.load(f)
                return data.get('connected_devices', [])
        except FileNotFoundError:
            return []
        except Exception as e:
            print(f"❌ Error loading connected devices: {e}")
            return []
    
    def reconnect_saved_devices(self, filename="connected_devices.json") -> List[Dict]:
        """Reconnect to previously saved devices"""
        saved_devices = self.load_connected_devices(filename)
        
        if not saved_devices:
            print("📋 No previously saved devices found")
            return []
        
        print(f"🔄 PHASE 1: Reconnecting to {len(saved_devices)} saved devices...")
        print("=" * 60)
        
        reconnected_devices = []
        
        with ThreadPoolExecutor(max_workers=10) as executor:
            # Submit reconnection tasks for saved IPs
            future_to_device = {executor.submit(self.connect_to_device, device['ip']): device for device in saved_devices}
            
            # Collect results as they complete
            for future in as_completed(future_to_device):
                saved_device = future_to_device[future]
                connection_result = future.result()
                
                if connection_result['connected']:
                    # Add device info from saved data if not retrieved
                    if not connection_result['device_info']:
                        connection_result['device_info'] = saved_device.get('device_info', 'Unknown Device')
                    
                    reconnected_devices.append({
                        'ip': connection_result['ip'],
                        'ping': True,
                        'adb_connected': True,
                        'adb_response': connection_result['response'],
                        'device_info': connection_result['device_info']
                    })
        
        print(f"\n📊 Reconnection Summary:")
        print(f"✅ Successfully reconnected: {len(reconnected_devices)}/{len(saved_devices)} saved devices")
        
        if reconnected_devices:
            print("\n🎯 RECONNECTED DEVICES:")
            print("-" * 40)
            for device in reconnected_devices:
                device_name = device.get('device_info', 'Unknown Device')
                print(f"  📱 {device['ip']}:{self.port} - {device_name}")
        
        return reconnected_devices
    
    def scan_for_new_devices(self, exclude_ips: List[str], max_workers=20) -> List[Dict]:
        """Scan network for new devices, excluding already connected IPs"""
        print(f"\n🔍 PHASE 2: Scanning network for new devices...")
        print(f"Excluding {len(exclude_ips)} already connected IPs")
        print("=" * 60)
        
        ip_list = self.generate_ip_range()
        # Remove already connected IPs from scan list
        scan_ips = [ip for ip in ip_list if ip not in exclude_ips]
        
        print(f"📊 Scanning {len(scan_ips)} remaining IPs for new devices...")
        
        detected_devices = []
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all detection tasks
            future_to_ip = {executor.submit(self.detect_adb_device, ip, True): ip for ip in scan_ips}
            
            # Collect results as they complete
            for future in as_completed(future_to_ip):
                result = future.result()
                if result['adb_available']:
                    detected_devices.append(result)
        
        print(f"\n📊 New Device Detection Summary:")
        print(f"✅ Found {len(detected_devices)} new ADB-enabled devices")
        
        if detected_devices:
            print("\n🎯 NEW DETECTED DEVICES:")
            print("-" * 40)
            for device in detected_devices:
                device_name = device['device_info'] or 'Unknown Device'
                print(f"  📱 {device['ip']}:{self.port} - {device_name}")
        
        return detected_devices
    
    def scan_only(self, max_workers=20) -> List[Dict]:
        """Scan network for ADB devices without connecting"""
        print("🔍 SCAN ONLY MODE")
        print("=" * 60)
        print(f"Scanning IP range {self.ip_range_start} - {self.ip_range_end} for ADB devices...")
        print("=" * 60)
        
        ip_list = self.generate_ip_range()
        detected_devices = []
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all detection tasks
            future_to_ip = {executor.submit(self.detect_adb_device, ip, False): ip for ip in ip_list}
            
            # Collect results as they complete
            for future in as_completed(future_to_ip):
                result = future.result()
                if result['adb_available']:
                    detected_devices.append(result)
        
        # Display results
        print(f"\n📊 SCAN RESULTS:")
        print("=" * 50)
        print(f"📱 Total IPs scanned: {len(ip_list)}")
        print(f"✅ ADB-enabled devices found: {len(detected_devices)}")
        
        if detected_devices:
            print(f"\n🎯 DETECTED ADB DEVICES:")
            print("-" * 40)
            for i, device in enumerate(detected_devices, 1):
                device_name = device['device_info'] or 'Unknown Device'
                print(f"  {i}. 📱 {device['ip']}:{self.port} - {device_name}")
            
            print(f"\n💡 To connect to these devices, use:")
            print("-" * 40)
            for device in detected_devices:
                print(f"  adb connect {device['ip']}:{self.port}")
                
            print(f"\n🎮 Or use scrcpy directly:")
            print("-" * 40)
            for device in detected_devices:
                print(f"  scrcpy -s {device['ip']}:{self.port}")
        else:
            print(f"\n❌ No ADB-enabled devices found in the network")
            print("💡 Make sure:")
            print("  1. Devices are powered on and connected to the same network")
            print("  2. Wireless debugging is enabled on devices")
            print("  3. ADB TCP/IP mode is active on port 5555")
        
        return detected_devices
    
    def detect_and_connect_all(self) -> bool:
        """Complete workflow: Enable TCP, reconnect saved devices, scan for new devices"""
        print("🚀 DETECT & CONNECT ALL MODE")
        print("=" * 60)
        
        # Step 0: Enable wireless debugging on USB devices first (PARALLEL)
        print("\n🔧 Step 0: Enabling TCP/IP 5555 on all USB devices simultaneously...")
        usb_enabled = self.enable_wireless_debugging_parallel()
        
        if usb_enabled:
            print("\n⏳ Waiting 10 seconds for wireless debugging to initialize...")
            time.sleep(10)
        else:
            print("\n⚠️  No USB devices found, proceeding with saved devices and network scan...")
        
        # Phase 1: Reconnect to saved devices first
        self.connected_devices = []  # Reset connected devices list
        reconnected_devices = self.reconnect_saved_devices()
        
        # Add reconnected devices to main list
        self.connected_devices.extend(reconnected_devices)
        
        # Get list of already connected IPs to exclude from network scan
        connected_ips = [device['ip'] for device in reconnected_devices]
        
        # Phase 2: Scan network for new devices (excluding already connected IPs)
        new_detected_devices = self.scan_for_new_devices(connected_ips)
        
        # Phase 3: Connect to new detected devices
        if new_detected_devices:
            print(f"\n🔗 PHASE 3: Connecting to {len(new_detected_devices)} new devices simultaneously...")
            print("=" * 60)
            
            new_connected_results = []
            with ThreadPoolExecutor(max_workers=10) as executor:
                # Submit all connection tasks for new devices
                future_to_ip = {executor.submit(self.connect_to_device, device['ip']): device for device in new_detected_devices}
                
                # Collect results as they complete
                for future in as_completed(future_to_ip):
                    device_data = future_to_ip[future]
                    connection_result = future.result()
                    new_connected_results.append(connection_result)
                    
                    # If connected successfully, add to connected devices
                    if connection_result['connected']:
                        self.connected_devices.append({
                            'ip': connection_result['ip'],
                            'ping': True,
                            'adb_connected': True,
                            'adb_response': connection_result['response'],
                            'device_info': connection_result['device_info'] or device_data.get('device_info')
                        })
            
            new_connections_count = len([r for r in new_connected_results if r['connected']])
            print(f"\n📊 New Connections Summary:")
            print(f"✅ Successfully connected to new devices: {new_connections_count}/{len(new_detected_devices)}")
        
        # Phase 4: Display final results and save
        if self.connected_devices:
            print(f"\n✨ FINAL RESULTS:")
            print("-" * 50)
            print(f"🔄 Reconnected devices: {len(reconnected_devices)}")
            print(f"🆕 New connected devices: {len(self.connected_devices) - len(reconnected_devices)}")
            print(f"📱 Total connected devices: {len(self.connected_devices)}")
            
            print(f"\n🎯 ALL CONNECTED DEVICES:")
            print("-" * 40)
            for i, device in enumerate(self.connected_devices, 1):
                device_name = device.get('device_info', 'Unknown Device')
                status = "🔄" if device['ip'] in connected_ips else "🆕"
                print(f"  {i}. {status} {device['ip']}:{self.port} - {device_name}")
            
            print(f"\n🎮 Ready for scrcpy! Use these commands:")
            print("-" * 40)
            for device in self.connected_devices:
                print(f"  scrcpy -s {device['ip']}:{self.port}")
            
            # Save all connected devices (including new ones)
            print(f"\n💾 Saving device list...")
            self.save_connected_devices()
            
            return True
        else:
            print("\n❌ No devices connected")
            print("💡 Make sure:")
            print("  1. Devices are powered on and connected to the same network")
            print("  2. Wireless debugging is enabled on devices")
            print("  3. USB devices are connected if you want to enable TCP/IP mode")
            return False

def main():
    print("🤖 ADB TCP/IP Scanner and Connector")
    print("=" * 50)
    
    scanner = ADBScanner()
    
    # Check if ADB is installed
    if not scanner.check_adb_installed():
        sys.exit(1)
    
    while True:
        print("\n📋 OPTIONS:")
        print("1. 🔍 Detect & Connect All (Enable TCP + Scan + Connect)")
        print("2. 🔍 Scan Only (Scan network for ADB devices without connecting)")
        print("3. Exit")
        
        choice = input("\nSelect option (1-3): ").strip()
        
        if choice == "1":
            # Detect and connect all devices
            scanner.detect_and_connect_all()
            
        elif choice == "2":
            # Scan only
            scanner.scan_only()
            
        elif choice == "3":
            print("👋 Goodbye!")
            break
            
        else:
            print("❌ Invalid option")
        
        # Ask if user wants to continue
        if choice != "3":
            continue_choice = input("\nPress Enter to continue or 'q' to quit: ").strip().lower()
            if continue_choice == 'q':
                print("👋 Goodbye!")
                break

if __name__ == "__main__":
    main() 
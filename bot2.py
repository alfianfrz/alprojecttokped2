import uiautomator2 as u2
import time
import logging
from typing import List, Dict, Optional, Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
import re
import os
import subprocess
import random
import faker
import base64
import imaplib
import email
import email.message
import requests
import datetime
import email.utils

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ADBBot:
    
    def __init__(self, log_callback: Optional[Callable[[str], None]] = None, max_workers: int = 20):
        self.log_callback = log_callback
        self.devices = {}  # Store connected devices
        self.max_workers = max_workers  # Maximum concurrent workers
        self.log_lock = threading.Lock()  # Thread-safe logging
        self.accounts = []  # Store loaded accounts
        self.accounts_lock = threading.Lock()  # Thread-safe access to accounts
        self.device_index_counter = 0  # Counter for assigning email indices
        self.device_index_lock = threading.Lock()  # Thread-safe counter
        self.addresses = []  # Store loaded addresses
        self.addresses_lock = threading.Lock()  # Thread-safe access to addresses
        
        # Add new properties for alamat2.txt
        self.addresses2 = []  # Store loaded addresses from alamat2.txt
        self.addresses2_lock = threading.Lock()  # Thread-safe access to addresses2
        
    def log(self, message: str):
        with self.log_lock:  # Thread-safe logging
            if self.log_callback:
                self.log_callback(message)
            else:
                logger.info(message)
                print(message)
    
    def load_addresses(self) -> bool:
        """
        Load addresses from alamat.txt file
        Returns True if successful, False otherwise
        """
        try:
            alamat_file = "alamat.txt"
            if not os.path.exists(alamat_file):
                self.log(f"❌ File {alamat_file} tidak ditemukan")
                return False
            
            with open(alamat_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            addresses = []
            for line_num, line in enumerate(lines, 1):
                line = line.strip()
                if line:  # Non-empty line
                    addresses.append(line)
            
            with self.addresses_lock:
                self.addresses = addresses
                
            self.log(f"✅ Berhasil memuat {len(addresses)} alamat dari {alamat_file}")
            return True
            
        except Exception as e:
            self.log(f"❌ Error memuat alamat: {str(e)}")
            return False
    
    def get_and_remove_address(self) -> Optional[str]:
        """
        Get next available address and remove it from both memory and file
        Returns address string or None if not available
        """
        with self.addresses_lock:
            if not self.addresses:
                self.log(f"⚠️ Tidak ada alamat tersedia")
                return None
            
            # Get first address
            address = self.addresses.pop(0)
            
            # Update the file by writing remaining addresses
            try:
                alamat_file = "alamat.txt"
                with open(alamat_file, 'w', encoding='utf-8') as f:
                    for remaining_address in self.addresses:
                        f.write(remaining_address + '\n')
                
                self.log(f"📍 Alamat '{address}' diambil dan dihapus dari file (sisa: {len(self.addresses)})")
                return address
                
            except Exception as e:
                # If file update fails, put address back to avoid losing it
                self.addresses.insert(0, address)
                self.log(f"❌ Error updating alamat.txt: {str(e)}")
                return None

    def load_addresses2(self) -> bool:
        """
        Load addresses from alamat2.txt file
        Returns True if successful, False otherwise
        """
        try:
            alamat_file = "alamat2.txt"
            if not os.path.exists(alamat_file):
                self.log(f"❌ File {alamat_file} tidak ditemukan")
                return False
            
            with open(alamat_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            addresses = []
            for line_num, line in enumerate(lines, 1):
                line = line.strip()
                if line:  # Non-empty line
                    addresses.append(line)
            
            with self.addresses2_lock:
                self.addresses2 = addresses
                
            self.log(f"✅ Berhasil memuat {len(addresses)} alamat dari {alamat_file}")
            return True
            
        except Exception as e:
            self.log(f"❌ Error memuat alamat2: {str(e)}")
            return False
    
    def get_and_remove_address2(self) -> Optional[str]:
        """
        Get next available address from alamat2.txt and remove it from both memory and file
        Returns address string or None if not available
        """
        with self.addresses2_lock:
            if not self.addresses2:
                self.log(f"⚠️ Tidak ada alamat tersedia di alamat2.txt")
                return None
            
            # Get first address
            address = self.addresses2.pop(0)
            
            # Update the file by writing remaining addresses
            try:
                alamat_file = "alamat2.txt"
                with open(alamat_file, 'w', encoding='utf-8') as f:
                    for remaining_address in self.addresses2:
                        f.write(remaining_address + '\n')
                
                self.log(f"📍 Alamat '{address}' diambil dan dihapus dari alamat2.txt (sisa: {len(self.addresses2)})")
                return address
                
            except Exception as e:
                # If file update fails, put address back to avoid losing it
                self.addresses2.insert(0, address)
                self.log(f"❌ Error updating alamat2.txt: {str(e)}")
                return None

    def load_accounts(self) -> bool:
        """
        Load accounts from akun.txt file
        Supports both formats:
        - email:password:refresh_token:client_id (priority format)
        - email|password (fallback format)
        Returns True if successful, False otherwise
        """
        try:
            akun_file = "akun.txt"
            if not os.path.exists(akun_file):
                self.log(f"❌ File {akun_file} tidak ditemukan")
                return False
            
            with open(akun_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            accounts = []
            for line_num, line in enumerate(lines, 1):
                line = line.strip()
                if not line:  # Skip empty lines
                    continue
                    
                # Try colon format first (email:password:refresh_token:client_id)
                if ':' in line:
                    parts = line.split(':')
                    if len(parts) >= 2:  # At least email and password
                        email = parts[0].strip()
                        password = parts[1].strip()
                        accounts.append({"email": email, "password": password})
                        continue
                
                # Try pipe format as fallback (email|password)
                if '|' in line:
                    parts = re.split(r'\|', line)
                    if len(parts) >= 2:
                        email = parts[0].strip()
                        password = parts[1].strip()
                        accounts.append({"email": email, "password": password})
                        continue
                
                # If neither format works, log warning
                self.log(f"⚠️ Format tidak valid pada baris {line_num}: {line[:50]}...")
            
            with self.accounts_lock:
                self.accounts = accounts
                
            self.log(f"✅ Berhasil memuat {len(accounts)} akun dari {akun_file}")
            return True
            
        except Exception as e:
            self.log(f"❌ Error memuat akun: {str(e)}")
            return False
    
    def get_account_for_device(self, device_index: int) -> Optional[Dict[str, str]]:
        """
        Get account for specific device index
        Returns account dict or None if not available
        """
        with self.accounts_lock:
            if 0 <= device_index < len(self.accounts):
                return self.accounts[device_index]
            else:
                self.log(f"⚠️ Tidak ada akun untuk device index {device_index} (total akun: {len(self.accounts)})")
                return None
    
    def get_next_device_index(self) -> int:
        """
        Get next device index in thread-safe manner
        """
        with self.device_index_lock:
            index = self.device_index_counter
            self.device_index_counter += 1
            return index
    
    def reset_device_index(self):
        """
        Reset device index counter
        """
        with self.device_index_lock:
            self.device_index_counter = 0
    
    def force_portrait(self, d, device_id: str):
        """
        Force device to portrait orientation with comprehensive auto-rotation disabling
        """
        try:
            # First try uiautomator2 methods
            d.set_orientation("portrait")
            d.set_orientation("n")
            d.set_orientation(0)  # 0 = portrait
        except Exception as e:
            self.log(f"⚠️ uiautomator2 orientation failed for {device_id}: {str(e)}")
        
        # Always run comprehensive ADB commands to ensure auto-rotation is completely disabled
        try:
            # Target specific device with -s flag
            adb_commands = [
                # Disable accelerometer rotation (main auto-rotation setting)
                ["adb", "-s", device_id, "shell", "settings", "put", "system", "accelerometer_rotation", "0"],
                # Set user rotation to portrait (0 = portrait, 1 = landscape left, 2 = reverse portrait, 3 = landscape right)
                ["adb", "-s", device_id, "shell", "settings", "put", "system", "user_rotation", "0"],
                # Force portrait orientation via content provider
                ["adb", "-s", device_id, "shell", "content", "insert", "--uri", "content://settings/system", "--bind", "name:s:user_rotation", "--bind", "value:i:0"],
                # Additional system settings to lock orientation
                ["adb", "-s", device_id, "shell", "settings", "put", "system", "screen_orientation", "0"],
                # Disable auto-rotate via secure settings (for newer Android versions)
                ["adb", "-s", device_id, "shell", "settings", "put", "secure", "accelerometer_rotation", "0"],
            ]
            
            success_count = 0
            for cmd in adb_commands:
                try:
                    result = subprocess.run(cmd, capture_output=True, text=True, timeout=5, check=False)
                    if result.returncode == 0:
                        success_count += 1
                except Exception:
                    continue
            
            self.log(f"🔒 Auto-rotation disabled for {device_id} ({success_count}/{len(adb_commands)} commands successful)")
            
            # Additional verification - try to read back the settings
            try:
                verify_result = subprocess.run(["adb", "-s", device_id, "shell", "settings", "get", "system", "accelerometer_rotation"], 
                                             capture_output=True, text=True, timeout=3, check=False)
                if verify_result.returncode == 0:
                    current_setting = verify_result.stdout.strip()
                    if current_setting == "0":
                        self.log(f"✅ Auto-rotation successfully disabled for {device_id}")
                    else:
                        self.log(f"⚠️ Auto-rotation setting verification failed for {device_id} (current: {current_setting})")
            except Exception:
                pass
                
        except Exception as e:
            self.log(f"⚠️ Warning: Could not disable auto-rotation for {device_id}: {str(e)}")

    def ensure_portrait_orientation(self, device: u2.Device, device_id: str):
        """
        Ensure device stays in portrait orientation - call this before critical operations
        """
        try:
            # Re-apply portrait orientation
            self.force_portrait(device, device_id)
            
            # Additional uiautomator2 orientation enforcement
            device.orientation = "portrait"
            
            # Small delay to let orientation settle
            time.sleep(1)
            
        except Exception as e:
            self.log(f"⚠️ Could not ensure portrait orientation for {device_id}: {str(e)}")

    def connect_device(self, device_id: str) -> Optional[u2.Device]:
        try:
            if device_id not in self.devices:
                self.log(f"🔌 Connecting to device {device_id}...")
                device = u2.connect(device_id)
                
                # Apply comprehensive portrait orientation
                self.force_portrait(device, device_id)
                
                # Test connection
                device_info = device.info
                self.log(f"✅ Connected to {device_info.get('productName', 'Unknown')} - {device_id}")
                self.devices[device_id] = device
                
            return self.devices[device_id]
            
        except Exception as e:
            self.log(f"❌ Failed to connect to {device_id}: {str(e)}")
            return None
    
    def disconnect_device(self, device_id: str):
        if device_id in self.devices:
            try:
                del self.devices[device_id]
                self.log(f"🔌 Disconnected from {device_id}")
            except Exception as e:
                self.log(f"⚠️ Error disconnecting from {device_id}: {str(e)}")
    
    def wait_for_element(self, device: u2.Device, selector, timeout: int = 10) -> bool:
        try:
            return device(**selector).wait(timeout=timeout)
        except Exception:
            return False
    
    def wait_element_timeout(self, device: u2.Device, xpath: str, timeout: int = 15) -> bool:

        try:
            element = device.xpath(xpath)
            return element.wait(timeout=timeout)
        except Exception:
            return False
    
    def wait_element(self, device: u2.Device, xpath: str, timeout: int = 15) -> bool:

        return self.wait_element_timeout(device, xpath, timeout)
    
    def safe_click(self, device: u2.Device, selector, timeout: int = 5) -> bool:
        try:
            if self.wait_for_element(device, selector, timeout):
                device(**selector).click()
                time.sleep(1)  # Small delay after click
                return True
            return False
        except Exception as e:
            self.log(f"❌ Click failed: {str(e)}")
            return False
    
    def _single_device_hotmail_login(self, device_id: str) -> bool:
        self.log(f"📧 Starting Hotmail login on {device_id}...")
        
        try:
            # Get device index and account
            device_index = self.get_next_device_index()
            account = self.get_account_for_device(device_index)
            
            if not account:
                self.log(f"❌ Tidak ada akun untuk {device_id} (index {device_index})")
                return False
                
            email = account["email"]
            password = account["password"]
            self.log(f"📧 Using email {email} for {device_id}")
            
            # Connect to device
            device = self.connect_device(device_id)
            if not device:
                return False
            
            # Ensure portrait orientation before starting
            self.ensure_portrait_orientation(device, device_id)
            
            # Launch Hotmail app
            self.log(f"📱 Launching Hotmail app on {device_id}...")
            
            try:
                device.app_start("com.microsoft.outlooklite")
                self.log(f"✅ Hotmail app launched on {device_id}")
                time.sleep(5)  # Wait for app to load
                
                # Re-ensure portrait after app launch
                self.ensure_portrait_orientation(device, device_id)
                
            except Exception as e:
                self.log(f"❌ Failed to launch Hotmail app on {device_id}: {str(e)}")
                return False
            
            # Define XPath selectors
            add_account_xpath = '//*[@resource-id="com.microsoft.outlooklite:id/add_account_button"]'
            maybe_later_xpath = '//*[@resource-id="com.microsoft.outlooklite:id/maybeLater"]'
            email_field_xpath = '//*[@resource-id="com.microsoft.outlooklite:id/emailAddressEditText"]'
            continue_xpath = '//*[@resource-id="com.microsoft.outlooklite:id/continueButton"]'
            
            # Wait for and click add account button
            self.log(f"🔍 Looking for add account button on {device_id}...")
            
            if self.wait_element(device, add_account_xpath, timeout=15):
                # Ensure portrait before clicking
                self.ensure_portrait_orientation(device, device_id)
                
                device.xpath(add_account_xpath).click()
                self.log(f"✅ Berhasil mengklik tombol add account pada {device_id}")
                
                # After clicking add account, look for maybe later button
                self.log(f"🔍 Looking for maybe later button on {device_id}...")
                
                if self.wait_element(device, maybe_later_xpath, timeout=15):
                    # Ensure portrait before clicking
                    self.ensure_portrait_orientation(device, device_id)
                    
                    device.xpath(maybe_later_xpath).click()
                    self.log(f"✅ Berhasil mengklik tombol maybe later pada {device_id}")
                    
                    # Wait for email field and input email
                    self.log(f"🔍 Looking for email field on {device_id}...")
                    time.sleep(2)  # Small delay after maybe later click
                    
                    if self.wait_element(device, email_field_xpath, timeout=15):
                        # Ensure portrait before interacting with input field
                        self.ensure_portrait_orientation(device, device_id)
                        
                        # Clear field first then input email
                        email_element = device.xpath(email_field_xpath)
                        email_element.click()
                        time.sleep(0.5)
                        
                        # Clear existing text
                        device.send_keys("", clear=True)
                        time.sleep(0.5)
                        
                        # Input email
                        device.send_keys(email)
                        self.log(f"✅ Email {email} berhasil diinput pada {device_id}")
                        
                        time.sleep(1)  # Small delay after input
                        if self.wait_element(device, continue_xpath, timeout=15):
                            self.ensure_portrait_orientation(device, device_id)
                            device.xpath(continue_xpath).click()
                            self.log(f"✅ Berhasil mengklik tombol continue pada {device_id}")
                            
                            # Wait for password field and input password
                            self.log(f"🔍 Looking for password field on {device_id}...")
                            password_field_xpath = '(//android.widget.EditText)[2]'
                            next_button_xpath = '//*[@text="Next"]'
                            
                            if self.wait_element(device, password_field_xpath, timeout=15):
                                self.ensure_portrait_orientation(device, device_id)
                                
                                # Click password field and input password
                                password_element = device.xpath(password_field_xpath)
                                password_element.click()
                                time.sleep(0.5)
                                
                                # Clear existing text and input password
                                device.send_keys("", clear=True)
                                time.sleep(0.5)
                                device.send_keys(password)
                                self.log(f"✅ Password berhasil diinput pada {device_id}")
                                
                                time.sleep(1)  # Small delay after password input
                                
                                # Click Next button
                                if self.wait_element(device, next_button_xpath, timeout=15):
                                    self.ensure_portrait_orientation(device, device_id)
                                    device.xpath(next_button_xpath).click()
                                    self.log(f"✅ Berhasil mengklik tombol Next pada {device_id}")
                                    return True
                                else:
                                    self.log(f"⏰ Tombol Next tidak ditemukan pada {device_id} (timeout 15s)")
                                    return True  # Still consider success if password was entered
                                    
                            else:
                                self.log(f"⏰ Field password tidak ditemukan pada {device_id} (timeout 15s)")
                                return True  # Still consider success if continue was clicked
                                
                        else:
                            self.log(f"⏰ Tombol continue tidak ditemukan pada {device_id} (timeout 15s)")
                            return True
                        
                    else:
                        self.log(f"⏰ Field email tidak ditemukan pada {device_id} (timeout 15s)")
                        return False
                        
                else:
                    self.log(f"⏰ Tombol maybe later tidak ditemukan pada {device_id} (timeout 15s)")
                    return False
                    
            else:
                self.log(f"⏰ Tombol add account tidak ditemukan pada {device_id} (timeout 15s)")
                return False
            

        except Exception as e:
            self.log(f"❌ Hotmail login failed on {device_id}: {str(e)}")
            return False

        

    def _single_device_tokped_register(self, device_id: str) -> bool:
        """
        Register Tokped for a single device (worker function)
        """
        self.log(f"🛒 Starting Tokped registration on {device_id}...")
        
        try:
            # Get device index and account (same as hotmail login)
            device_index = self.get_next_device_index()
            account = self.get_account_for_device(device_index)
            
            if not account:
                self.log(f"❌ Tidak ada akun untuk {device_id} (index {device_index})")
                return False
                
            email = account["email"]
            self.log(f"📧 Using email {email} for {device_id}")
            
            # Connect to device
            device = self.connect_device(device_id)
            if not device:
                return False
            
            # Ensure portrait orientation before starting
            self.ensure_portrait_orientation(device, device_id)
            
            # Variable to track if we need to retry
            retry_count = 0
            max_retries = 3  # Allow up to 2 retries
            
            while retry_count <= max_retries:
                # Launch Tokopedia app
                self.log(f"📱 Launching Tokopedia app on {device_id} (attempt {retry_count + 1})...")
                
                try:
                    device.app_start("com.tokopedia.tkpd")
                    self.log(f"✅ Tokopedia app launched on {device_id}")
                    time.sleep(5)  # Wait for app to load
                    
                    # Re-ensure portrait after app launch
                    self.ensure_portrait_orientation(device, device_id)
                    
                except Exception as e:
                    self.log(f"❌ Failed to launch Tokopedia app on {device_id}: {str(e)}")
                    return False
                
                # Define XPath selectors
                onboarding_button_xpath = '//*[@resource-id="com.tokopedia.tkpd.df_base:id/buttonGlobalDynamicOnbaording"]'
                email_field_xpath = '//*[@resource-id="com.tokopedia.tkpd:id/text_field_input"]'
                register_button_xpath = '//*[@resource-id="com.tokopedia.tkpd:id/register_btn"]'
                
                # Step 1: Check if onboarding button exists and click it
                self.log(f"🔍 Looking for onboarding button on {device_id}...")
                
                if self.wait_element(device, onboarding_button_xpath, timeout=15):
                    self.ensure_portrait_orientation(device, device_id)
                    device.xpath(onboarding_button_xpath).click()
                    self.log(f"✅ Berhasil mengklik tombol onboarding pada {device_id}")
                    
                    # Step 3: Click coordinates [93,1666][1291,1862]
                    self.log(f"👆 Clicking coordinates [93,1666][1291,1862] on {device_id}...")
                    try:
                        # Calculate center point of the rectangle
                        center_x = (93 + 1291) // 2
                        center_y = (1666 + 1862) // 2
                        
                        self.ensure_portrait_orientation(device, device_id)
                        device.click(center_x, center_y)
                        self.log(f"✅ Berhasil mengklik koordinat ({center_x}, {center_y}) pada {device_id}")
                        
                    except Exception as e:
                        self.log(f"❌ Failed to click coordinates on {device_id}: {str(e)}")
                        return False
                    
                    # Step 4: Wait for email field and input email
                    self.log(f"🔍 Looking for email field on {device_id}...")
                    
                    if self.wait_element(device, email_field_xpath, timeout=15):
                        self.ensure_portrait_orientation(device, device_id)
                        
                        # Click email field and input email
                        email_element = device.xpath(email_field_xpath)
                        email_element.click()
                        time.sleep(0.5)
                        
                        # Clear existing text
                        device.send_keys("", clear=True)
                        time.sleep(0.5)
                        
                        # Input email
                        device.send_keys(email)
                        self.log(f"✅ Email {email} berhasil diinput pada {device_id}")
                        time.sleep(1)  # Small delay after email input
                        
                        # Step 5: Click register button
                        self.log(f"🔍 Looking for register button on {device_id}...")
                        
                        if self.wait_element(device, register_button_xpath, timeout=15):
                            self.ensure_portrait_orientation(device, device_id)
                            device.xpath(register_button_xpath).click()
                            self.log(f"✅ Berhasil mengklik tombol register pada {device_id}")
                            time.sleep(5)
                            # Wait for OTP field and get OTP from email
                            self.log(f"📧 Waiting for OTP field and getting OTP from email for {email}...")
                            otp_field_xpath = '//*[@resource-id="com.tokopedia.tkpd:id/pin_wrapper"]'
                            
                            if self.wait_element(device, otp_field_xpath, timeout=30):
                                self.log(f"✅ OTP field found on {device_id}")
                                
                                # Get OTP from email with retry mechanism
                                self.log(f"📧 Reading OTP from email for {email}...")
                                otp = None
                                max_otp_retries = 3
                                otp_retry_count = 0
                                
                                while otp_retry_count < max_otp_retries and not otp:
                                    otp_retry_count += 1
                                    self.log(f"📧 OTP attempt {otp_retry_count}/{max_otp_retries} for {email}...")
                                    
                                    otp = self.get_otp_from_email(email)
                                    
                                    if not otp:
                                        if otp_retry_count < max_otp_retries:
                                            self.log(f"⏰ OTP tidak ditemukan, menunggu 10 detik sebelum retry {otp_retry_count + 1}...")
                                            time.sleep(10)  # Wait 10 seconds before retry
                                        else:
                                            self.log(f"❌ Gagal mendapatkan OTP setelah {max_otp_retries} percobaan untuk {device_id}")
                                            break
                                    else:
                                        self.log(f"✅ OTP berhasil ditemukan pada percobaan ke-{otp_retry_count}")
                                
                                if otp:
                                    self.log(f"✅ OTP received: {otp} for {device_id}")
                                    
                                    # Input OTP to the field
                                    self.ensure_portrait_orientation(device, device_id)
                                    otp_element = device.xpath(otp_field_xpath)
                                    otp_element.click()
                                    time.sleep(0.5)
                                    
                                    # Clear existing text and input OTP
                                    device.send_keys("", clear=True)
                                    time.sleep(0.5)
                                    device.send_keys(otp)
                                    self.log(f"✅ OTP {otp} berhasil diinput pada {device_id}")
                                    
                                    # Step 7: Fill in name field
                                    self.log(f"👤 Looking for name field on {device_id}...")
                                    name_field_xpath = '//*[@resource-id="com.tokopedia.tkpd:id/wrapper_name"]'
                                    
                                    if self.wait_element(device, name_field_xpath, timeout=15):
                                        self.ensure_portrait_orientation(device, device_id)
                                        
                                        # Generate random Indonesian first name
                                        indonesian_first_names = [
                                            'Ahmad', 'Budi', 'Citra', 'Dian', 'Eka',
                                            'Fajar', 'Gita', 'Hendra', 'Indira', 'Joko',
                                            'Kartika', 'Lestari', 'Made', 'Nur', 'Omar',
                                            'Putri', 'Qori', 'Rina', 'Sari', 'Taufik',
                                            'Umar', 'Vina', 'Wawan', 'Yani', 'Zaki',
                                            'Andi', 'Bayu', 'Candra', 'Dewi', 'Eko',
                                            'Fitri', 'Gilang', 'Hani', 'Irfan', 'Jihan',
                                            'Rizki', 'Santoso', 'Dewi', 'Pratama', 'Sari',
                                            'Nugraha', 'Permata', 'Wijaya', 'Susilo', 'Putri',
                                            'Wulan', 'Gunawan', 'Hidayah', 'Hakim', 'Ayu',
                                            'Rahman', 'Safitri', 'Indah', 'Hidayat', 'Bakri',
                                            'Maharani', 'Setiawan', 'Kusuma', 'Maulana', 'Saputra',
                                            'Kirana', 'Lestari', 'Prasetyo', 'Handayani', 'Ramadhan',
                                            'Permatasari', 'Aulia', 'Daus', 'Abdul', 'Deni'
                                        ]
                                        
                                        # Generate random name using Indonesian first name + random locale last name
                                        first_name = random.choice(indonesian_first_names)
                                        
                                        # Initialize both fakers for random locale selection
                                        fake_id = faker.Faker('id_ID')  # Indonesian locale
                                        fake_en = faker.Faker('en_US')  # English locale
                                        
                                        # Random choice between id_ID and en_US for last name (50-50 chance)
                                        if random.choice([True, False]):
                                            last_name = fake_id.last_name()
                                        else:
                                            last_name = fake_en.last_name()
                                        
                                        random_name = f"{first_name} {last_name}"
                                        
                                        name_element = device.xpath(name_field_xpath)
                                        name_element.click()
                                        time.sleep(0.5)
                                        
                                        # Clear existing text and input name
                                        device.send_keys("", clear=True)
                                        time.sleep(0.5)
                                        device.send_keys(random_name)
                                        self.log(f"✅ Nama '{random_name}' berhasil diinput pada {device_id}")
                                        
                                        # Step 8: Fill in password field
                                        self.log(f"🔒 Looking for password field on {device_id}...")
                                        password_field_xpath = '//*[@resource-id="com.tokopedia.tkpd:id/wrapper_password"]'
                                        
                                        if self.wait_element(device, password_field_xpath, timeout=15):
                                            self.ensure_portrait_orientation(device, device_id)
                                            
                                            password = "Bandung12@"
                                            
                                            password_element = device.xpath(password_field_xpath)
                                            password_element.click()
                                            time.sleep(0.5)
                                            
                                            # Clear existing text and input password
                                            device.send_keys("", clear=True)
                                            time.sleep(0.5)
                                            device.send_keys(password)
                                            self.log(f"✅ Password berhasil diinput pada {device_id}")
                                            
                                            # Step 9: Click final register button
                                            self.log(f"🔍 Looking for final register button on {device_id}...")
                                            final_register_xpath = '//*[@resource-id="com.tokopedia.tkpd:id/register_button"]'
                                            
                                            if self.wait_element(device, final_register_xpath, timeout=15):
                                                self.ensure_portrait_orientation(device, device_id)
                                                device.xpath(final_register_xpath).click()
                                                self.log(f"✅ Berhasil mengklik tombol register final pada {device_id}")
                                                
                                                self.log(f"🎉 Tokped registration FULLY completed on {device_id}")
                                                return True
                                            else:
                                                self.log(f"⏰ Tombol register final tidak ditemukan pada {device_id} (timeout 15s)")
                                                return True  # Still consider success if name and password were filled
                                        else:
                                            self.log(f"⏰ Field password tidak ditemukan pada {device_id} (timeout 15s)")
                                            return True  # Still consider success if name was filled
                                    else:
                                        self.log(f"⏰ Field nama tidak ditemukan pada {device_id} (timeout 15s)")
                                        return True  # Still consider success if OTP was entered
                                else:
                                    self.log(f"❌ Gagal mendapatkan OTP dari email untuk {device_id}")
                                    return False
                            else:
                                self.log(f"⏰ OTP field tidak ditemukan pada {device_id} (timeout 30s)")
                                return True
                            
                        else:
                            self.log(f"⏰ Tombol register tidak ditemukan pada {device_id}")
                            return False
                            
                    else:
                        self.log(f"⏰ Field email tidak ditemukan pada {device_id} (timeout 15s)")
                        return False
                        
                else:
                    # Onboarding button not found - implement retry mechanism
                    self.log(f"⏰ Tombol onboarding tidak ditemukan pada {device_id} (timeout 15s)")
                    
                    if retry_count < max_retries:
                        self.log(f"🔄 Mulai ulang dari awal untuk {device_id} (retry {retry_count + 1}/{max_retries})...")
                        
                        # Step 1: Close Tokopedia app
                        self.log(f"🔄 Closing Tokopedia app on {device_id}...")
                        try:
                            device.app_stop("com.tokopedia.tkpd")
                            time.sleep(2)
                            self.log(f"✅ Tokopedia app closed on {device_id}")
                        except Exception as e:
                            self.log(f"⚠️ Warning: Could not close Tokopedia app on {device_id}: {str(e)}")
                        
                        # Step 2: Clear app data using pm clear
                        self.log(f"🧹 Clearing Tokopedia app data on {device_id}...")
                        try:
                            result = subprocess.run(
                                ["adb", "-s", device_id, "shell", "pm", "clear", "com.tokopedia.tkpd"], 
                                capture_output=True, text=True, timeout=10, check=False
                            )
                            if result.returncode == 0:
                                self.log(f"✅ App data cleared successfully on {device_id}")
                            else:
                                self.log(f"⚠️ Warning: App data clear may have failed on {device_id}: {result.stderr}")
                            time.sleep(3)  # Wait for clear to complete
                        except Exception as e:
                            self.log(f"⚠️ Warning: Could not clear app data on {device_id}: {str(e)}")
                        
                        # Increment retry count and continue loop to restart
                        retry_count += 1
                        self.log(f"🔄 Restarting registration process for {device_id}...")
                        continue
                    else:
                        # Max retries reached
                        self.log(f"❌ Max retries reached for {device_id}. Registration failed.")
                        return False
                
                # If we reach here without hitting the onboarding button not found case, break out of retry loop
                break
                
        except Exception as e:
            self.log(f"❌ Tokped registration failed on {device_id}: {str(e)}")
            return False

        # If we reach this point, something went wrong
        return False

    def _single_device_ritual_reboot(self, device_id: str) -> bool:
        self.log(f"🎭 Starting ritual reboot on {device_id}...")
        
        try:
            # Connect to device
            device = self.connect_device(device_id)
            if not device:
                return False
            
            # Placeholder implementation - Expand this with actual ritual logic
            self.log(f"🎭 Ritual reboot logic for {device_id} (to be implemented)")
            time.sleep(3)  # Simulate work
            
            self.log(f"✅ Ritual reboot completed on {device_id}")
            return True
            
        except Exception as e:
            self.log(f"❌ Ritual reboot failed on {device_id}: {str(e)}")
            return False

    def _single_device_ritual_no_reboot(self, device_id: str) -> bool:
        self.log(f"🎯 Starting ritual (no reboot) on {device_id}...")
        
        try:
            # Connect to device
            device = self.connect_device(device_id)
            if not device:
                return False
            
            # Placeholder implementation - Expand this with actual ritual logic
            self.log(f"🎯 Ritual (no reboot) logic for {device_id} (to be implemented)")
            time.sleep(2)  # Simulate work
            
            self.log(f"✅ Ritual (no reboot) completed on {device_id}")
            return True
            
        except Exception as e:
            self.log(f"❌ Ritual (no reboot) failed on {device_id}: {str(e)}")
            return False

    def _single_device_isi_alamat(self, device_id: str) -> bool:
        """
        Navigate to Isi Alamat (Fill Address) activity for a single device (worker function)
        """
        self.log(f"📍 Starting Isi Alamat on {device_id}...")
        
        try:
            # Get address for this device
            address = self.get_and_remove_address()
            if not address:
                self.log(f"❌ Tidak ada alamat tersedia untuk {device_id}")
                return False
            
            self.log(f"📍 Using address '{address}' for {device_id}")
            
            # Connect to device
            device = self.connect_device(device_id)
            if not device:
                return False
            
            # Ensure portrait orientation before starting
            self.ensure_portrait_orientation(device, device_id)
             
            
            # Navigate to account tab using specific xpath
            akun_xpath = '//*[@text="Akun"]'
            setting_xpath = '//*[@resource-id="com.tokopedia.tkpd:id/btn_settings"]'
            daftar_alamat_xpath = '//*[@text="Daftar Alamat"]'
            tambah_alamat_xpath = '//*[@text="Tambah Alamat"]'
            search_field_xpath = '//*[@resource-id="com.tokopedia.tkpd:id/searchbar_textfield"]'
                                            # Try to click autocomplete items
            autocomplete_3th_xpath = '(//*[@resource-id="com.tokopedia.tkpd.df_base:id/rl_autocomplete_item"])[3]'
            autocomplete_2rd_xpath = '(//*[@resource-id="com.tokopedia.tkpd.df_base:id/rl_autocomplete_item"])[2]'
            pilih_lokasi_xpath = '//*[@resource-id="com.tokopedia.tkpd.df_base:id/btn_primary"]'

            # First try to click Akun tab
            if self.wait_element(device, akun_xpath, timeout=10):
                self.ensure_portrait_orientation(device, device_id)
                device.xpath(akun_xpath).click()
                self.log(f"✅ Berhasil mengklik tombol akun pada {device_id}")
            else:
                self.log(f"⏰ Tombol akun tidak ditemukan pada {device_id} (timeout 10s) - melanjutkan proses...")
                
            # Then try to click Settings button
            if self.wait_element(device, setting_xpath, timeout=10):
                self.ensure_portrait_orientation(device, device_id)
                device.xpath(setting_xpath).click()
                self.log(f"✅ Berhasil mengklik tombol setting pada {device_id}")
                time.sleep(2)

                if self.wait_element(device, daftar_alamat_xpath, timeout=10):
                    self.ensure_portrait_orientation(device, device_id)
                    device.xpath(daftar_alamat_xpath).click()
                    self.log(f"✅ Berhasil mengklik tombol daftar alamat pada {device_id}")

                    if self.wait_element(device, tambah_alamat_xpath, timeout=10):
                        self.ensure_portrait_orientation(device, device_id)
                        device.xpath(tambah_alamat_xpath).click()
                        self.log(f"✅ Berhasil mengklik tombol tambah alamat pada {device_id}")
                        time.sleep(1)
                        
                        # Now fill the address using the search field
                        if self.wait_element(device, search_field_xpath, timeout=10):
                            self.ensure_portrait_orientation(device, device_id)
                            
                            # Click the search field and input address
                            search_element = device.xpath(search_field_xpath)
                            search_element.click()
                            self.log(f"✅ Berhasil mengklik search field pada {device_id}")
                            time.sleep(0.5)
                            
                            # Clear existing text
                            device.send_keys("", clear=True)
                            time.sleep(0.5)
                            
                            # Input address
                            device.send_keys(address + " " + "warung")
                            self.log(f"✅ Alamat '{address}' berhasil diinput pada {device_id}")
                            time.sleep(2)
                            
                            
                            # First try to click 4th autocomplete item
                            if self.wait_element(device, autocomplete_3th_xpath, timeout=5):
                                self.ensure_portrait_orientation(device, device_id)
                                device.xpath(autocomplete_3th_xpath).click()
                                self.log(f"✅ Berhasil mengklik autocomplete item ke-4 pada {device_id}")
                            # If 4th item not found, try 3rd item
                            elif self.wait_element(device, autocomplete_2rd_xpath, timeout=5):
                                self.ensure_portrait_orientation(device, device_id)
                                device.xpath(autocomplete_2rd_xpath).click()
                                self.log(f"✅ Berhasil mengklik autocomplete item ke-3 pada {device_id}")
                            else:
                                self.log(f"⏰ Autocomplete items tidak ditemukan pada {device_id}")
                            
                            # After autocomplete selection, click "Pilih Lokasi" button
                            if self.wait_element(device, pilih_lokasi_xpath, timeout=5):
                                self.ensure_portrait_orientation(device, device_id)
                                device.xpath(pilih_lokasi_xpath).click()
                                self.log(f"✅ Berhasil mengklik tombol pilih lokasi pada {device_id}")
                                
                                # Now fill the detailed address field
                                address_field_xpath = '//*[@resource-id="com.tokopedia.tkpd.df_base:id/et_alamat_new"]'
                                
                                if self.wait_element(device, address_field_xpath, timeout=10):
                                    self.ensure_portrait_orientation(device, device_id)
                                    
                                    # Generate random address components
                                    kata1_options = [
                                        'bengkel', 'rumah', 'tempat', 'kost', 'kontrakan', 'taman', 'mesjid', 
                                        'gereja', 'vihara', 'grosir', 'toko', 'matrial', 'gang', 'komplek', 
                                        'komp', 'gapura', 'termos', 'gelas', 'piriing', 'mangkok', 'sendok', 
                                        'garpu', 'minyak', 'telor', 'ayam', 'bebek', 'alat', 'las', 'speaker', 
                                        'mouse', 'keyboard', 'stopkontak', 'box', 'printer', 'bantal', 
                                        'guling', 'selimut'
                                    ]
                                    
                                    # Choose random kata1
                                    kata1 = random.choice(kata1_options)
                                    
                                    # Generate kata2: random first name + 2 random digits
                                    # Use predefined Indonesian names instead of faker
                                    random_name = faker.Faker().first_name().lower()
                                    random_digits = f"{random.randint(0, 9)}{random.randint(0, 9)}"
                                    kata2 = f"{random_name}{random_digits}"
                                    
                                    # Real address
                                    real_address = "Jl. Taman Cibaduyut Indah No.91 Blok J, Cangkuang Wetan, Kec. Dayeuhkolot, Kabupaten Bandung, Jawa Barat 40238"
                                    
                                    # Combine into full address
                                    full_address = f"{kata1} {kata2} {real_address}"
                                    
                                    # Click address field and input the full address
                                    address_element = device.xpath(address_field_xpath)
                                    address_element.click()
                                    self.log(f"✅ Berhasil mengklik field alamat detail pada {device_id}")
                                    
                                    # Clear existing text
                                    device.send_keys("", clear=True)
                                    time.sleep(1)
                                    # Input the generated address
                                    device.send_keys(full_address)
                                    self.log(f"✅ Alamat detail '{full_address}' berhasil diinput pada {device_id}")
                                    # Look for name field and fill it
                                    name_field_xpath = '//*[@resource-id="com.tokopedia.tkpd.df_base:id/et_nama_penerima"]'
                                    if self.wait_element(device, name_field_xpath, timeout=5):
                                        self.ensure_portrait_orientation(device, device_id)
                                        
                                        # Generate random name for recipient
                                        # Use predefined Indonesian names instead of faker
                                        random_names = ['Zain', 'Zayn', 'Shakeel', 'Shakil']
                                        recipient_name = random.choice(random_names)
                                        
                                        name_element = device.xpath(name_field_xpath)
                                        name_element.click()
                                        
                                        device.send_keys("", clear=True)
                                        device.send_keys(recipient_name)
                                        self.log(f"✅ Nama penerima '{recipient_name}' berhasil diinput pada {device_id}")
                                    
                                    # Look for phone number field and fill it
                                    phone_field_xpath = '//*[@resource-id="com.tokopedia.tkpd.df_base:id/et_nomor_hp"]'
                                    jadikan_alamat_utama_xpath = '//*[@resource-id="com.tokopedia.tkpd.df_base:id/cb_default_loc"]'
                                    setuju_xpath = '//*[@resource-id="com.tokopedia.tkpd:id/checkboxPurposes"]'

                                    if self.wait_element(device, phone_field_xpath, timeout=5):
                                        self.ensure_portrait_orientation(device, device_id)
                                        
                                        # Generate random Indonesian phone number
                                        phone_prefixes = ['0812', '0813', '0821', '0822', '0823', '0852', '0853', '0857', '0858']
                                        prefix = random.choice(phone_prefixes)
                                        remaining_digits = ''.join([str(random.randint(0, 9)) for _ in range(9)])
                                        phone_number = f"{prefix}{remaining_digits}"
                                        
                                        phone_element = device.xpath(phone_field_xpath)
                                        phone_element.click()
                                        
                                        device.send_keys("", clear=True)
                                        device.send_keys(phone_number)
                                        self.log(f"✅ Nomor HP '{phone_number}' berhasil diinput pada {device_id}")
                                    if self.wait_element(device, jadikan_alamat_utama_xpath, timeout=5):
                                        self.ensure_portrait_orientation(device, device_id)
                                        device.xpath(jadikan_alamat_utama_xpath).click()
                                        self.log(f"✅ Berhasil mengklik tombol jadikan alamat utama pada {device_id}")
                                    if self.wait_element(device, setuju_xpath, timeout=5):
                                        self.ensure_portrait_orientation(device, device_id)
                                        device.xpath(setuju_xpath).click()
                                        self.log(f"✅ Berhasil mengklik tombol setuju pada {device_id}")
                                        
                                        # Look for save button and click it
                                        save_button_xpath = '//*[@resource-id="com.tokopedia.tkpd.df_base:id/btn_save_address_new"]'
                                        if self.wait_element(device, save_button_xpath, timeout=5):
                                            self.ensure_portrait_orientation(device, device_id)
                                            device.xpath(save_button_xpath).click()
                                            self.log(f"✅ Berhasil mengklik tombol simpan pada {device_id}")
                                            time.sleep(1)
                                        
                                    else:
                                        self.log(f"⏰ Field alamat detail tidak ditemukan pada {device_id} (timeout 10s)")
                                else:
                                    self.log(f"⏰ Tombol pilih lokasi tidak ditemukan pada {device_id} (timeout 5s)")
                                
                                return True
                            else:
                                self.log(f"⏰ Search field tidak ditemukan pada {device_id} (timeout 10s)")
                                return False
                        else:
                            self.log(f"⏰ Tombol tambah alamat tidak ditemukan pada {device_id} (timeout 10s)")
                            return False
                    else:
                        self.log(f"⏰ Tombol daftar alamat tidak ditemukan pada {device_id} (timeout 10s)")
                        return False
                else:
                    self.log(f"⏰ Tombol setting tidak ditemukan pada {device_id} (timeout 10s)")
                    return False
            else:
                self.log(f"⏰ Tombol akun tidak ditemukan pada {device_id} (timeout 10s)")
                return False

            
        except Exception as e:
            self.log(f"❌ Isi Alamat operation failed on {device_id}: {str(e)}")
            return False

    def _single_device_isi_alamat_reg(self, device_id: str) -> bool:
        """
        Navigate to Isi Alamat (Fill Address) activity for a single device using alamat2.txt (worker function)
        """
        self.log(f"📍 Starting Isi Alamat Reg on {device_id}...")
        
        try:
            # Get address for this device from alamat2.txt
            address = self.get_and_remove_address2()
            if not address:
                self.log(f"❌ Tidak ada alamat tersedia di alamat2.txt untuk {device_id}")
                return False
            
            self.log(f"📍 Using address '{address}' from alamat2.txt for {device_id}")
            
            # Connect to device
            device = self.connect_device(device_id)
            if not device:
                return False
            
            # Ensure portrait orientation before starting
            self.ensure_portrait_orientation(device, device_id)
             
            
            # Navigate to account tab using specific xpath
            akun_xpath = '//*[@text="Akun"]'
            akun_xpath2 = '(//*[@resource-id="com.tokopedia.tkpd:id/nav_icon_container"])[4]'
            setting_xpath = '//*[@resource-id="com.tokopedia.tkpd:id/btn_settings"]'
            daftar_alamat_xpath = '//*[@text="Daftar Alamat"]'
            tambah_alamat_xpath = '//*[@text="Tambah Alamat"]'
            search_field_xpath = '//*[@resource-id="com.tokopedia.tkpd:id/searchbar_textfield"]'
        
                                            # Try to click autocomplete items
            autocomplete_3th_xpath = '(//*[@resource-id="com.tokopedia.tkpd.df_base:id/rl_autocomplete_item"])[3]'
            autocomplete_2rd_xpath = '(//*[@resource-id="com.tokopedia.tkpd.df_base:id/rl_autocomplete_item"])[2]'
            pilih_lokasi_xpath = '//*[@resource-id="com.tokopedia.tkpd.df_base:id/btn_primary"]'

            # First try to click Akun tab
            if self.wait_element(device, akun_xpath, timeout=3):
                self.ensure_portrait_orientation(device, device_id)
                device.xpath(akun_xpath).click()
                self.log(f"✅ Berhasil mengklik tombol akun pada {device_id}")
            elif self.wait_element(device, akun_xpath2, timeout=3):
                self.ensure_portrait_orientation(device, device_id)
                device.xpath(akun_xpath2).click()
                self.log(f"✅ Berhasil mengklik tombol akun pada {device_id}")
            else:
                self.log(f"⏰ Tombol akun tidak ditemukan pada {device_id} (timeout 10s) - melanjutkan proses...")
                
            # Then try to click Settings button
            if self.wait_element(device, setting_xpath, timeout=5):
                self.ensure_portrait_orientation(device, device_id)
                device.xpath(setting_xpath).click()
                self.log(f"✅ Berhasil mengklik tombol setting pada {device_id}")
                time.sleep(2)

                if self.wait_element(device, daftar_alamat_xpath, timeout=10):
                    self.ensure_portrait_orientation(device, device_id)
                    device.xpath(daftar_alamat_xpath).click()
                    self.log(f"✅ Berhasil mengklik tombol daftar alamat pada {device_id}")

                    if self.wait_element(device, tambah_alamat_xpath, timeout=10):
                        self.ensure_portrait_orientation(device, device_id)
                        device.xpath(tambah_alamat_xpath).click()
                        self.log(f"✅ Berhasil mengklik tombol tambah alamat pada {device_id}")
                        time.sleep(1)
                        
                        # Now fill the address using the search field
                        if self.wait_element(device, search_field_xpath, timeout=10):
                            self.ensure_portrait_orientation(device, device_id)
                            
                            # Click the search field and input address
                            search_element = device.xpath(search_field_xpath)
                            search_element.click()
                            self.log(f"✅ Berhasil mengklik search field pada {device_id}")
                            time.sleep(0.5)
                            
                            # Clear existing text
                            device.send_keys("", clear=True)
                            time.sleep(0.5)
                            
                            # Input address
                            device.send_keys(address + " " + "warung")
                            self.log(f"✅ Alamat '{address}' dari alamat2.txt berhasil diinput pada {device_id}")
                            time.sleep(2)
                            
                            
                            # First try to click 4th autocomplete item
                            if self.wait_element(device, autocomplete_3th_xpath, timeout=5):
                                self.ensure_portrait_orientation(device, device_id)
                                device.xpath(autocomplete_3th_xpath).click()
                                self.log(f"✅ Berhasil mengklik autocomplete item ke-4 pada {device_id}")
                            # If 4th item not found, try 3rd item
                            elif self.wait_element(device, autocomplete_2rd_xpath, timeout=5):
                                self.ensure_portrait_orientation(device, device_id)
                                device.xpath(autocomplete_2rd_xpath).click()
                                self.log(f"✅ Berhasil mengklik autocomplete item ke-3 pada {device_id}")
                            else:
                                self.log(f"⏰ Autocomplete items tidak ditemukan pada {device_id}")
                            
                            # After autocomplete selection, click "Pilih Lokasi" button
                            if self.wait_element(device, pilih_lokasi_xpath, timeout=5):
                                self.ensure_portrait_orientation(device, device_id)
                                device.xpath(pilih_lokasi_xpath).click()
                                self.log(f"✅ Berhasil mengklik tombol pilih lokasi pada {device_id}")
                                
                                # Now fill the detailed address field
                                address_field_xpath = '//*[@resource-id="com.tokopedia.tkpd.df_base:id/et_alamat_new"]'
                                
                                if self.wait_element(device, address_field_xpath, timeout=10):
                                    self.ensure_portrait_orientation(device, device_id)
                                    
                                    # Generate random address components
                                    kata1_options = [
                                        'Bengkel', 'Rumah', 'Tempat', 'Kost', 'Kontrakan', 'Taman', 'Mesjid', 
                                        'Gereja', 'Vihara', 'Grosir', 'Toko', 'Matrial', 'Gang', 'Komplek', 
                                        'Komp', 'Gapura', 'Termos', 'Gelas', 'Piriing', 'Mangkok', 'Sendok', 
                                        'Garpu', 'Minyak', 'Telor', 'Ayam', 'Bebek', 'Alat', 'Las', 'Speaker', 
                                        'Mouse', 'Keyboard', 'Stopkontak', 'Box', 'Printer', 'Bantal', 
                                        'Guling', 'Selimut'
                                    ]
                                    
                                    # Choose random kata1
                                    kata1 = random.choice(kata1_options)
                                    
                                    # Generate kata2: random first name + 2 random digits
                                    # Use predefined Indonesian names instead of faker

                                    random_name = faker.Faker().first_name().lower()
                                    random_digits = f"{random.randint(0, 9)}{random.randint(0, 9)}"
                                    kata2 = f"{random_name}{random_digits}"
                                    
                                    # Real address
                                    add1_options = [
                                        'Supratman', 'Kurdi', 'Sudirman', 'Bintang', 'Permata', 'Marunda', 
                                        'Makmur', 'Raden', 'Dewi', 'Satrika', 'Sawah', 'Besar', 'Banda', 
                                        'Aceh', 'Cipagalo', 'Gendang', 'Manika', 'Suparman', 'Murangin', 
                                        'Sekolah', 'Mesjid', 'Gedebage', 'Cirebon', 'Anggrek', 'Mawar', 
                                        'Cendana', 'Melati', 'Sariwangi', 'Rafflesia', 'Dahlia', 'Kenanga', 
                                        'Flamboyan', 'Cempaka', 'Surya', 'Bunga', 'Palem', 'Jasmine', 
                                        'Kemuning', 'Kasturi', 'Dewandaru', 'Kencana', 'Mentari', 'Citra', 
                                        'Asri', 'Cantik', 'Mutiara', 'Nusa', 'Wijaya', 'Jaya', 'Harmoni', 
                                        'Indah', 'Makmur', 'Cemerlang', 'Maju', 'Murni', 'Mulya', 'Damai', 
                                        'Sejahtera', 'Mitra', 'Mekar', 'Gemilang', 'Maju', 'Sakti', 'Mandiri', 
                                        'Lestari', 'Kurnia', 'Berkah', 'Sari', 'Cipta', 'Berlian', 'Cahaya', 
                                        'Cemerlang', 'Sari', 'Kurnia', 'Berkah', 'Maju', 'Sakti', 'Mandiri', 
                                        'Lestari', 'Kurnia', 'Berkah', 'Maju', 'Sakti', 'Mandiri', 'Lestari', 
                                        'Kurnia', 'Berkah', 'Maju', 'Sakti', 'Mandiri', 'Lestari', 'Kurnia', 
                                        'Berkah', 'Maju', 'Sakti', 'Mandiri', 'Lestari', 'Kurnia', 'Berkah', 
                                        'Maju', 'Sakti', 'Mandiri', 'Lestari', 'Pahlawan', 'Mentari', 'Cendana', 
                                        'Kartini', 'Mawar', 'Surya', 'Melati', 'Dahlia', 'Kenanga', 'Anggrek', 
                                        'Kencana', 'Jasmine', 'Rafflesia', 'Citra', 'Bunga', 'Kemuning', 
                                        'Damai', 'Berkah', 'Harmoni', 'Makmur', 'Indah', 'Cantik', 'Murni', 
                                        'Maju', 'Sejahtera', 'Asri', 'Gemilang', 'Wijaya', 'Mandiri', 'Jaya', 
                                        'Mekar', 'Sakti', 'Nusa', 'Berlian', 'Sari', 'Cahaya', 'Kurnia', 
                                        'Bintang', 'Permata', 'Marunda', 'Sekar', 'Bumi', 'Cemerlang', 'Palem', 
                                        'Mutiara', 'Puri', 'Lestari', 'Satria', 'Citra', 'Mega', 'Maju', 
                                        'Mitra', 'Raya', 'Keris', 'Bendahara', 'Menteng', 'Pancoran', 'Kebon', 
                                        'Cijagra', 'Setiabudi', 'Cihampelas', 'Kebon', 'Dr. Otten', 'Padasuka', 
                                        'Kapten', 'Cipaganti', 'Puncak', 'Kopo', 'BKR', 'Cibaduyut', 'Suci', 
                                        'Diponegoro', 'Pasteur', 'Garuda', 'RE Martadinata', 'Buah', 'Taman', 
                                        'Tembalang', 'Jatijajar', 'Gatot', 'Ahmad', 'Gejayan', 'Achmad', 
                                        'Raden', 'Gajah', 'Veteran', 'Candi', 'Raya', 'Sisingamangaraja'
                                    ]
                                    add1 = random.choice(add1_options)

                                    add2_options = [
                                        'Utara', 'Selatan', 'Timur', 'Barat', 'Tenggara', 'Raya'
                                    ]
                                    add2 = random.choice(add2_options)

                                    add3_options = [
                                        'Supratman', 'Kurdi', 'Sudirman', 'Bintang', 'Permata', 'Marunda', 
                                        'Makmur', 'Raden', 'Dewi', 'Satrika', 'Sawah', 'Besar', 'Banda', 
                                        'Aceh', 'Cipagalo', 'Gendang', 'Manika', 'Suparman', 'Murangin', 
                                        'Sekolah', 'Mesjid', 'Gedebage', 'Cirebon', 'Anggrek', 'Mawar', 
                                        'Cendana', 'Melati', 'Sariwangi', 'Rafflesia', 'Dahlia', 'Kenanga', 
                                        'Flamboyan', 'Cempaka', 'Surya', 'Bunga', 'Palem', 'Jasmine', 
                                        'Kemuning', 'Kasturi', 'Dewandaru', 'Kencana', 'Mentari', 'Citra', 
                                        'Asri', 'Cantik', 'Mutiara', 'Nusa', 'Wijaya', 'Jaya', 'Harmoni', 
                                        'Indah', 'Makmur', 'Cemerlang', 'Maju', 'Murni', 'Mulya', 'Damai', 
                                        'Sejahtera', 'Mitra', 'Mekar', 'Gemilang', 'Maju', 'Sakti', 'Mandiri', 
                                        'Lestari', 'Kurnia', 'Berkah', 'Sari', 'Cipta', 'Berlian', 'Cahaya', 
                                        'Cemerlang', 'Sari', 'Kurnia', 'Berkah', 'Maju', 'Sakti', 'Mandiri', 
                                        'Lestari', 'Kurnia', 'Berkah', 'Maju', 'Sakti', 'Mandiri', 'Lestari', 
                                        'Kurnia', 'Berkah', 'Maju', 'Sakti', 'Mandiri', 'Lestari', 'Kurnia', 
                                        'Berkah', 'Maju', 'Sakti', 'Mandiri', 'Lestari', 'Kurnia', 'Berkah', 
                                        'Maju', 'Sakti', 'Mandiri', 'Lestari', 'Pahlawan', 'Mentari', 'Cendana', 
                                        'Kartini', 'Mawar', 'Surya', 'Melati', 'Dahlia', 'Kenanga', 'Anggrek', 
                                        'Kencana', 'Jasmine', 'Rafflesia', 'Citra', 'Bunga', 'Kemuning', 
                                        'Damai', 'Berkah', 'Harmoni', 'Makmur', 'Indah', 'Cantik', 'Murni', 
                                        'Maju', 'Sejahtera', 'Asri', 'Gemilang', 'Wijaya', 'Mandiri', 'Jaya', 
                                        'Mekar', 'Sakti', 'Nusa', 'Berlian', 'Sari', 'Cahaya', 'Kurnia', 
                                        'Bintang', 'Permata', 'Marunda', 'Sekar', 'Bumi', 'Cemerlang', 'Palem', 
                                        'Mutiara', 'Puri', 'Lestari', 'Satria', 'Citra', 'Mega', 'Maju', 
                                        'Mitra', 'Raya', 'Keris', 'Bendahara', 'Menteng', 'Pancoran', 'Kebon', 
                                        'Cijagra', 'Setiabudi', 'Cihampelas', 'Kebon', 'Dr. Otten', 'Padasuka', 
                                        'Kapten', 'Cipaganti', 'Puncak', 'Kopo', 'BKR', 'Cibaduyut', 'Suci', 
                                        'Diponegoro', 'Pasteur', 'Garuda', 'RE Martadinata', 'Buah', 'Taman', 
                                        'Tembalang', 'Jatijajar', 'Gatot', 'Ahmad', 'Gejayan', 'Achmad', 
                                        'Raden', 'Gajah', 'Veteran', 'Candi', 'Raya', 'Sisingamangaraja'
                                    ]
                                    add3 = random.choice(add3_options)
                                    
                                    # Combine into full address
                                    full_address = f"{kata1} {add1} Jalan {add3} {add2} No.{random.randint(0, 999)} RT{random.randint(0, 99)}/RW{random.randint(0, 99)}"
                                    
                                    # Click address field and input the full address
                                    address_element = device.xpath(address_field_xpath)
                                    address_element.click()
                                    self.log(f"✅ Berhasil mengklik field alamat detail pada {device_id}")
                                    
                                    # Clear existing text
                                    device.send_keys("", clear=True)
                                    time.sleep(1)
                                    # Input the generated address
                                    device.send_keys(full_address)
                                    self.log(f"✅ Alamat detail '{full_address}' berhasil diinput pada {device_id}")
                                    
                                    # Look for phone number field and fill it
                                    phone_field_xpath = '//*[@resource-id="com.tokopedia.tkpd.df_base:id/et_nomor_hp"]'
                                    jadikan_alamat_utama_xpath = '//*[@resource-id="com.tokopedia.tkpd.df_base:id/cb_default_loc"]'
                                    setuju_xpath = '//*[@resource-id="com.tokopedia.tkpd:id/checkboxPurposes"]'

                                    if self.wait_element(device, phone_field_xpath, timeout=5):
                                        self.ensure_portrait_orientation(device, device_id)
                                        
                                        # Generate random Indonesian phone number
                                        phone_prefixes = ['0812', '0813', '0821', '0822', '0823', '0852', '0853', '0857', '0858']
                                        prefix = random.choice(phone_prefixes)
                                        remaining_digits = ''.join([str(random.randint(0, 9)) for _ in range(9)])
                                        phone_number = f"{prefix}{remaining_digits}"
                                        
                                        phone_element = device.xpath(phone_field_xpath)
                                        phone_element.click()
                                        
                                        device.send_keys("", clear=True)
                                        device.send_keys(phone_number)
                                        self.log(f"✅ Nomor HP '{phone_number}' berhasil diinput pada {device_id}")
                                    if self.wait_element(device, setuju_xpath, timeout=5):
                                        self.ensure_portrait_orientation(device, device_id)
                                        device.xpath(setuju_xpath).click()
                                        self.log(f"✅ Berhasil mengklik tombol setuju pada {device_id}")
                                        
                                        # Look for save button and click it
                                        save_button_xpath = '//*[@resource-id="com.tokopedia.tkpd.df_base:id/btn_save_address_new"]'
                                        if self.wait_element(device, save_button_xpath, timeout=5):
                                            self.ensure_portrait_orientation(device, device_id)
                                            device.xpath(save_button_xpath).click()
                                            self.log(f"✅ Berhasil mengklik tombol simpan pada {device_id}")
                                            time.sleep(1)
                                        
                                    else:
                                        self.log(f"⏰ Field alamat detail tidak ditemukan pada {device_id} (timeout 10s)")
                                else:
                                    self.log(f"⏰ Tombol pilih lokasi tidak ditemukan pada {device_id} (timeout 5s)")
                                
                                return True
                            else:
                                self.log(f"⏰ Search field tidak ditemukan pada {device_id} (timeout 10s)")
                                return False
                        else:
                            self.log(f"⏰ Tombol tambah alamat tidak ditemukan pada {device_id} (timeout 10s)")
                            return False
                    else:
                        self.log(f"⏰ Tombol daftar alamat tidak ditemukan pada {device_id} (timeout 10s)")
                        return False
                else:
                    self.log(f"⏰ Tombol setting tidak ditemukan pada {device_id} (timeout 10s)")
                    return False
            else:
                self.log(f"⏰ Tombol akun tidak ditemukan pada {device_id} (timeout 10s)")
                return False

            
        except Exception as e:
            self.log(f"❌ Isi Alamat Reg operation failed on {device_id}: {str(e)}")
            return False

    def _single_device_connect(self, device_id: str) -> bool:
        """
        Connect to a single device (worker function)
        """
        self.log(f"🔌 Connecting to device {device_id}...")
        
        try:
            device = self.connect_device(device_id)
            if device:
                self.log(f"✅ Successfully connected to {device_id}")
                return True
            else:
                self.log(f"❌ Failed to connect to {device_id}")
                return False
                
        except Exception as e:
            self.log(f"❌ Connection failed on {device_id}: {str(e)}")
            return False

    def _execute_concurrent_operation(self, device_ids: List[str], worker_func, operation_name: str) -> Dict[str, bool]:

        results = {}
        
        if not device_ids:
            self.log(f"⚠️ No devices provided for {operation_name}")
            return results
        
        self.log(f"🚀 Starting {operation_name} on {len(device_ids)} devices concurrently...")
        
        # Use ThreadPoolExecutor for concurrent execution
        with ThreadPoolExecutor(max_workers=min(self.max_workers, len(device_ids))) as executor:
            # Submit all tasks
            future_to_device = {
                executor.submit(worker_func, device_id): device_id 
                for device_id in device_ids
            }
            
            # Collect results as they complete
            completed_count = 0
            total_devices = len(device_ids)
            
            for future in as_completed(future_to_device):
                device_id = future_to_device[future]
                completed_count += 1
                
                try:
                    success = future.result()
                    results[device_id] = success
                    
                    # Progress logging
                    self.log(f"📊 Progress: {completed_count}/{total_devices} devices completed")
                    
                except Exception as e:
                    self.log(f"❌ {operation_name} failed on {device_id}: {str(e)}")
                    results[device_id] = False
        
        # Final summary
        success_count = sum(1 for success in results.values() if success)
        failed_count = len(results) - success_count
        
        self.log(f"📈 {operation_name} Summary: {success_count} success, {failed_count} failed out of {total_devices} devices")
        
        return results
    
    def login_hotmail(self, device_ids: List[str]) -> Dict[str, bool]:

        # Load accounts from akun.txt before starting
        if not self.load_accounts():
            self.log("❌ Gagal memuat akun, login dibatalkan")
            return {device_id: False for device_id in device_ids}
        
        # Reset device index counter for fresh assignment
        self.reset_device_index()
        
        # Check if we have enough accounts for all devices
        total_devices = len(device_ids)
        total_accounts = len(self.accounts)
        
        if total_accounts < total_devices:
            self.log(f"⚠️ Peringatan: Hanya tersedia {total_accounts} akun untuk {total_devices} device")
            self.log(f"⚠️ Device yang tidak mendapat akun akan gagal login")
        
        return self._execute_concurrent_operation(
            device_ids, 
            self._single_device_hotmail_login, 
            "Hotmail Login"
        )
    
    def register_tokped(self, device_ids: List[str]) -> Dict[str, bool]:
        """
        Register Tokped for multiple devices concurrently using emails from akun.txt
        """
        # Load accounts from akun.txt before starting
        if not self.load_accounts():
            self.log("❌ Gagal memuat akun, registrasi Tokped dibatalkan")
            return {device_id: False for device_id in device_ids}
        
        # Reset device index counter for fresh assignment
        self.reset_device_index()
        
        # Check if we have enough accounts for all devices
        total_devices = len(device_ids)
        total_accounts = len(self.accounts)
        
        if total_accounts < total_devices:
            self.log(f"⚠️ Peringatan: Hanya tersedia {total_accounts} akun untuk {total_devices} device")
            self.log(f"⚠️ Device yang tidak mendapat akun akan gagal registrasi")
        
        return self._execute_concurrent_operation(
            device_ids, 
            self._single_device_tokped_register, 
            "Tokped Registration"
        )
    
    def ritual_reboot(self, device_ids: List[str]) -> Dict[str, bool]:

        return self._execute_concurrent_operation(
            device_ids, 
            self._single_device_ritual_reboot, 
            "Ritual Reboot"
        )
    
    def ritual_no_reboot(self, device_ids: List[str]) -> Dict[str, bool]:

        return self._execute_concurrent_operation(
            device_ids, 
            self._single_device_ritual_no_reboot, 
            "Ritual No Reboot"
        )
    
    def isi_alamat(self, device_ids: List[str]) -> Dict[str, bool]:
        """
        Fill address for multiple devices concurrently using addresses from alamat.txt
        """
        # Load addresses from alamat.txt before starting
        if not self.load_addresses():
            self.log("❌ Gagal memuat alamat, isi alamat dibatalkan")
            return {device_id: False for device_id in device_ids}
        
        # Check if we have enough addresses for all devices
        total_devices = len(device_ids)
        total_addresses = len(self.addresses)
        
        if total_addresses < total_devices:
            self.log(f"⚠️ Peringatan: Hanya tersedia {total_addresses} alamat untuk {total_devices} device")
            self.log(f"⚠️ Device yang tidak mendapat alamat akan gagal")
        
        return self._execute_concurrent_operation(
            device_ids, 
            self._single_device_isi_alamat, 
            "Isi Alamat"
        )
    
    def isi_alamat_reg(self, device_ids: List[str]) -> Dict[str, bool]:
        """
        Fill address for multiple devices concurrently using addresses from alamat2.txt
        """
        # Load addresses from alamat2.txt before starting
        if not self.load_addresses2():
            self.log("❌ Gagal memuat alamat dari alamat2.txt, isi alamat reg dibatalkan")
            return {device_id: False for device_id in device_ids}
        
        # Check if we have enough addresses for all devices
        total_devices = len(device_ids)
        total_addresses = len(self.addresses2)
        
        if total_addresses < total_devices:
            self.log(f"⚠️ Peringatan: Hanya tersedia {total_addresses} alamat di alamat2.txt untuk {total_devices} device")
            self.log(f"⚠️ Device yang tidak mendapat alamat akan gagal")
        
        return self._execute_concurrent_operation(
            device_ids, 
            self._single_device_isi_alamat_reg, 
            "Isi Alamat Reg"
        )
    
    def connect_devices(self, device_ids: List[str]) -> Dict[str, bool]:

        return self._execute_concurrent_operation(
            device_ids, 
            self._single_device_connect, 
            "Device Connection"
        )
    
    def cleanup(self):

        self.log("🧹 Cleaning up device connections...")
        for device_id in list(self.devices.keys()):
            self.disconnect_device(device_id)
        self.log("✅ Cleanup completed")

    def _single_device_qris(self, device_id: str) -> bool:
        """
        Navigate to QRIS feature for a single device (worker function)
        """
        self.log(f"💳 Starting QRIS operation on {device_id}...")
        
        try:
            # Connect to device
            device = self.connect_device(device_id)
            if not device:
                return False
            
            # Ensure portrait orientation before starting
            self.ensure_portrait_orientation(device, device_id)
            
            # Define XPath selectors
            lihat_semua_xpath = '//*[@text="Lihat Semua"]'
            pembayaran_instan_xpath = '//*[@text="Pembayaran Instan"]'
            qris_xpath = '//*[@text="QRIS"]'
            pilih_xpath = '//*[@text="Pilih"]'
            
            # Step 1: Click "Lihat Semua"
            self.log(f"🔍 Looking for 'Lihat Semua' button on {device_id}...")
            
            if self.wait_element(device, lihat_semua_xpath, timeout=15):
                self.ensure_portrait_orientation(device, device_id)
                device.xpath(lihat_semua_xpath).click()
                self.log(f"✅ Berhasil mengklik 'Lihat Semua' pada {device_id}")
                time.sleep(4)
                
                # Step 2: Scroll and look for "Pembayaran Instan"
                self.log(f"📜 Scrolling to find 'Pembayaran Instan' on {device_id}...")
                
                # Try scrolling down to find the element
                for scroll_attempt in range(5):
                    if self.wait_element(device, pembayaran_instan_xpath, timeout=5):
                        break
                    else:
                        # Scroll down
                        device.swipe(500, 1200, 500, 200, duration=0.2)
                        time.sleep(0.3)
                # Step 3: Click "Pembayaran Instan"
                if self.wait_element(device, pembayaran_instan_xpath, timeout=5):
                    self.ensure_portrait_orientation(device, device_id)
                    device.xpath(pembayaran_instan_xpath).click()
                    self.log(f"✅ Berhasil mengklik 'Pembayaran Instan' pada {device_id}")
                    
                    # Step 4: Scroll and look for "QRIS"
                    self.log(f"📜 Scrolling to find 'QRIS' on {device_id}...")
                    
                    # Try scrolling down to find QRIS
                    for scroll_attempt in range(5):
                        if self.wait_element(device, qris_xpath, timeout=5):
                            break
                        else:
                            # Scroll down
                            device.swipe(500, 1200, 500, 200, duration=0.2)
                            time.sleep(0.3)
                    
                    # Step 5: Click "QRIS"
                    if self.wait_element(device, qris_xpath, timeout=5):
                        self.ensure_portrait_orientation(device, device_id)
                        device.xpath(qris_xpath).click()
                        self.log(f"✅ Berhasil mengklik 'QRIS' pada {device_id}")
                        
                        # Step 6: Click "Pilih"
                        if self.wait_element(device, pilih_xpath, timeout=10):
                            self.ensure_portrait_orientation(device, device_id)
                            device.xpath(pilih_xpath).click()
                            self.log(f"✅ Berhasil mengklik 'Pilih' pada {device_id}")
                            
                            self.log(f"✅ QRIS operation completed successfully on {device_id}")
                            return True
                        else:
                            self.log(f"⏰ Tombol 'Pilih' tidak ditemukan pada {device_id} (timeout 10s)")
                            return False
                    else:
                        self.log(f"⏰ 'QRIS' tidak ditemukan pada {device_id} setelah scroll")
                        return False
                else:
                    self.log(f"⏰ 'Pembayaran Instan' tidak ditemukan pada {device_id} setelah scroll")
                    return False
            else:
                self.log(f"⏰ Tombol 'Lihat Semua' tidak ditemukan pada {device_id} (timeout 15s)")
                return False
                
        except Exception as e:
            self.log(f"❌ QRIS operation failed on {device_id}: {str(e)}")
            return False

    def qris(self, device_ids: List[str]) -> Dict[str, bool]:
        """
        Execute QRIS operation for multiple devices concurrently
        """
        return self._execute_concurrent_operation(
            device_ids, 
            self._single_device_qris, 
            "QRIS Operation"
        )

    def read_credentials_for_otp(self, email_address, filename="akun.txt"):
        """Read credentials from file for specific email address with format: email:password:refresh_token:client_id"""
        try:
            with open(filename, 'r', encoding='utf-8') as file:
                lines = file.readlines()
                
            for line in lines:
                line = line.strip()
                if not line:  # Skip empty lines
                    continue
                    
                parts = line.split(':')
                if len(parts) >= 4:
                    file_email = parts[0].strip()
                    if file_email.lower() == email_address.lower():  # Case-insensitive match
                        return {
                            'email': parts[0],
                            'password': parts[1], 
                            'refresh_token': parts[2],
                            'client_id': parts[3]
                        }
            
            self.log(f"❌ Email {email_address} tidak ditemukan dalam {filename}")
            return None
                        
        except FileNotFoundError:
            self.log(f"File {filename} tidak ditemukan")
            return None
        except Exception as e:
            self.log(f"Error membaca file: {e}")
            return None

    def get_access_token(self, client_id, refresh_token):
        """Get OAuth2 access token from Microsoft"""
        try:
            data = {
                'client_id': client_id,
                'grant_type': 'refresh_token',
                'refresh_token': refresh_token
            }
            ret = requests.post('https://login.live.com/oauth20_token.srf', data=data)
            if ret.status_code == 200:
                return ret.json()['access_token']
            else:
                self.log(f"❌ Failed to get access token: {ret.text}")
                return None
        except Exception as e:
            self.log(f"❌ Error getting access token: {e}")
            return None

    def generate_auth_string(self, user, token):
        """Generate OAuth2 authentication string"""
        auth_string = f"user={user}\1auth=Bearer {token}\1\1"
        return auth_string

    def extract_otp(self, text):
        """Extract 6-digit OTP from email text with improved regex"""
        # Multiple patterns to catch different OTP formats
        patterns = [
            r'(?:OTP|kode|code).*?(\d{6})',  # OTP/kode followed by 6 digits
            r'(\d{6}).*?(?:OTP|kode|code)',  # 6 digits followed by OTP/kode
            r'\b(\d{6})\b',                  # Any 6 digits
            r'(?:verifikasi|verification).*?(\d{6})',  # verification followed by 6 digits
            r'(\d{6}).*?(?:verifikasi|verification)',  # 6 digits followed by verification
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                # Validate that it's likely an OTP (not phone number, etc.)
                if match and len(match) == 6 and match.isdigit():
                    # Additional validation: OTP usually doesn't start with 00 or contain all same digits
                    if not (match.startswith('00') or len(set(match)) == 1):
                        return match
        
        return None

    def get_otp_from_email(self, email_address, max_wait_time=60):
        """Get OTP from email with improved retry mechanism and connection handling"""
        try:
            # Read credentials for the specific email
            credentials = self.read_credentials_for_otp(email_address)
            if not credentials:
                self.log(f"❌ Gagal membaca kredensial untuk email {email_address}")
                return None
            
            client_id = credentials['client_id']
            refresh_token = credentials['refresh_token']
            
            self.log(f"🔑 Menggunakan access token untuk {email_address}")
            
            # Get access token with retry
            access_token = None
            for token_retry in range(3):
                access_token = self.get_access_token(client_id, refresh_token)
                if access_token:
                    break
                self.log(f"⚠️ Token retry {token_retry + 1}/3 for {email_address}")
                time.sleep(2)
            
            if not access_token:
                self.log(f"❌ Gagal mendapatkan access token untuk {email_address} setelah 3 percobaan")
                return None
            
            # Retry mechanism for OTP retrieval with exponential backoff
            start_time = time.time()
            retry_count = 0
            max_retries = 6  # Increased retries
            
            while time.time() - start_time < max_wait_time and retry_count < max_retries:
                retry_count += 1
                
                try:
                    self.log(f"📧 OTP search attempt {retry_count}/{max_retries} for {email_address}")
                    
                    # Create new IMAP connection for each attempt to avoid connection issues
                    mail = imaplib.IMAP4_SSL('outlook.office365.com')
                    
                    # Set timeout for IMAP operations
                    mail.sock.settimeout(10)
                    
                    # Authenticate with retry mechanism
                    auth_success = False
                    for auth_retry in range(2):
                        try:
                            mail.authenticate('XOAUTH2', lambda x: self.generate_auth_string(email_address, access_token).encode('utf-8'))
                            auth_success = True
                            break
                        except Exception as auth_e:
                            self.log(f"⚠️ Auth retry {auth_retry + 1}/2 for {email_address}: {str(auth_e)}")
                            time.sleep(1)
                    
                    if not auth_success:
                        self.log(f"❌ Authentication failed for {email_address}")
                        continue
                    
                    # Search in multiple folders with recent emails first
                    folders_to_search = ["INBOX", "Junk", "Spam"]
                    email_ids = []
                    
                    for folder in folders_to_search:
                        try:
                            mail.select(folder)
                            
                            # Search for recent emails from Tokopedia (last 24 hours)
                            import datetime
                            yesterday = (datetime.datetime.now() - datetime.timedelta(days=1)).strftime("%d-%b-%Y")
                            
                            # Search with date filter for better performance
                            status, messages = mail.search(None, f'(FROM "tokopedia.com") (SINCE "{yesterday}")')
                            
                            if status == 'OK' and messages[0]:
                                folder_email_ids = messages[0].split()
                                if folder_email_ids:
                                    self.log(f"📧 Ditemukan {len(folder_email_ids)} email dari Tokopedia di folder {folder} untuk {email_address}")
                                    # Sort by most recent first
                                    email_ids.extend(reversed(folder_email_ids[-5:]))  # Take only last 5 emails
                                    break
                        except Exception as e:
                            self.log(f"⚠️ Tidak dapat mengakses folder {folder}: {e}")
                            continue
                    
                    if not email_ids:
                        self.log(f"⚠️ Tidak ada email dari Tokopedia untuk {email_address}, retry dalam {2 ** (retry_count-1)} detik...")
                        mail.logout()
                        # Exponential backoff
                        time.sleep(min(2 ** (retry_count-1), 10))
                        continue
                    
                    # Check multiple recent emails for OTP
                    otp_found = None
                    for email_id in email_ids[:3]:  # Check last 3 emails maximum
                        try:
                            status, msg_data = mail.fetch(email_id, '(RFC822)')
                            
                            if status != 'OK' or not msg_data or len(msg_data) == 0:
                                continue
                            
                            email_data = msg_data[0]
                            if not isinstance(email_data, tuple) or len(email_data) < 2:
                                continue
                            
                            email_body = email_data[1]
                            if not email_body or not isinstance(email_body, bytes):
                                continue
                            
                            msg = email.message_from_bytes(email_body)
                            
                            # Check email date to ensure it's recent (within last 10 minutes)
                            email_date = email.utils.parsedate_to_datetime(msg.get('Date'))
                            if email_date:
                                time_diff = datetime.datetime.now(email_date.tzinfo) - email_date
                                if time_diff.total_seconds() > 600:  # More than 10 minutes old
                                    continue
                            
                            # Extract OTP from email content
                            otp = None
                            if msg.is_multipart():
                                for part in msg.walk():
                                    if part.get_content_type() in ["text/plain", "text/html"]:
                                        payload = part.get_payload(decode=True)
                                        if payload:
                                            if isinstance(payload, bytes):
                                                body = payload.decode('utf-8', errors='ignore')
                                            else:
                                                body = str(payload)
                                                otp = self.extract_otp(body)
                                                if otp:
                                                    break
                            else:
                                payload = msg.get_payload(decode=True)
                                if payload:
                                    if isinstance(payload, bytes):
                                        body = payload.decode('utf-8', errors='ignore')
                                    else:
                                        body = str(payload)
                                        otp = self.extract_otp(body)
                            
                            if otp:
                                otp_found = otp
                                self.log(f"✅ OTP ditemukan untuk {email_address}: {otp}")
                                break
                                
                        except Exception as e:
                            self.log(f"⚠️ Error processing email for {email_address}: {e}")
                            continue
                    
                    mail.logout()
                    
                    if otp_found:
                        return otp_found
                    else:
                        self.log(f"⚠️ OTP tidak ditemukan dalam email untuk {email_address}, retry dalam {2 ** (retry_count-1)} detik...")
                        # Exponential backoff: 2, 4, 8, 16, 32, 60 seconds max
                        time.sleep(min(2 ** (retry_count-1), 10))
                        
                except Exception as e:
                    self.log(f"⚠️ Error dalam pencarian OTP untuk {email_address} (attempt {retry_count}): {e}")
                    try:
                        if 'mail' in locals():
                            mail.logout()
                    except:
                        pass
                    # Wait before retry
                    time.sleep(min(2 ** (retry_count-1), 10))
                    continue
            
            self.log(f"❌ OTP tidak ditemukan untuk {email_address} setelah {retry_count} percobaan dalam {max_wait_time} detik")
            return None
                
        except Exception as e:
            self.log(f"❌ Error getting OTP from email for {email_address}: {e}")
            return None

# Test function untuk testing individual
def test_concurrent_hotmail_login():
    """Test function for concurrent hotmail login"""
    bot = ADBBot(max_workers=20)  # Limit to 5 concurrent workers for testing
    
    # Test dengan device dummy - ganti dengan device ID yang sebenarnya
    test_devices = ["device1", "device2", "device3", "device4"]  # Replace with actual device IDs
    
    print(f"Testing dengan {len(test_devices)} devices")
    print("Akan menggunakan email dari akun.txt...")
    
    results = bot.login_hotmail(test_devices)
    
    print("Results:", results)
    bot.cleanup()

def test_concurrent_isi_alamat():
    """Test function for concurrent isi alamat (fill address)"""
    bot = ADBBot(max_workers=20)  # Limit to 5 concurrent workers for testing
    
    # Test dengan device dummy - ganti dengan device ID yang sebenarnya
    test_devices = ["device1", "device2", "device3"]  # Replace with actual device IDs
    
    print(f"Testing isi alamat dengan {len(test_devices)} devices")
    print("Akan menggunakan alamat dari alamat.txt...")
    print("Alamat yang digunakan akan dihapus dari file...")
    
    results = bot.isi_alamat(test_devices)
    
    print("Results:", results)
    bot.cleanup()

def test_concurrent_qris():
    """Test function for concurrent QRIS operation"""
    bot = ADBBot(max_workers=20)  # Limit to 5 concurrent workers for testing
    
    # Test dengan device dummy - ganti dengan device ID yang sebenarnya
    test_devices = ["device1", "device2", "device3"]  # Replace with actual device IDs
    
    print(f"Testing QRIS operation dengan {len(test_devices)} devices")
    print("Akan melakukan operasi QRIS pada app Tokopedia...")
    
    results = bot.qris(test_devices)
    
    print("Results:", results)
    bot.cleanup()

if __name__ == "__main__":
    print("ADB Bot with uiautomator2 - Concurrent Version with Email Support")
    print("Available functions:")
    print("- login_hotmail(device_ids) - Now supports concurrent execution with email from akun.txt")
    print("- register_tokped(device_ids) - Now supports concurrent execution") 
    print("- ritual_reboot(device_ids) - Now supports concurrent execution")
    print("- ritual_no_reboot(device_ids) - Now supports concurrent execution")
    print("- isi_alamat(device_ids) - Now supports concurrent execution with addresses from alamat.txt")
    print("- isi_alamat_reg(device_ids) - Now supports concurrent execution with addresses from alamat2.txt")
    print("- connect_devices(device_ids) - Now supports concurrent execution")
    print(f"\nMax concurrent workers: 20 (configurable)")
    print("\nEmail akan diambil dari akun.txt dengan format: email|password")
    print("Alamat akan diambil dari alamat.txt (satu alamat per baris)")
    print("Setiap device akan mendapat email/alamat yang berbeda berdasarkan urutan dalam file")
    print("⚠️ ALAMAT YANG SUDAH DIGUNAKAN AKAN DIHAPUS DARI alamat.txt")
    print("\nUncomment test functions to test:")
    print("# test_concurrent_hotmail_login()")
    print("# test_concurrent_isi_alamat()")
    print("# test_concurrent_qris()")
    # test_concurrent_hotmail_login()
    # test_concurrent_isi_alamat()
    # test_concurrent_qris() 
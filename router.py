import sys
import json
import requests
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                            QHBoxLayout, QLabel, QLineEdit, QTableWidget, QTableWidgetItem, 
                            QPushButton, QHeaderView, QComboBox, QMessageBox, QAbstractItemView,
                            QMenu, QAction, QCheckBox, QTextEdit)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QIcon, QColor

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
            response = requests.post(
                f"{self.base_url}/api/update_proxy",
                headers={"Content-Type": "application/json"},
                json=proxy_configs
            )
            return response.json()
        except Exception as e:
            print(f"Error updating proxy: {e}")
            return {"success": False}

class ProxyTypeComboWidget(QComboBox):
    def __init__(self, ip, parent=None):
        super().__init__(parent)
        self.ip = ip
        self.parent_widget = parent
        self.addItems(["HTTP", "SOCKS5", "PPPoE"])
        self.currentIndexChanged.connect(self.proxy_type_changed)
        self.setStyleSheet("""
            QComboBox {
                border: 1px solid #d0d0d0;
                border-radius: 4px;
                padding: 5px;
                background-color: white;
                color: black;
                selection-background-color: #f0f0f0;
                selection-color: black;
            }
            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 20px;
                border-left: none;
            }
            QComboBox::down-arrow {
                image: url(data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='10' height='10' viewBox='0 0 10 10'><path fill='%23808080' d='M1 3l4 4 4-4z'/></svg>);
                width: 10px;
                height: 10px;
            }
            QComboBox QAbstractItemView {
                border: 1px solid #d0d0d0;
                background-color: white;
                selection-background-color: white;
                selection-color: black;
                outline: none;
            }
            QComboBox QAbstractItemView::item {
                padding: 8px;
                color: black;
                min-height: 20px;
                border-bottom: 1px solid #f0f0f0;
            }
            QComboBox QAbstractItemView::item:selected {
                background-color: white;
                color: #3070f0;
            }
            QComboBox QAbstractItemView::item:selected:active {
                background-color: white;
                color: #3070f0;
            }
            QComboBox QAbstractItemView::item:hover {
                background-color: #f8f8f8;
            }
            QComboBox::indicator:checked {
                image: url(data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='16' height='16' viewBox='0 0 16 16'><path fill='%233070f0' d='M6 10.2L2.5 6.7 1.1 8.1 6 13 15 4 13.6 2.6z'/></svg>);
                right: 8px;
                position: absolute;
            }
        """)
    
    def proxy_type_changed(self, index):
        # Find the parent RouterGUI to update proxy string format
        main_window = self.parent_widget
        while main_window and not isinstance(main_window, RouterGUI):
            main_window = main_window.parent()
        
        if main_window:
            main_window.update_proxy_format(self.ip, self.currentText())

class ProxyInputWidget(QLineEdit):
    def __init__(self, ip, parent=None):
        super().__init__(parent)
        self.ip = ip
        self.parent_widget = parent
        self.setPlaceholderText("ip:port:username:password")
        self.setStyleSheet("""
            QLineEdit {
                border: 1px solid #ddd;
                border-radius: 3px;
                padding: 5px;
            }
            QLineEdit:focus {
                border: 1px solid #aaa;
            }
        """)

class ExecuteWidget(QWidget):
    def __init__(self, ip, parent=None):
        super().__init__(parent)
        self.ip = ip
        self.parent_widget = parent
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        
        self.apply_button = QPushButton("Apply")
        self.apply_button.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                border-radius: 3px;
                padding: 5px 10px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)
        
        self.clear_button = QPushButton("Clear")
        self.clear_button.setStyleSheet("""
            QPushButton {
                background-color: #f44336;
                color: white;
                border: none;
                border-radius: 3px;
                padding: 5px 10px;
            }
            QPushButton:hover {
                background-color: #d32f2f;
            }
        """)
        
        layout.addWidget(self.apply_button)
        layout.addWidget(self.clear_button)
        
        # Connect signals
        self.apply_button.clicked.connect(self.apply_proxy)
        self.clear_button.clicked.connect(self.clear_proxy)
    
    def apply_proxy(self):
        # Find the parent RouterGUI and the proxy input widget for this IP
        main_window = self.parent_widget
        while main_window and not isinstance(main_window, RouterGUI):
            main_window = main_window.parent()
        
        if main_window and self.ip in main_window.proxy_input_widgets:
            proxy_input = main_window.proxy_input_widgets[self.ip]
            proxy_string = proxy_input.text().strip()
            if proxy_string:
                main_window.apply_proxy_from_string(self.ip, proxy_string)
    
    def clear_proxy(self):
        # Find the parent RouterGUI to clear proxy
        main_window = self.parent_widget
        while main_window and not isinstance(main_window, RouterGUI):
            main_window = main_window.parent()
        
        if main_window:
            main_window.clear_proxy(self.ip)

class RouterGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.api = RouterAPI()
        self.proxy_type_widgets = {}  # Store references to proxy type widgets
        self.proxy_input_widgets = {}  # Store references to proxy input widgets
        self.execute_widgets = {}      # Store references to execute widgets
        self.hidden_devices = set()    # Store IPs of hidden devices
        self.show_hidden = False       # Flag to show or hide hidden devices
        self.init_ui()
        
    def init_ui(self):
        self.setWindowTitle("Router API Manager")
        self.setMinimumSize(1200, 500)
        
        # Create main widget and layout
        main_widget = QWidget()
        main_layout = QVBoxLayout()
        
        # Header with refresh button and show hidden checkbox
        header_layout = QHBoxLayout()
        header_layout.addWidget(QLabel("<h3>Connected Devices</h3>"))
        
        # Add show hidden devices checkbox
        self.show_hidden_checkbox = QCheckBox("Show Hidden Devices")
        self.show_hidden_checkbox.setChecked(False)
        self.show_hidden_checkbox.stateChanged.connect(self.toggle_show_hidden)
        self.show_hidden_checkbox.setStyleSheet("""
            QCheckBox {
                spacing: 5px;
                font-weight: normal;
                color: #444;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
                border: 1px solid #aaa;
                border-radius: 3px;
                background-color: #fff;
            }
            QCheckBox::indicator:checked {
                background-color: #2979ff;
                border-color: #2979ff;
                color: white;
            }
            QCheckBox::indicator:hover {
                border-color: #2979ff;
            }
        """)
        header_layout.addWidget(self.show_hidden_checkbox)
        
        # Add spacer to push the refresh button to the right
        header_layout.addStretch()
        
        refresh_btn = QPushButton("Refresh Devices")
        refresh_btn.clicked.connect(self.refresh_devices)
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #f8f8f8;
                border: 1px solid #ddd;
                border-radius: 3px;
                padding: 5px 10px;
            }
            QPushButton:hover {
                background-color: #e8e8e8;
                border-color: #ccc;
            }
        """)
        header_layout.addWidget(refresh_btn)
        
        main_layout.addLayout(header_layout)
        
        # Devices table
        self.devices_table = QTableWidget()
        self.devices_table.setColumnCount(6)
        self.devices_table.setHorizontalHeaderLabels(["Device Name", "MAC Address", "IP Address", "Proxy Type", "Add Proxy/VPN", "Execute"])
        self.devices_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.devices_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.devices_table.setStyleSheet("QTableWidget {border: 1px solid #ddd; gridline-color: #ddd;}")
        self.devices_table.horizontalHeader().setStyleSheet("QHeaderView::section {background-color: #f8f8f8; padding: 6px; border: 1px solid #ddd;}")
        
        # Enable context menu for the table
        self.devices_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.devices_table.customContextMenuRequested.connect(self.show_context_menu)
        
        main_layout.addWidget(self.devices_table)
        
        # Add batch update section
        batch_group = QWidget()
        batch_layout = QHBoxLayout(batch_group)
        
        batch_layout.addWidget(QLabel("Batch Update Proxy:"))
        
        self.batch_proxy_input = QLineEdit()
        self.batch_proxy_input.setPlaceholderText("179.60.183.234:50101:genrouter:MDoFXVw5s8")
        batch_layout.addWidget(self.batch_proxy_input, 3)
        
        self.batch_proxy_type = QComboBox()
        self.batch_proxy_type.addItems(["HTTP", "SOCKS5", "PPPoE"])
        self.batch_proxy_type.setStyleSheet("""
            QComboBox {
                border: 1px solid #d0d0d0;
                border-radius: 4px;
                padding: 5px;
                background-color: white;
                color: black;
                selection-background-color: #f0f0f0;
                selection-color: black;
            }
            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 20px;
                border-left: none;
            }
            QComboBox::down-arrow {
                image: url(data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='10' height='10' viewBox='0 0 10 10'><path fill='%23808080' d='M1 3l4 4 4-4z'/></svg>);
                width: 10px;
                height: 10px;
            }
            QComboBox QAbstractItemView {
                border: 1px solid #d0d0d0;
                background-color: white;
                selection-background-color: white;
                selection-color: black;
                outline: none;
            }
            QComboBox QAbstractItemView::item {
                padding: 8px;
                color: black;
                min-height: 20px;
                border-bottom: 1px solid #f0f0f0;
            }
            QComboBox QAbstractItemView::item:selected {
                background-color: white;
                color: #3070f0;
            }
            QComboBox QAbstractItemView::item:selected:active {
                background-color: white;
                color: #3070f0;
            }
            QComboBox QAbstractItemView::item:hover {
                background-color: #f8f8f8;
            }
            QComboBox::indicator:checked {
                image: url(data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='16' height='16' viewBox='0 0 16 16'><path fill='%233070f0' d='M6 10.2L2.5 6.7 1.1 8.1 6 13 15 4 13.6 2.6z'/></svg>);
                right: 8px;
                position: absolute;
            }
        """)
        batch_layout.addWidget(self.batch_proxy_type, 1)
        
        batch_apply_btn = QPushButton("Apply to All")
        batch_apply_btn.clicked.connect(self.apply_batch_proxy)
        batch_apply_btn.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                border-radius: 3px;
                padding: 5px 10px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)
        batch_layout.addWidget(batch_apply_btn, 1)
        
        batch_clear_btn = QPushButton("Clear to All")
        batch_clear_btn.clicked.connect(self.clear_batch_proxy)
        batch_clear_btn.setStyleSheet("""
            QPushButton {
                background-color: #f44336;
                color: white;
                border: none;
                border-radius: 3px;
                padding: 5px 10px;
            }
            QPushButton:hover {
                background-color: #d32f2f;
            }
        """)
        batch_layout.addWidget(batch_clear_btn, 1)
        
        main_layout.addWidget(batch_group)
        
        # Add random proxy distribution section
        random_proxy_group = QWidget()
        random_proxy_layout = QVBoxLayout(random_proxy_group)
        
        random_header = QHBoxLayout()
        random_header.addWidget(QLabel("<b>Random Proxy Distribution</b>"))
        random_proxy_layout.addLayout(random_header)
        
        # Text area for multiple proxy inputs
        self.random_proxy_input = QTextEdit()
        self.random_proxy_input.setPlaceholderText("Enter multiple proxies (one per line):\n45.249.59.40:6016:alfianfrz:firzie666\n192.177.87.156:6002:alfianfrz:firzie666\n...")
        self.random_proxy_input.setMinimumHeight(100)
        self.random_proxy_input.setMaximumHeight(150)
        self.random_proxy_input.setStyleSheet("""
            QTextEdit {
                border: 1px solid #ddd;
                border-radius: 3px;
                padding: 5px;
                font-size: 11px;
            }
        """)
        random_proxy_layout.addWidget(self.random_proxy_input)
        
        random_controls = QHBoxLayout()
        
        self.random_proxy_type = QComboBox()
        self.random_proxy_type.addItems(["HTTP", "SOCKS5", "PPPoE"])
        self.random_proxy_type.setStyleSheet("""
            QComboBox {
                border: 1px solid #d0d0d0;
                border-radius: 4px;
                padding: 5px;
                background-color: white;
                color: black;
                selection-background-color: #f0f0f0;
                selection-color: black;
            }
            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 20px;
                border-left: none;
            }
            QComboBox::down-arrow {
                image: url(data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='10' height='10' viewBox='0 0 10 10'><path fill='%23808080' d='M1 3l4 4 4-4z'/></svg>);
                width: 10px;
                height: 10px;
            }
        """)
        random_controls.addWidget(QLabel("Proxy Type:"))
        random_controls.addWidget(self.random_proxy_type)
        
        random_apply_btn = QPushButton("Distribute Randomly")
        random_apply_btn.clicked.connect(self.distribute_random_proxies)
        random_apply_btn.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                border-radius: 3px;
                padding: 5px 10px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)
        random_controls.addWidget(random_apply_btn)
        
        random_proxy_layout.addLayout(random_controls)
        main_layout.addWidget(random_proxy_group)
        
        main_widget.setLayout(main_layout)
        self.setCentralWidget(main_widget)
        
        # Initial device refresh
        self.refresh_devices()
    
    def update_server_url(self):
        new_url = self.server_url_input.text().strip()
        if new_url:
            self.api.base_url = new_url
            self.refresh_devices()
    
    def refresh_devices(self):
        devices = self.api.get_devices()
        self.update_devices_table(devices)
    
    def update_devices_table(self, devices_data):
        devices = devices_data.get("data", [])
        
        # Only show connected devices
        connected_devices = [device for device in devices if device.get("connected", False)]
        
        # Filter out hidden devices if show_hidden is False
        if not self.show_hidden:
            connected_devices = [device for device in connected_devices if device.get("ip", "") not in self.hidden_devices]
        
        self.devices_table.setRowCount(len(connected_devices))
        
        # Clear the dictionaries of widgets
        self.proxy_type_widgets.clear()
        self.proxy_input_widgets.clear()
        self.execute_widgets.clear()
        
        for row, device in enumerate(connected_devices):
            # Device Name (using hostname, or placeholder if empty)
            hostname = device.get("hostname", "")
            if not hostname:
                hostname = "-"
            self.devices_table.setItem(row, 0, QTableWidgetItem(hostname))
            
            # MAC Address
            mac = device.get("mac", "")
            if not mac:
                mac = "-"
            self.devices_table.setItem(row, 1, QTableWidgetItem(mac))
            
            # IP Address
            ip_address = device.get("ip", "")
            ip_item = QTableWidgetItem(ip_address)
            
            # Mark hidden devices with a different background color if they are shown
            if ip_address in self.hidden_devices and self.show_hidden:
                ip_item.setBackground(QColor(255, 255, 200))  # Light yellow background
            
            self.devices_table.setItem(row, 2, ip_item)
            
            # Proxy Type Dropdown
            proxy_type_combo = ProxyTypeComboWidget(ip_address, self)
            proxy_info = device.get("proxy", {})
            
            # Set current proxy type if available
            if proxy_info and "type" in proxy_info:
                current_type = proxy_info.get("type", "").upper()
                index = proxy_type_combo.findText(current_type)
                if index >= 0:
                    proxy_type_combo.setCurrentIndex(index)
            
            self.devices_table.setCellWidget(row, 3, proxy_type_combo)
            self.proxy_type_widgets[ip_address] = proxy_type_combo
            
            # Proxy Input Field (without buttons)
            proxy_input = ProxyInputWidget(ip_address, self)
            
            # If there's existing proxy, format it as a string
            if proxy_info:
                server = proxy_info.get("server", "")
                port = proxy_info.get("port", "")
                username = proxy_info.get("username", "")
                password = proxy_info.get("password", "")
                
                if server and port and username and password:
                    proxy_string = f"{server}:{port}:{username}:{password}"
                    proxy_input.setText(proxy_string)
            
            self.devices_table.setCellWidget(row, 4, proxy_input)
            self.proxy_input_widgets[ip_address] = proxy_input
            
            # Execute Widget with Apply and Clear buttons
            execute_widget = ExecuteWidget(ip_address, self)
            self.devices_table.setCellWidget(row, 5, execute_widget)
            self.execute_widgets[ip_address] = execute_widget
            
            # Apply alternating row colors
            if row % 2 == 0:
                for col in range(6):
                    item = self.devices_table.item(row, col)
                    if item:
                        item.setBackground(QColor(250, 250, 250))
    
    def update_proxy_format(self, ip, proxy_type):
        """Update the proxy input format when proxy type changes"""
        if ip in self.proxy_input_widgets:
            proxy_input = self.proxy_input_widgets[ip]
            proxy_string = proxy_input.text().strip()
            
            # Only update if there's a valid proxy string
            if proxy_string and len(proxy_string.split(":")) >= 4:
                parts = proxy_string.split(":")
                server, port, username, password = parts[0], parts[1], parts[2], parts[3]
                
                # Set placeholder text based on the proxy type
                if proxy_type == "HTTP":
                    proxy_input.setPlaceholderText("ip:port:username:password (HTTP)")
                elif proxy_type == "SOCKS5":
                    proxy_input.setPlaceholderText("ip:port:username:password (SOCKS5)")
                else:  # PPPoE
                    proxy_input.setPlaceholderText("ip:port:username:password (PPPoE)")
    
    def apply_proxy_from_string(self, ip, proxy_string):
        """Apply proxy configuration from a string in the format ip:port:username:password"""
        try:
            parts = proxy_string.split(":")
            if len(parts) >= 4:
                server, port, username, password = parts[0], parts[1], parts[2], parts[3]
                
                # Get the selected proxy type
                proxy_type = "http"  # Default
                if ip in self.proxy_type_widgets:
                    proxy_type = self.proxy_type_widgets[ip].currentText().lower()
                
                proxy_config = {
                    "type": proxy_type,
                    "server": server,
                    "port": int(port),
                    "username": username,
                    "password": password,
                    "udp": True  # Default to True
                }
                
                # Create the payload format required by the API
                payload = {ip: proxy_config}
                
                response = self.api.update_proxy(payload)
                if response.get("success", False):
                    QMessageBox.information(self, "Success", f"Proxy configuration updated for {ip}")
                    self.refresh_devices()
                else:
                    QMessageBox.critical(self, "Error", "Failed to update proxy configuration")
            else:
                QMessageBox.warning(self, "Invalid Format", "Format string proxy harus ip:port:username:password")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error saat memproses string proxy: {str(e)}")
    
    def clear_proxy(self, ip):
        """Clear proxy configuration for a specific IP"""
        try:
            # Empty proxy configuration (removes proxy)
            proxy_config = {
                "type": "",
                "server": "",
                "port": 0,
                "username": "",
                "password": "",
                "udp": False
            }
            
            # Create the payload format required by the API
            payload = {ip: proxy_config}
            
            response = self.api.update_proxy(payload)
            if response.get("success", False):
                QMessageBox.information(self, "Success", f"Proxy configuration cleared for {ip}")
                # Clear the input field
                if ip in self.proxy_input_widgets:
                    self.proxy_input_widgets[ip].setText("")
                self.refresh_devices()
            else:
                QMessageBox.critical(self, "Error", "Failed to clear proxy configuration")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error saat menghapus konfigurasi proxy: {str(e)}")
    
    def apply_batch_proxy(self):
        """Apply the same proxy configuration to all devices"""
        proxy_string = self.batch_proxy_input.text().strip()
        if not proxy_string:
            QMessageBox.warning(self, "Missing Input", "Harap masukkan string proxy untuk batch update")
            return
            
        try:
            parts = proxy_string.split(":")
            if len(parts) >= 4:
                server, port, username, password = parts[0], parts[1], parts[2], parts[3]
                
                # Get the selected proxy type from batch dropdown
                proxy_type = self.batch_proxy_type.currentText().lower()
                
                # Create payload with all IP addresses in the table
                payload = {}
                
                for row in range(self.devices_table.rowCount()):
                    ip_item = self.devices_table.item(row, 2)
                    if ip_item:
                        ip = ip_item.text().strip()
                        payload[ip] = {
                            "type": proxy_type,
                            "server": server,
                            "port": int(port),
                            "username": username,
                            "password": password,
                            "udp": True  # Default to True
                        }
                
                if not payload:
                    QMessageBox.warning(self, "No Valid IPs", "Tidak ada IP valid pada perangkat")
                    return
                    
                # Update proxy for all devices at once
                response = self.api.update_proxy(payload)
                if response.get("success", False):
                    QMessageBox.information(self, "Success", f"Proxy configuration updated for {len(payload)} devices")
                    self.refresh_devices()
                else:
                    QMessageBox.critical(self, "Error", "Failed to update proxy configuration")
            else:
                QMessageBox.warning(self, "Invalid Format", "Format string proxy harus ip:port:username:password")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error saat memproses string proxy: {str(e)}")
    
    def clear_batch_proxy(self):
        """Clear proxy configuration for all devices"""
        try:
            # Create payload with all IPs in the table
            payload = {}
            
            for row in range(self.devices_table.rowCount()):
                ip_item = self.devices_table.item(row, 2)
                if ip_item:
                    ip = ip_item.text().strip()
                    payload[ip] = {
                        "type": "",
                        "server": "",
                        "port": 0,
                        "username": "",
                        "password": "",
                        "udp": False
                    }
            
            if not payload:
                QMessageBox.warning(self, "No Valid IPs", "Tidak ada IP valid pada perangkat")
                return
                
            # Clear proxy for all devices at once
            response = self.api.update_proxy(payload)
            if response.get("success", False):
                QMessageBox.information(self, "Success", f"Proxy configuration cleared for {len(payload)} devices")
                self.refresh_devices()
            else:
                QMessageBox.critical(self, "Error", "Failed to clear proxy configuration")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error saat menghapus konfigurasi proxy: {str(e)}")

    def toggle_show_hidden(self):
        self.show_hidden = self.show_hidden_checkbox.isChecked()
        self.refresh_devices()

    def show_context_menu(self, pos):
        # Get the row under the mouse pointer
        row = self.devices_table.indexAt(pos).row()
        if row < 0:
            return
        
        # Get the IP address of the device at this row
        ip_item = self.devices_table.item(row, 2)
        if not ip_item:
            return
        
        ip_address = ip_item.text().strip()
        
        # Create context menu
        context_menu = QMenu(self)
        
        # Add action to hide/show device
        if ip_address in self.hidden_devices:
            show_action = QAction("Show Device", self)
            show_action.triggered.connect(lambda: self.toggle_device_visibility(ip_address, False))
            context_menu.addAction(show_action)
        else:
            hide_action = QAction("Hide Device", self)
            hide_action.triggered.connect(lambda: self.toggle_device_visibility(ip_address, True))
            context_menu.addAction(hide_action)
        
        # Show the context menu
        context_menu.exec_(self.devices_table.mapToGlobal(pos))
    
    def toggle_device_visibility(self, ip_address, hide=True):
        if hide:
            self.hidden_devices.add(ip_address)
        else:
            self.hidden_devices.discard(ip_address)
        
        self.refresh_devices()
        
    def distribute_random_proxies(self):
        """Randomly distribute different proxies to all connected devices"""
        # Get all proxy strings from the text input
        proxy_text = self.random_proxy_input.toPlainText().strip()
        if not proxy_text:
            QMessageBox.warning(self, "Missing Input", "Harap masukkan daftar proxy untuk didistribusikan")
            return
            
        # Parse proxy strings (one per line)
        proxy_list = []
        for line in proxy_text.split('\n'):
            line = line.strip()
            if line and len(line.split(':')) >= 4:
                proxy_list.append(line)
        
        if not proxy_list:
            QMessageBox.warning(self, "Invalid Input", "Tidak ada proxy valid yang ditemukan")
            return
            
        # Get all connected device IPs
        device_ips = []
        for row in range(self.devices_table.rowCount()):
            ip_item = self.devices_table.item(row, 2)
            if ip_item:
                device_ips.append(ip_item.text().strip())
        
        if not device_ips:
            QMessageBox.warning(self, "No Devices", "Tidak ada perangkat terkoneksi")
            return
            
        # Confirm before proceeding
        confirmed = QMessageBox.question(
            self, 
            "Confirm Random Distribution", 
            f"Apakah Anda yakin ingin mendistribusikan {len(proxy_list)} proxy secara acak ke {len(device_ips)} perangkat?",
            QMessageBox.Yes | QMessageBox.No
        ) == QMessageBox.Yes
        
        if not confirmed:
            return
            
        try:
            # Get the selected proxy type
            proxy_type = self.random_proxy_type.currentText().lower()
            
            # Shuffle the proxy list to randomize distribution
            import random
            random.shuffle(proxy_list)
            
            # If there are more devices than proxies, we'll need to reuse some proxies
            # If there are more proxies than devices, we'll only use some of the proxies
            assigned_proxies = {}
            
            # Assign proxies to devices without duplication as much as possible
            for i, ip in enumerate(device_ips):
                # Get a proxy from the list (cycling through if needed)
                proxy_string = proxy_list[i % len(proxy_list)]
                
                # Parse the proxy string
                parts = proxy_string.split(":")
                server, port, username, password = parts[0], parts[1], parts[2], parts[3]
                
                # Create proxy config
                assigned_proxies[ip] = {
                    "type": proxy_type,
                    "server": server,
                    "port": int(port),
                    "username": username,
                    "password": password,
                    "udp": True
                }
            
            # Update proxy for all devices at once
            response = self.api.update_proxy(assigned_proxies)
            if response.get("success", False):
                QMessageBox.information(self, "Success", f"Proxy didistribusikan secara acak ke {len(assigned_proxies)} perangkat")
                self.refresh_devices()
            else:
                QMessageBox.critical(self, "Error", "Gagal mendistribusikan proxy")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error saat mendistribusikan proxy: {str(e)}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")  # Use Fusion style for a modern look
    window = RouterGUI()
    window.show()
    sys.exit(app.exec_())

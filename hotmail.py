from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QPushButton, QLabel, QMessageBox, QDialog, QHBoxLayout, QScrollArea, QFrame, QLineEdit, QGroupBox, QSizePolicy, QSpinBox,
    QComboBox, QTabWidget
)
from PyQt5.QtCore import pyqtSignal, QObject, Qt, QTimer, QEasingCurve, QPropertyAnimation
from PyQt5.QtGui import QFont, QColor, QPalette
import sys
import requests
import threading

def load_accounts():
    akun_list = []
    try:
        with open("akun.txt", "r") as file:
            for line in file:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                try:
                    # Cek apakah format menggunakan : sebagai separator utama
                    if ":" in line:
                        parts = line.split(":")
                    else:
                        parts = line.split(":")
                        
                    if len(parts) >= 2:  # Minimal ada email dan password
                        email = parts[0].strip()
                        password = parts[1].strip()
                        
                        # Buat dict untuk menyimpan semua informasi
                        account_data = {
                            'email': email,
                            'password': password
                        }
                        
                        # Tambahkan field opsional jika tersedia (urutan berdasarkan field yang umum)
                        field_names = [
                            'recovery_email', 'phone', 'first_name', 'last_name', 
                            'birthdate', 'country', 'imap', 'smtp', 'pop3',
                            'cookies', 'user_agent', 'proxy', 'ip', 'created_date'
                        ]
                        
                        # Map field tambahan jika ada
                        for i, field_name in enumerate(field_names):
                            if i + 2 < len(parts) and parts[i + 2].strip():
                                account_data[field_name] = parts[i + 2].strip()
                        
                        # Untuk kompatibilitas dengan kode lama, kembalikan tuple (email, password)
                        # tapi simpan data lengkap dalam account_data untuk penggunaan masa depan
                        akun_list.append((email, password, account_data))
                except ValueError:
                    continue
    except Exception as e:
        return [], str(e)
    return akun_list, None

class SignalEmitter(QObject):
    update_blocks = pyqtSignal(list)
    show_error = pyqtSignal(str)

class EditAkunDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit akun.txt")
        self.setGeometry(600, 250, 900, 500)
        layout = QVBoxLayout()
        from PyQt5.QtWidgets import QTextEdit
        self.text_edit = QTextEdit()
        try:
            with open("akun.txt", "r") as f:
                self.text_edit.setPlainText(f.read())
        except Exception as e:
            self.text_edit.setPlainText("")
        layout.addWidget(self.text_edit)
        btn_layout = QHBoxLayout()
        self.btn_simpan = QPushButton("Simpan")
        self.btn_simpan.clicked.connect(self.simpan)
        btn_layout.addWidget(self.btn_simpan)
        self.btn_batal = QPushButton("Batal")
        self.btn_batal.clicked.connect(self.reject)
        btn_layout.addWidget(self.btn_batal)
        layout.addLayout(btn_layout)
        self.setLayout(layout)

    def simpan(self):
        try:
            with open("akun.txt", "w") as f:
                f.write(self.text_edit.toPlainText())
            QMessageBox.information(self, "Berhasil", "akun.txt berhasil disimpan.")
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal menyimpan: {e}")

class AnimatedButton(QPushButton):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._original_style = self.styleSheet()
        self._animation = QPropertyAnimation(self, b"geometry")
        self._animation.setDuration(120)
        self._animation.setEasingCurve(QEasingCurve.OutQuad)
        self.clicked.connect(self.animate_click)

    def animate_click(self):
        rect = self.geometry()
        shrink = rect.adjusted(3, 3, -3, -3)
        self._animation.stop()
        self._animation.setStartValue(rect)
        self._animation.setKeyValueAt(0.5, shrink)
        self._animation.setEndValue(rect)
        self._animation.start()

class EmailOtpBlock(QGroupBox):
    def __init__(self, email, password="", parent=None, index=0, account_data=None):
        super().__init__(parent)
        self._email = email
        self.account_data = account_data or {}
        
        # Kembali ke style asli
        self.setStyleSheet("""
            QGroupBox {
                background-color: #f7fafd;
                border: 1px solid #b6c7d6;
                border-radius: 8px;
                margin-top: 4px;
                margin-bottom: 4px;
            }
        """)
        
        # Satu baris layout seperti aslinya
        main_layout = QHBoxLayout()
        main_layout.setSpacing(8)
        main_layout.setContentsMargins(8, 6, 8, 6)
        
        # Font setup
        font_label = QFont()
        font_label.setPointSize(9)
        font_label.setBold(True)
        font_edit = QFont()
        font_edit.setPointSize(9)
        font_btn = QFont()
        font_btn.setPointSize(9)
        font_btn.setBold(True)
        
        # Nomor urut
        self.lbl_nomor = QLabel(f"{index+1}.")
        self.lbl_nomor.setFont(font_label)
        self.lbl_nomor.setFixedWidth(30)
        self.lbl_nomor.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.addWidget(self.lbl_nomor)
        
        # Email section
        email_section = QHBoxLayout()
        lbl_email = QLabel("Email:")
        lbl_email.setFont(font_label)
        lbl_email.setFixedWidth(40)
        email_section.addWidget(lbl_email)
        
        self.email_edit = QLineEdit(email)
        self.email_edit.setReadOnly(True)
        self.email_edit.setFont(font_edit)
        self.email_edit.setFixedHeight(24)
        email_section.addWidget(self.email_edit)
        
        self.btn_copy_email = AnimatedButton("Copy")
        self.btn_copy_email.setFont(font_btn)
        self.btn_copy_email.setStyleSheet("background-color: #e3f2fd; border-radius: 6px; padding:2px 0;")
        self.btn_copy_email.setFixedWidth(50)
        self.btn_copy_email.setFixedHeight(22)
        self.btn_copy_email.clicked.connect(self.copy_email)
        email_section.addWidget(self.btn_copy_email)
        
        main_layout.addLayout(email_section, 4)
        
        # Password section
        pass_section = QHBoxLayout()
        lbl_pass = QLabel("Pass:")
        lbl_pass.setFont(font_label)
        lbl_pass.setFixedWidth(40)
        pass_section.addWidget(lbl_pass)
        
        self.pass_edit = QLineEdit(password)
        self.pass_edit.setReadOnly(True)
        self.pass_edit.setFont(font_edit)
        self.pass_edit.setFixedHeight(24)
        pass_section.addWidget(self.pass_edit)
        
        self.btn_copy_pass = AnimatedButton("Copy")
        self.btn_copy_pass.setFont(font_btn)
        self.btn_copy_pass.setStyleSheet("background-color: #e3f2fd; border-radius: 6px; padding:2px 0;")
        self.btn_copy_pass.setFixedWidth(50)
        self.btn_copy_pass.setFixedHeight(22)
        self.btn_copy_pass.clicked.connect(self.copy_password)
        pass_section.addWidget(self.btn_copy_pass)
        
        main_layout.addLayout(pass_section, 3)
        
        # Tombol hapus
        self.btn_hapus = AnimatedButton("🗑️")
        self.btn_hapus.setFont(font_btn)
        self.btn_hapus.setStyleSheet("background-color: #ffcdd2; border-radius: 6px; padding:2px 0;")
        self.btn_hapus.setFixedWidth(30)
        self.btn_hapus.setFixedHeight(22)
        self.btn_hapus.clicked.connect(self.hapus_email)
        main_layout.addWidget(self.btn_hapus)
        
        self.setLayout(main_layout)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(40)  # Tetapkan tinggi tetap untuk semua blok

    def copy_email(self):
        clipboard = QApplication.clipboard()
        if clipboard:
            clipboard.setText(self.email_edit.text())
        self.show_check_animation(self.btn_copy_email, "Copy")

    def copy_password(self):
        clipboard = QApplication.clipboard()
        if clipboard:
            clipboard.setText(self.pass_edit.text())
        self.show_check_animation(self.btn_copy_pass, "Copy")

    def show_check_animation(self, button, original_text):
        button.setText("✔️")
        button.setStyleSheet(button.styleSheet() + "background-color: #c8e6c9;")
        QTimer.singleShot(1000, lambda: self.reset_button(button, original_text))

    def reset_button(self, button, original_text):
        button.setText(original_text)
        if "Copy" == original_text:
            button.setStyleSheet("background-color: #e3f2fd; border-radius: 6px;")
        else:
            button.setStyleSheet("background-color: #ffcdd2; border-radius: 6px;")

    def hapus_email(self):
        # Ambil email yang akan dihapus
        email = self.email_edit.text()
        
        # Buat dialog konfirmasi
        konfirmasi = QMessageBox.question(
            self,
            "Konfirmasi Hapus",
            f"Apakah Anda yakin ingin menghapus email\n{email}?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        # Jika tombol Ya ditekan
        if konfirmasi == QMessageBox.Yes:
            try:
                # Hapus email dari file
                with open("akun.txt", "r") as f:
                    lines = [l.strip() for l in f if l.strip()]
                with open("akun.txt", "w") as f:
                    for l in lines:
                        parts = l.split(":")
                        if parts and parts[0] != email:
                            f.write(l + "\n")
                
                # Refresh tampilan
                parent_widget = self.parent()
                if parent_widget and hasattr(parent_widget, 'refresh_list'):
                    parent_widget.refresh_list()
                
                # Tampilkan pesan berhasil
                QMessageBox.information(self, "Berhasil", "Email berhasil dihapus!")
                
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Gagal menghapus email: {e}")

    def copy_all_data(self):
        # Buat string dengan semua data akun
        data_parts = [self.email_edit.text(), self.pass_edit.text()]
        
        # Tambahkan data tambahan jika ada
        if self.account_data:
            # Daftar field yang akan ditampilkan dalam urutan prioritas
            field_display = [
                ('recovery_email', 'Recovery Email'),
                ('phone', 'Phone'),
                ('first_name', 'First Name'),
                ('last_name', 'Last Name'),
                ('birthdate', 'Birth Date'),
                ('country', 'Country'),
                ('imap', 'IMAP'),
                ('smtp', 'SMTP'),
                ('pop3', 'POP3'),
                ('cookies', 'Cookies'),
                ('user_agent', 'User Agent'),
                ('proxy', 'Proxy'),
                ('ip', 'IP'),
                ('created_date', 'Created Date')
            ]
            
            additional_info = []
            for field_key, field_label in field_display:
                if field_key in self.account_data and self.account_data[field_key]:
                    additional_info.append(f"{field_label}: {self.account_data[field_key]}")
            
            if additional_info:
                data_parts.extend([f"[{info}]" for info in additional_info])
        
        # Gabungkan semua data
        all_data = " : ".join(data_parts)
        
        # Copy ke clipboard
        clipboard = QApplication.clipboard()
        if clipboard:
            clipboard.setText(all_data)
        
        self.show_check_animation(self.btn_copy_all, "📋")

class BeliHotmailDialog(QDialog):
    def __init__(self, parent=None, api_token=None):
        super().__init__(parent)
        self.setWindowTitle("Beli Hotmail Baru")
        self.setGeometry(700, 400, 500, 350)
        layout = QVBoxLayout()
        
        # Tab untuk berbagai fungsi
        self.tab_widget = QTabWidget()
        
        # Tab untuk membeli akun
        self.buy_tab = QWidget()
        buy_layout = QVBoxLayout()
        
        # Quantity
        qty_row = QHBoxLayout()
        qty_row.addWidget(QLabel("Quantity:"))
        self.qty_spin = QSpinBox()
        self.qty_spin.setMinimum(1)
        self.qty_spin.setMaximum(100)
        self.qty_spin.setValue(1)
        qty_row.addWidget(self.qty_spin)
        buy_layout.addLayout(qty_row)
        
        # Product ID
        pid_row = QHBoxLayout()
        pid_row.addWidget(QLabel("Product ID:"))
        self.pid_edit = QLineEdit()
        self.pid_edit.setText("5")
        pid_row.addWidget(self.pid_edit)
        buy_layout.addLayout(pid_row)
        
        # Status saldo
        self.balance_label = QLabel("Saldo: Belum dicek")
        self.balance_label.setStyleSheet("color: #666;")
        buy_layout.addWidget(self.balance_label)
        
        # Tombol cek saldo
        self.btn_check_balance = AnimatedButton("Cek Saldo")
        self.btn_check_balance.setStyleSheet("background-color: #e3f2fd; border-radius: 8px; padding: 6px 12px;")
        self.btn_check_balance.clicked.connect(self.check_balance)
        buy_layout.addWidget(self.btn_check_balance)
        
        # Tombol beli
        self.btn_beli = AnimatedButton("Beli Hotmail")
        self.btn_beli.setStyleSheet("background-color: #c8e6c9; border-radius: 8px; padding: 6px 12px;")
        self.btn_beli.clicked.connect(self.beli_hotmail)
        buy_layout.addWidget(self.btn_beli)
        
        self.buy_tab.setLayout(buy_layout)
        self.tab_widget.addTab(self.buy_tab, "Beli Akun")
        
        # Tab untuk pengaturan
        self.settings_tab = QWidget()
        settings_layout = QVBoxLayout()
        
        # API Token
        token_row = QHBoxLayout()
        token_row.addWidget(QLabel("API Token:"))
        self.token_edit = QLineEdit()
        if api_token:
            self.token_edit.setText(api_token)
        token_row.addWidget(self.token_edit)
        settings_layout.addLayout(token_row)
        
        # Tombol simpan
        self.btn_save = AnimatedButton("Simpan Token")
        self.btn_save.setStyleSheet("background-color: #bbdefb; border-radius: 8px; padding: 6px 12px;")
        self.btn_save.clicked.connect(self.save_token)
        settings_layout.addWidget(self.btn_save)
        
        self.settings_tab.setLayout(settings_layout)
        self.tab_widget.addTab(self.settings_tab, "Pengaturan")
        
        layout.addWidget(self.tab_widget)
        self.setLayout(layout)
        self.api_token = api_token
    
    def save_token(self):
        self.api_token = self.token_edit.text().strip()
        if self.api_token:
            QMessageBox.information(self, "Sukses", "API Token berhasil disimpan.")
            # Kirim token ke parent
            parent_widget = self.parent()
            if parent_widget and hasattr(parent_widget, 'set_api_token'):
                parent_widget.set_api_token(self.api_token)
        else:
            QMessageBox.warning(self, "Peringatan", "API Token tidak boleh kosong.")
    
    def check_balance(self):
        if not self.api_token:
            QMessageBox.warning(self, "Token Kosong", "Token API belum diisi. Silakan masukan token terlebih dahulu di tab Pengaturan.")
            return
        
        url = "https://unlimitmail.com/api/user"
        headers = {"Content-Type": "application/json"}
        data = {"token": self.api_token}
        
        try:
            response = requests.post(url, json=data, headers=headers, verify=False)
            if response.status_code == 200:
                resp_json = response.json()
                if resp_json.get("success"):
                    user_data = resp_json.get("user", [])[0]
                    coin = user_data.get("coin", 0)
                    username = user_data.get("username", "")
                    email = user_data.get("email", "")
                    
                    self.balance_label.setText(f"Saldo: {coin} coin")
                    QMessageBox.information(self, "Saldo", f"Username: {username}\nEmail: {email}\nSaldo: {coin} coin")
                else:
                    QMessageBox.warning(self, "Gagal", "Gagal mengecek saldo: User tidak ditemukan")
            else:
                QMessageBox.warning(self, "Gagal", f"Gagal mengecek saldo. Status code: {response.status_code}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error: {e}")

    def beli_hotmail(self):
        if not self.api_token:
            QMessageBox.warning(self, "Token Kosong", "Token API belum diisi. Silakan masukan token terlebih dahulu di tab Pengaturan.")
            return
        url = "https://unlimitmail.com/api/buyHotMailUd"
        headers = {"Content-Type": "application/json"}
        data = {
            "quantity": self.qty_spin.value(),
            "token": self.api_token,
            "product_id": int(self.pid_edit.text()),
            "type": "full, full_2, except, email_pass_refresh_client"
        }
        try:
            import requests
            response = requests.post(url, json=data, headers=headers, verify=False)
            if response.status_code == 200:
                resp_json = response.json()
                self.append_to_akun_txt(resp_json)
                # Tampilkan email baru di GUI jika parent MainWindow
                parent_widget = self.parent()
                if parent_widget and hasattr(parent_widget, 'tampilkan_email'):
                    parent_widget.tampilkan_email()
                QMessageBox.information(self, "Sukses", f"Pembelian berhasil:\n{resp_json}")
                self.accept()
            else:
                QMessageBox.warning(self, "Gagal", f"Gagal membeli. Status code: {response.status_code}\n{response.text}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error: {e}")

    def append_to_akun_txt(self, resp_json):
        # Cek kemungkinan field 'data' atau 'accounts' atau list akun di response
        akun_lines = []
        if isinstance(resp_json, dict):
            if 'data' in resp_json and isinstance(resp_json['data'], list):
                akun_lines = resp_json['data']
            elif 'accounts' in resp_json and isinstance(resp_json['accounts'], list):
                akun_lines = resp_json['accounts']
            elif 'result' in resp_json and isinstance(resp_json['result'], list):
                akun_lines = resp_json['result']
        elif isinstance(resp_json, list):
            akun_lines = resp_json
        
        # Baca akun.txt yang sudah ada
        try:
            with open("akun.txt", "r") as f:
                existing = set([line.strip() for line in f if line.strip()])
        except Exception:
            existing = set()
        
        new_lines = []
        for akun in akun_lines:
            # Jika akun berupa dict, ambil semua field yang tersedia
            if isinstance(akun, dict):
                # Cek kemungkinan field yang ada
                email = akun.get("email") or akun.get("user") or ""
                password = akun.get("password") or akun.get("pass") or ""
                
                if email and password:
                    # Buat list field untuk menyimpan semua informasi
                    fields = [email, password]
                    
                    # Tambahkan field opsional jika tersedia
                    optional_fields = [
                        'recovery_email', 'recovery_mail', 'backup_email',
                        'phone', 'phone_number', 'mobile',
                        'first_name', 'fname', 'firstname',
                        'last_name', 'lname', 'lastname',
                        'birthdate', 'birth_date', 'dob',
                        'country', 'location', 'region',
                        'imap', 'smtp', 'pop3',
                        'cookies', 'user_agent', 'ua',
                        'proxy', 'ip',
                        'created_date', 'creation_date'
                    ]
                    
                    for field in optional_fields:
                        value = akun.get(field, "")
                        if value:
                            fields.append(str(value))
                    
                    # Gabungkan semua field dengan separator :
                    line = ":".join(fields)
                    if line not in existing:
                        new_lines.append(line)
                        existing.add(line)
            
            # Jika akun berupa string (format lama)
            elif isinstance(akun, str):
                if ":" in akun:
                    parts = akun.split(":")
                else:
                    parts = akun.split(":")
                
                if len(parts) >= 2:
                    email = parts[0]
                    password = parts[1]
                    # Untuk string, tetap gunakan format asli tapi pastikan menggunakan :
                    line = ":".join(parts)
                    if line not in existing:
                        new_lines.append(line)
                        existing.add(line)
        
        if new_lines:
            with open("akun.txt", "a") as f:
                for line in new_lines:
                    f.write(line + "\n")

class BeliHotmail007Dialog(QDialog):
    def __init__(self, parent=None, client_key=None):
        super().__init__(parent)
        self.setWindowTitle("Beli Hotmail/Outlook (Hotmail007)")
        self.setGeometry(700, 400, 500, 350)
        self.client_key = client_key
        self.is_rapid_buying = False

        # Tambahkan signal untuk update UI
        self.signal_emitter = SignalEmitter()
        self.signal_emitter.update_blocks.connect(self.handle_success)
        self.signal_emitter.show_error.connect(self.handle_error)

        layout = QVBoxLayout()
        
        # Tab untuk berbagai fungsi
        self.tab_widget = QTabWidget()
        
        # Tab untuk membeli akun
        self.buy_tab = QWidget()
        buy_layout = QVBoxLayout()
        
        # Tipe mail
        mail_type_row = QHBoxLayout()
        mail_type_row.addWidget(QLabel("Tipe Mail:"))
        self.mail_type_combo = QComboBox()
        self.mail_type_combo.addItems(["hotmail", "outlook", "hotmail Trusted", "outlook Trusted"])
        mail_type_row.addWidget(self.mail_type_combo)
        buy_layout.addLayout(mail_type_row)
        
        # Quantity
        qty_row = QHBoxLayout()
        qty_row.addWidget(QLabel("Jumlah:"))
        self.qty_spin = QSpinBox()
        self.qty_spin.setMinimum(1)
        self.qty_spin.setMaximum(100)
        self.qty_spin.setValue(1)
        qty_row.addWidget(self.qty_spin)
        buy_layout.addLayout(qty_row)
        
        # Status stok
        self.stock_label = QLabel("Stok: Belum dicek")
        self.stock_label.setStyleSheet("color: #666;")
        buy_layout.addWidget(self.stock_label)
        
        # Status saldo
        self.balance_label = QLabel("Saldo: Belum dicek")
        self.balance_label.setStyleSheet("color: #666;")
        buy_layout.addWidget(self.balance_label)
        
        # Tombol cek stok
        self.btn_check_stock = AnimatedButton("Cek Stok")
        self.btn_check_stock.setStyleSheet("background-color: #e3f2fd; border-radius: 8px; padding: 6px 12px;")
        self.btn_check_stock.clicked.connect(self.check_stock)
        buy_layout.addWidget(self.btn_check_stock)
        
        # Tombol cek saldo
        self.btn_check_balance = AnimatedButton("Cek Saldo")
        self.btn_check_balance.setStyleSheet("background-color: #e3f2fd; border-radius: 8px; padding: 6px 12px;")
        self.btn_check_balance.clicked.connect(self.check_balance)
        buy_layout.addWidget(self.btn_check_balance)
        
        # Tombol beli
        self.btn_buy = AnimatedButton("Beli Akun")
        self.btn_buy.setStyleSheet("background-color: #c8e6c9; border-radius: 8px; padding: 6px 12px;")
        self.btn_buy.clicked.connect(self.buy_accounts)
        buy_layout.addWidget(self.btn_buy)

        # Tombol Rapid Buy
        self.btn_rapid_buy = AnimatedButton("Rapid Buy")
        self.btn_rapid_buy.setStyleSheet("background-color: #ff9800; color: #fff; font-weight: bold; border-radius: 8px; padding: 6px 12px;")
        self.btn_rapid_buy.clicked.connect(self.toggle_rapid_buy)
        buy_layout.addWidget(self.btn_rapid_buy)

        # Status label untuk Rapid Buy
        self.rapid_buy_status = QLabel("")
        self.rapid_buy_status.setStyleSheet("color: #666;")
        buy_layout.addWidget(self.rapid_buy_status)
        
        self.buy_tab.setLayout(buy_layout)
        self.tab_widget.addTab(self.buy_tab, "Beli Akun")
        
        # Tab untuk pengaturan
        self.settings_tab = QWidget()
        settings_layout = QVBoxLayout()
        
        # Client Key
        key_row = QHBoxLayout()
        key_row.addWidget(QLabel("Client Key:"))
        self.client_key_edit = QLineEdit()
        if client_key:
            self.client_key_edit.setText(client_key)
        key_row.addWidget(self.client_key_edit)
        settings_layout.addLayout(key_row)
        
        # Tombol simpan
        self.btn_save = AnimatedButton("Simpan Client Key")
        self.btn_save.setStyleSheet("background-color: #bbdefb; border-radius: 8px; padding: 6px 12px;")
        self.btn_save.clicked.connect(self.save_client_key)
        settings_layout.addWidget(self.btn_save)
        
        self.settings_tab.setLayout(settings_layout)
        self.tab_widget.addTab(self.settings_tab, "Pengaturan")
        
        layout.addWidget(self.tab_widget)
        self.setLayout(layout)
    
    def save_client_key(self):
        self.client_key = self.client_key_edit.text().strip()
        if self.client_key:
            QMessageBox.information(self, "Sukses", "Client Key berhasil disimpan.")
            # Kirim client key ke parent
            parent_widget = self.parent()
            if parent_widget and hasattr(parent_widget, 'set_hotmail007_client_key'):
                parent_widget.set_hotmail007_client_key(self.client_key)
        else:
            QMessageBox.warning(self, "Peringatan", "Client Key tidak boleh kosong.")
    
    def check_stock(self):
        if not self.client_key:
            QMessageBox.warning(self, "Client Key Kosong", "Silakan masukkan Client Key terlebih dahulu di tab Pengaturan.")
            return
            
        mail_type = self.mail_type_combo.currentText()
        try:
            url = f"https://gapi.hotmail007.com/api/mail/getStock?mailType={mail_type}"
            response = requests.get(url, verify=False)
            if response.status_code == 200:
                data = response.json()
                if data.get("success"):
                    stock = data.get("data", 0)
                    self.stock_label.setText(f"Stok {mail_type}: {stock}")
                    QMessageBox.information(self, "Stok", f"Stok {mail_type}: {stock}")
                else:
                    QMessageBox.warning(self, "Gagal", f"Gagal mengecek stok: {data.get('code')}")
            else:
                QMessageBox.warning(self, "Gagal", f"Gagal mengecek stok. Status code: {response.status_code}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error: {e}")
    
    def check_balance(self):
        if not self.client_key:
            QMessageBox.warning(self, "Client Key Kosong", "Silakan masukkan Client Key terlebih dahulu di tab Pengaturan.")
            return
            
        try:
            url = f"https://gapi.hotmail007.com/api/user/balance?clientKey={self.client_key}"
            response = requests.get(url, verify=False)
            if response.status_code == 200:
                data = response.json()
                if data.get("success"):
                    balance = data.get("data", 0)
                    self.balance_label.setText(f"Saldo: ${balance}")
                    QMessageBox.information(self, "Saldo", f"Saldo Anda: ${balance}")
                else:
                    QMessageBox.warning(self, "Gagal", f"Gagal mengecek saldo: {data.get('code')}")
            else:
                QMessageBox.warning(self, "Gagal", f"Gagal mengecek saldo. Status code: {response.status_code}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error: {e}")
    
    def buy_accounts(self):
        if not self.client_key:
            QMessageBox.warning(self, "Client Key Kosong", "Silakan masukkan Client Key terlebih dahulu di tab Pengaturan.")
            return
            
        mail_type = self.mail_type_combo.currentText()
        quantity = self.qty_spin.value()
        
        try:
            url = f"https://gapi.hotmail007.com/api/mail/getMail?clientKey={self.client_key}&mailType={mail_type}&quantity={quantity}"
            response = requests.get(url, verify=False)
            if response.status_code == 200:
                data = response.json()
                if data.get("success"):
                    accounts = data.get("data", [])
                    self.append_to_akun_txt(accounts)
                    # Tampilkan email baru di GUI jika parent MainWindow
                    parent_widget = self.parent()
                    if parent_widget and hasattr(parent_widget, 'tampilkan_email'):
                        parent_widget.tampilkan_email()
                    QMessageBox.information(self, "Sukses", f"Pembelian berhasil: {len(accounts)} akun telah ditambahkan")
                    self.accept()
                else:
                    QMessageBox.warning(self, "Gagal", f"Gagal membeli akun: {data.get('code')}")
            else:
                QMessageBox.warning(self, "Gagal", f"Gagal membeli akun. Status code: {response.status_code}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error: {e}")
    
    def append_to_akun_txt(self, accounts):
        if not accounts:
            return
            
        # Baca akun.txt yang sudah ada
        try:
            with open("akun.txt", "r") as f:
                existing = set([line.strip() for line in f if line.strip()])
        except Exception:
            existing = set()
            
        new_lines = []
        for account in accounts:
            # Jika account berupa dict (format JSON lengkap)
            if isinstance(account, dict):
                email = account.get("email") or account.get("user") or ""
                password = account.get("password") or account.get("pass") or ""
                
                if email and password:
                    # Buat list field untuk menyimpan semua informasi
                    fields = [email, password]
                    
                    # Tambahkan field opsional jika tersedia
                    optional_fields = [
                        'recovery_email', 'recovery_mail', 'backup_email',
                        'phone', 'phone_number', 'mobile',
                        'first_name', 'fname', 'firstname',
                        'last_name', 'lname', 'lastname',
                        'birthdate', 'birth_date', 'dob',
                        'country', 'location', 'region',
                        'imap', 'smtp', 'pop3',
                        'cookies', 'user_agent', 'ua',
                        'proxy', 'ip',
                        'created_date', 'creation_date'
                    ]
                    
                    for field in optional_fields:
                        value = account.get(field, "")
                        if value:
                            fields.append(str(value))
                    
                    # Gabungkan semua field dengan separator :
                    line = ":".join(fields)
                    if line not in existing:
                        new_lines.append(line)
                        existing.add(line)
            
            # Jika account berupa string (format default Hotmail007: "email:password")
            elif isinstance(account, str):
                if ":" in account:
                    parts = account.split(":")
                elif ":" in account:
                    parts = account.split(":")
                else:
                    continue
                    
                if len(parts) >= 2:
                    email = parts[0].strip()
                    password = parts[1].strip()
                    
                    # Untuk format string dari Hotmail007, buat format standar dengan semua parts
                    # Tapi tetap pertahankan email:password minimal
                    if email and password:
                        # Bersihkan dan gabungkan dengan :
                        cleaned_parts = [p.strip() for p in parts if p.strip()]
                        line = ":".join(cleaned_parts)
                        if line not in existing:
                            new_lines.append(line)
                            existing.add(line)
                    
        if new_lines:
            with open("akun.txt", "a") as f:
                for line in new_lines:
                    f.write(line + "\n")

    def toggle_rapid_buy(self):
        if not self.is_rapid_buying:
            self.start_rapid_buy()
        else:
            self.stop_rapid_buy()

    def start_rapid_buy(self):
        self.is_rapid_buying = True
        self.btn_rapid_buy.setText("Stop Rapid Buy")
        self.btn_rapid_buy.setStyleSheet("background-color: #f44336; color: #fff; font-weight: bold; border-radius: 8px; padding: 6px 12px;")
        self.rapid_buy()

    def stop_rapid_buy(self):
        self.is_rapid_buying = False
        self.btn_rapid_buy.setText("Rapid Buy")
        self.btn_rapid_buy.setStyleSheet("background-color: #ff9800; color: #fff; font-weight: bold; border-radius: 8px; padding: 6px 12px;")
        self.rapid_buy_status.setText("Rapid Buy dihentikan.")
        self.rapid_buy_status.setStyleSheet("color: #666;")

    def rapid_buy(self):
        if not self.client_key:
            QMessageBox.warning(self, "Client Key Kosong", "Silakan masukkan Client Key terlebih dahulu di tab Pengaturan.")
            return
            
        mail_type = self.mail_type_combo.currentText()
        quantity = self.qty_spin.value()
        
        def attempt_buy():
            try:
                url = f"https://gapi.hotmail007.com/api/mail/getMail?clientKey={self.client_key}&mailType={mail_type}&quantity={quantity}"
                response = requests.get(url, verify=False)
                
                # Print response ke konsol
                print(f"\n=== RAPID BUY ATTEMPT ===")
                print(f"URL: {url}")
                print(f"Status Code: {response.status_code}")
                print(f"Response: {response.text}")
                print("========================\n")
                
                if response.status_code == 200:
                    data = response.json()
                    if data.get("success"):
                        accounts = data.get("data", [])
                        # Gunakan signal untuk update UI
                        self.signal_emitter.update_blocks.emit([accounts])
                        return True
                    else:
                        error_msg = f"Gagal: {data.get('code')} - Mencoba lagi..."
                        self.signal_emitter.show_error.emit(error_msg)
                        return False
                else:
                    error_msg = f"Gagal (Status {response.status_code}) - Mencoba lagi..."
                    self.signal_emitter.show_error.emit(error_msg)
                    return False
            except Exception as e:
                error_msg = f"Error: {str(e)} - Mencoba lagi..."
                self.signal_emitter.show_error.emit(error_msg)
                return False

        def buy_thread():
            while self.is_rapid_buying:
                if attempt_buy():
                    break
                import time
                time.sleep(1)

        # Mulai thread baru untuk pembelian berulang
        threading.Thread(target=buy_thread, daemon=True).start()

    def handle_success(self, result):
        accounts = result[0]  # Ambil data akun dari result
        self.append_to_akun_txt(accounts)
        parent_widget = self.parent()
        if parent_widget and hasattr(parent_widget, 'tampilkan_email'):
            parent_widget.tampilkan_email()
        self.rapid_buy_status.setText(f"Berhasil membeli {len(accounts)} akun!")
        self.rapid_buy_status.setStyleSheet("color: green;")
        self.stop_rapid_buy()
        QMessageBox.information(self, "Sukses", f"Pembelian berhasil: {len(accounts)} akun telah ditambahkan")
        self.accept()

    def handle_error(self, error_msg):
        self.rapid_buy_status.setText(error_msg)
        self.rapid_buy_status.setStyleSheet("color: orange;")
        print(f"Error: {error_msg}")

def clean_akun_txt():
    try:
        # Baca semua akun menggunakan fungsi load_accounts yang sudah diperbarui
        akun_list, error = load_accounts()
        if error:
            return False, error
        
        # Format ulang dan tulis kembali
        cleaned_accounts = []
        for account_tuple in akun_list:
            # account_tuple bisa berupa (email, password) atau (email, password, account_data)
            if len(account_tuple) >= 2:
                email = account_tuple[0].strip()
                password = account_tuple[1].strip()
                
                if email and password:
                    # Jika ada data lengkap, gunakan itu
                    if len(account_tuple) > 2 and isinstance(account_tuple[2], dict):
                        account_data = account_tuple[2]
                        
                        # Buat list field dalam urutan standar
                        fields = [email, password]
                        
                        # Tambahkan field opsional dalam urutan yang konsisten
                        field_order = [
                            'recovery_email', 'phone', 'first_name', 'last_name', 
                            'birthdate', 'country', 'imap', 'smtp', 'pop3',
                            'cookies', 'user_agent', 'proxy', 'ip', 'created_date'
                        ]
                        
                        for field_name in field_order:
                            if field_name in account_data and account_data[field_name]:
                                fields.append(str(account_data[field_name]))
                        
                        # Gabungkan dengan :
                        line = ":".join(fields)
                        cleaned_accounts.append(line)
                    else:
                        # Format lama, hanya email dan password
                        cleaned_accounts.append(f"{email}:{password}")
        
        # Hapus duplikat sambil mempertahankan urutan
        unique_accounts = []
        seen = set()
        for account in cleaned_accounts:
            if account not in seen:
                unique_accounts.append(account)
                seen.add(account)
        
        # Tulis ulang file dengan format bersih
        with open("akun.txt", "w") as f:
            for account in unique_accounts:
                f.write(account + "\n")
                
        return True, None
    except Exception as e:
        return False, str(e)

class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("™ALPROJECT™ Hotmail Seller")
        self.setGeometry(100, 100, 1000, 600)
        self.setStyleSheet("background-color: #f0f4f8;")
        
        # Bersihkan format akun.txt saat startup
        success, error = clean_akun_txt()
        if not success:
            QMessageBox.warning(self, "Peringatan", f"Gagal membersihkan format akun.txt: {error}")

        layout = QVBoxLayout()
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)

        self.api_token = None
        self.hotmail007_client_key = None

        # Buat baris tombol dengan tata letak yang lebih baik
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        
        # Buat container frame untuk setiap tombol dengan border dan background
        # Container UnlimitMail
        unlimitmail_frame = QFrame()
        unlimitmail_frame.setStyleSheet("QFrame { background-color: #e8f5e9; border: 1px solid #a5d6a7; border-radius: 10px; }")
        unlimitmail_frame.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        unlimitmail_frame.setFixedHeight(70)
        
        unlimitmail_container = QVBoxLayout(unlimitmail_frame)
        unlimitmail_container.setContentsMargins(8, 8, 8, 8)
        unlimitmail_container.setSpacing(3)
        
        unlimitmail_label = QLabel("UNLIMITMAIL")
        unlimitmail_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        unlimitmail_label.setStyleSheet("font-weight: bold; color: #2e7d32; border: none;")
        unlimitmail_container.addWidget(unlimitmail_label)
        
        self.btn_beli = AnimatedButton("Beli")
        self.btn_beli.setStyleSheet("background-color: #81c784; color: #fff; font-weight: bold; border-radius: 6px; padding: 6px 0;")
        self.btn_beli.setFixedHeight(30)
        self.btn_beli.clicked.connect(self.beli_hotmail_dialog)
        unlimitmail_container.addWidget(self.btn_beli)
        
        btn_row.addWidget(unlimitmail_frame)
        
        # Container Hotmail007
        hotmail007_frame = QFrame()
        hotmail007_frame.setStyleSheet("QFrame { background-color: #e3f2fd; border: 1px solid #90caf9; border-radius: 10px; }")
        hotmail007_frame.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        hotmail007_frame.setFixedHeight(70)
        
        hotmail007_container = QVBoxLayout(hotmail007_frame)
        hotmail007_container.setContentsMargins(8, 8, 8, 8)
        hotmail007_container.setSpacing(3)
        
        hotmail007_label = QLabel("HOTMAIL007")
        hotmail007_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hotmail007_label.setStyleSheet("font-weight: bold; color: #1565c0; border: none;")
        hotmail007_container.addWidget(hotmail007_label)
        
        self.btn_beli_hotmail007 = AnimatedButton("Beli")
        self.btn_beli_hotmail007.setStyleSheet("background-color: #64b5f6; color: #fff; font-weight: bold; border-radius: 6px; padding: 6px 0;")
        self.btn_beli_hotmail007.setFixedHeight(30)
        self.btn_beli_hotmail007.clicked.connect(self.beli_hotmail007_dialog)
        hotmail007_container.addWidget(self.btn_beli_hotmail007)
        
        btn_row.addWidget(hotmail007_frame)
        
        # Buat container untuk tombol lainnya
        other_btns_frame = QFrame()
        other_btns_frame.setStyleSheet("QFrame { background-color: #f5f5f5; border: 1px solid #e0e0e0; border-radius: 10px; }")
        other_btns_layout = QHBoxLayout(other_btns_frame)
        other_btns_layout.setContentsMargins(8, 8, 8, 8)
        other_btns_layout.setSpacing(8)

        self.btn_refresh = AnimatedButton("Refresh")
        self.btn_refresh.setStyleSheet("background-color: #ffccbc; color: #bf360c; font-weight: bold; border-radius: 6px; padding: 6px 12px;")
        self.btn_refresh.clicked.connect(self.refresh_list)
        other_btns_layout.addWidget(self.btn_refresh)

        self.btn_copy_all = AnimatedButton("Copy All")
        self.btn_copy_all.setStyleSheet("background-color: #b3e5fc; color: #01579b; font-weight: bold; border-radius: 6px; padding: 6px 12px;")
        self.btn_copy_all.clicked.connect(self.copy_all_accounts)
        other_btns_layout.addWidget(self.btn_copy_all)

        self.btn_edit_akun = AnimatedButton("Edit akun.txt")
        self.btn_edit_akun.setStyleSheet("background-color: #dcedc8; color: #33691e; font-weight: bold; border-radius: 6px; padding: 6px 12px;")
        self.btn_edit_akun.clicked.connect(self.edit_akun_dialog)
        other_btns_layout.addWidget(self.btn_edit_akun)

        self.btn_hapus_semua = AnimatedButton("Hapus Semua Akun")
        self.btn_hapus_semua.setStyleSheet("background-color: #ffcdd2; color: #c62828; font-weight: bold; border-radius: 6px; padding: 6px 12px;")
        self.btn_hapus_semua.clicked.connect(self.hapus_semua_akun)
        other_btns_layout.addWidget(self.btn_hapus_semua)
        
        btn_row.addWidget(other_btns_frame, 2) # Memberikan proporsi lebih besar untuk tombol lain
        
        layout.addLayout(btn_row)

        # Header untuk kolom
        header_row = QHBoxLayout()
        
        # Spasi untuk nomor urut
        header_no = QLabel("No.")
        header_no.setStyleSheet("font-weight: bold; color: #444;")
        header_no.setFixedWidth(30)
        header_no.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header_row.addWidget(header_no)
        
        # Email header
        header_email = QLabel("Email")
        header_email.setStyleSheet("font-weight: bold; color: #444;")
        header_row.addWidget(header_email, 4)
        
        # Password header
        header_pass = QLabel("Password")
        header_pass.setStyleSheet("font-weight: bold; color: #444;")
        header_row.addWidget(header_pass, 3)
        
        # Spasi untuk tombol hapus
        header_action = QLabel("")
        header_action.setFixedWidth(30)
        header_row.addWidget(header_action)
        
        layout.addLayout(header_row)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("QScrollArea {border: 1px solid #ddd; border-radius: 8px;}")
        self.content_widget = QWidget()
        self.content_layout = QVBoxLayout()
        self.content_layout.setSpacing(6)
        self.content_layout.setContentsMargins(4, 4, 4, 4)
        self.content_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.content_widget.setLayout(self.content_layout)
        self.scroll.setWidget(self.content_widget)
        layout.addWidget(self.scroll)

        self.setLayout(layout)

        self.signals = SignalEmitter()
        self.signals.update_blocks.connect(self.update_blocks)
        self.signals.show_error.connect(self.show_error)

        self.tampilkan_email()

    def tampilkan_email(self):
        akun_list, err = load_accounts()
        if err:
            self.show_error(f"Gagal membaca file akun.txt: {err}")
            return
        if not akun_list:
            self.update_blocks([("Tidak ada email ditemukan", "", {})])
            return
        
        # Urutkan akun_list sesuai urutan baris di file (sudah urut dari load_accounts)
        blocks = []
        for account_tuple in akun_list:
            if len(account_tuple) >= 2:
                email = account_tuple[0]
                password = account_tuple[1]
                # Ambil data lengkap jika tersedia
                account_data = account_tuple[2] if len(account_tuple) > 2 else {}
                blocks.append((email, password, account_data))
        
        self.update_blocks(blocks)

    def refresh_list(self):
        self.tampilkan_email()

    def update_blocks(self, blocks):
        # Hapus widget lama
        for i in reversed(range(self.content_layout.count())):
            item = self.content_layout.itemAt(i)
            if item:
                widget = item.widget()
                if widget is not None:
                    widget.setParent(None)
        
        # Jika tidak ada email, tampilkan pesan saja
        if len(blocks) == 1 and blocks[0][0] == "Tidak ada email ditemukan":
            label = QLabel("Tidak ada email ditemukan")
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            font = QFont()
            font.setPointSize(11)
            font.setBold(True)
            label.setFont(font)
            self.content_layout.addWidget(label)
            return
        
        # Tambahkan blok baru
        for i, block_data in enumerate(blocks):
            # Handle berbagai format data
            if len(block_data) == 2:
                email, password = block_data
                account_data = {}
            elif len(block_data) >= 3:
                email, password, account_data = block_data[0], block_data[1], block_data[2]
                if not isinstance(account_data, dict):
                    account_data = {}
            else:
                continue
                
            block = EmailOtpBlock(email, password, self, i, account_data)
            self.content_layout.addWidget(block)

    def show_error(self, msg):
        QMessageBox.critical(self, "Error", msg)

    def set_api_token(self, token):
        self.api_token = token

    def set_hotmail007_client_key(self, client_key):
        self.hotmail007_client_key = client_key

    def beli_hotmail_dialog(self):
        dialog = BeliHotmailDialog(self, api_token=self.api_token)
        dialog.exec_()

    def beli_hotmail007_dialog(self):
        dialog = BeliHotmail007Dialog(self, client_key=self.hotmail007_client_key)
        dialog.exec_()

    def hapus_semua_akun(self):
        konfirmasi = QMessageBox.question(
            self,
            "Konfirmasi Hapus",
            "Anda yakin ingin menghapus SEMUA akun?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,

        )
        
        if konfirmasi == QMessageBox.Yes:
            try:
                # Tulis file kosong
                with open("akun.txt", "w") as f:
                    f.write("")
                
                # Refresh tampilan
                self.tampilkan_email()
                QMessageBox.information(self, "Berhasil", "Semua akun telah dihapus!")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Gagal menghapus semua akun: {e}")

    def copy_all_accounts(self):
        try:
            # Baca seluruh isi file akun.txt
            with open("akun.txt", "r") as f:
                content = f.read().strip()
            
            if content:
                # Copy ke clipboard
                clipboard = QApplication.clipboard()
                if clipboard:
                    clipboard.setText(content)
                    
                # Hitung jumlah akun
                lines = [line.strip() for line in content.split('\n') if line.strip() and not line.strip().startswith('#')]
                account_count = len(lines)
                
                # Tampilkan notifikasi sukses
                QMessageBox.information(
                    self, 
                    "Berhasil", 
                    f"Berhasil menyalin {account_count} akun ke clipboard!"
                )
            else:
                QMessageBox.warning(self, "Peringatan", "File akun.txt kosong atau tidak ada akun untuk disalin.")
                
        except FileNotFoundError:
            QMessageBox.warning(self, "Error", "File akun.txt tidak ditemukan.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal menyalin akun: {e}")

    def edit_akun_dialog(self):
        dialog = EditAkunDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            # Refresh tampilan setelah edit selesai
            self.refresh_list()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())
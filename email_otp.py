import base64
import imaplib
import email
import email.message
import re
import requests

def read_credentials(email_address=None, filename="akun.txt"):
    """Read credentials from file with format: email:password:refresh_token:client_id
    If email_address is provided, find credentials for that specific email.
    If email_address is None, use the first line (backward compatibility).
    """
    try:
        with open(filename, 'r', encoding='utf-8') as file:
            lines = file.readlines()
            
        if email_address is None:
            # Backward compatibility - use first line
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                parts = line.split(':')
                if len(parts) >= 4:
                    return {
                        'email': parts[0],
                        'password': parts[1], 
                        'refresh_token': parts[2],
                        'client_id': parts[3]
                    }
        else:
            # Find specific email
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
            
            print(f"❌ Email {email_address} tidak ditemukan dalam {filename}")
            return None
        
        print(f"Format file tidak valid. Dibutuhkan: email:password:refresh_token:client_id")
        return None
        
    except FileNotFoundError:
        print(f"File {filename} tidak ditemukan")
        return None
    except Exception as e:
        print(f"Error membaca file: {e}")
        return None

def get_available_emails(filename="akun.txt"):
    """Get list of all available email accounts from the credentials file."""
    try:
        with open(filename, 'r', encoding='utf-8') as file:
            lines = file.readlines()
            
        emails = []
        for line in lines:
            line = line.strip()
            if not line:  # Skip empty lines
                continue
                
            parts = line.split(':')
            if len(parts) >= 4:
                emails.append(parts[0].strip())
        
        return emails
        
    except FileNotFoundError:
        print(f"File {filename} tidak ditemukan")
        return []
    except Exception as e:
        print(f"Error membaca file: {e}")
        return []

def display_email_menu():
    """Display menu for email selection and return selected email."""
    emails = get_available_emails()
    
    if not emails:
        print("❌ Tidak ada email yang tersedia dalam akun.txt")
        return None
    
    if len(emails) == 1:
        print(f"✅ Menggunakan satu-satunya email yang tersedia: {emails[0]}")
        return emails[0]
    
    print("\n" + "="*50)
    print("📧 PILIH EMAIL ACCOUNT")
    print("="*50)
    
    for i, email in enumerate(emails, 1):
        print(f"{i}. {email}")
    
    print("0. Keluar")
    print("="*50)
    
    while True:
        try:
            choice = input("Pilih nomor email (1-{}): ".format(len(emails)))
            
            if choice == '0':
                print("👋 Program dihentikan.")
                return None
            
            choice_num = int(choice)
            if 1 <= choice_num <= len(emails):
                selected_email = emails[choice_num - 1]
                print(f"✅ Email terpilih: {selected_email}")
                return selected_email
            else:
                print(f"❌ Pilihan tidak valid. Masukkan angka 1-{len(emails)} atau 0 untuk keluar.")
                
        except ValueError:
            print("❌ Masukkan angka yang valid.")
        except KeyboardInterrupt:
            print("\n👋 Program dihentikan.")
            return None

def get_access_token(client_id, refresh_token):
    data = {
        'client_id': client_id,
        'grant_type': 'refresh_token',
        'refresh_token': refresh_token
    }
    ret = requests.post('https://login.live.com/oauth20_token.srf', data=data)
    print(ret.text)
    print(ret.json()['access_token'])
    return ret.json()['access_token']

def generate_auth_string(user, token):
    auth_string = f"user={user}\1auth=Bearer {token}\1\1"
    return auth_string

def connect_imap(email_user, access_token):
    try:
        mail = imaplib.IMAP4_SSL('outlook.office365.com')
        # Return bytes from the lambda function as expected by authenticate
        mail.authenticate('XOAUTH2', lambda x: generate_auth_string(email_user, access_token).encode('utf-8'))
        
        # Search in multiple folders
        folders_to_search = ["INBOX", "Junk", "Spam"]
        email_ids = []
        
        for folder in folders_to_search:
            try:
                mail.select(folder)
                status, messages = mail.search(None, '(FROM "tokopedia.com")')
                
                if status == 'OK' and messages[0]:
                    folder_email_ids = messages[0].split()
                    if folder_email_ids:
                        print(f"Ditemukan {len(folder_email_ids)} email dari Tokopedia di folder {folder}")
                        email_ids.extend(folder_email_ids)
                        # Keep the folder context for fetching
                        break
            except Exception as e:
                print(f"Tidak dapat mengakses folder {folder}: {e}")
                continue
        
        if not email_ids:
            print("Tidak ada email dari Tokopedia di INBOX, Junk, atau Spam")
            mail.logout()
            return None
            
        # Use the latest email
        latest_email_id = email_ids[-1]
        status, msg_data = mail.fetch(latest_email_id, '(RFC822)')
        
        if status != 'OK' or not msg_data or len(msg_data) == 0:
            print("Gagal mengambil email")
            mail.logout()
            return None
        
        # Ensure msg_data is a list and has the expected structure
        if not isinstance(msg_data, list) or len(msg_data) == 0:
            print("Format msg_data tidak valid")
            mail.logout()
            return None
            
        email_data = msg_data[0]
        if not isinstance(email_data, tuple) or len(email_data) < 2:
            print("Format email_data tidak valid")
            mail.logout()
            return None
            
        email_body = email_data[1]
        if not email_body or not isinstance(email_body, bytes):
            print("Email body kosong atau format tidak valid")
            mail.logout()
            return None
            
        msg = email.message_from_bytes(email_body)
        
        if msg.is_multipart():
            for part in msg.walk():
                if part.get_content_type() == "text/plain":
                    payload = part.get_payload(decode=True)
                    if payload:
                        if isinstance(payload, bytes):
                            body = payload.decode('utf-8', errors='ignore')
                        else:
                            body = str(payload)
                        otp = extract_otp(body)
                        if otp:
                            print(f"OTP ditemukan: {otp}")
                            mail.logout()
                            return otp
        else:
            payload = msg.get_payload(decode=True)
            if payload:
                if isinstance(payload, bytes):
                    body = payload.decode('utf-8', errors='ignore')
                else:
                    body = str(payload)
                otp = extract_otp(body)
                if otp:
                    print(f"OTP ditemukan: {otp}")
                    mail.logout()
                    return otp
        
        print("OTP tidak ditemukan dalam email")
        mail.logout()
        return None
        
    except Exception as e:
        print(f"Error connecting to IMAP: {e}")
        return None

def extract_otp(text):
    match = re.search(r'\b(\d{6})\b', text)
    if match:
        return match.group(1)
    return None

if __name__ == "__main__":
    print("🚀 EMAIL OTP READER")
    print("="*50)
    
    # Display menu to select email
    selected_email = display_email_menu()
    if not selected_email:
        exit(0)
    
    # Read credentials for selected email
    credentials = read_credentials(selected_email)
    if not credentials:
        print("❌ Gagal membaca kredensial untuk email terpilih")
        exit(1)
    
    client_id = credentials['client_id']
    email_user = credentials['email']
    refresh_token = credentials['refresh_token']
    
    print(f"\n📧 Menggunakan email: {email_user}")
    print(f"🔑 Client ID: {client_id}")
    print("🔄 Mendapatkan access token...")
    
    try:
        access_token = get_access_token(client_id, refresh_token)
        print("✅ Access token berhasil didapat")
        print("📬 Mencari OTP dari Tokopedia...")
        
        otp = connect_imap(email_user, access_token)
        if otp:
            print(f"\n🎉 OTP yang dapat digunakan: {otp}")
        else:
            print("\n❌ Tidak dapat menemukan OTP")
    except Exception as e:
        print(f"❌ Error: {e}") 
"""
Face Detection Based Authentication System v2
Main entry point with user-friendly menu

2-Factor Authentication System:
- Password verification
- Face recognition verification
- Deepfake detection
- Quality checks (blur, brightness)
"""

import os
import sys
from pathlib import Path


from register_v2 import register_user
from authenticate_v2 import authenticate_user
from user_database import get_database


def clear_screen():
    """Clear terminal screen"""
    os.system('cls' if os.name == 'nt' else 'clear')


def print_banner():
    """Print application banner"""
    banner = """
    ╔════════════════════════════════════════════════════════════════╗
    ║   FACE DETECTION AUTHENTICATION SYSTEM v2                     ║
    ║   Password + Face Verification (2FA)                          ║
    ║   Protected Against Deepfake Attacks                          ║
    ╚════════════════════════════════════════════════════════════════╝
    """
    print(banner)


def print_main_menu():
    """Print main menu options"""
    menu = """
    ┌─ MAIN MENU ─────────────────────────────────────────────────┐
    │                                                              │
    │  1. Register New Account (Username + Password + Face)      │
    │  2. Login (Password + Face Verification)                   │
    │  3. View Registered Users                                  │
    │  4. About This System                                      │
    │  5. Exit                                                   │
    │                                                              │
    └──────────────────────────────────────────────────────────────┘
    """
    print(menu)


def print_about():
    """Print information about the system"""
    about = """
    ╔════════════════════════════════════════════════════════════════╗
    ║           FACE DETECTION AUTHENTICATION SYSTEM v2              ║
    ║        2-Factor Authentication (Password + Face)              ║
    ╚════════════════════════════════════════════════════════════════╝
    
    PROJECT NAME:
    Face Detection Based Authentication to Protect Against Deepfake Attacks
    
    AUTHENTICATION METHOD:
    🔐 2-Factor Authentication (2FA)
    ├─ Factor 1: Password (hashed with SHA-256)
    └─ Factor 2: Face Recognition (with deepfake detection)
    
    FEATURES:
    ✓ Secure password hashing (SHA-256)
    ✓ Face recognition with 128-D encoding
    ✓ Multi-layer security checks
    ✓ Deepfake detection using ML model
    ✓ Face quality validation (blur + brightness)
    ✓ Local data storage (no cloud)
    ✓ User account management
    
    SECURITY LAYERS:
    
    REGISTRATION:
    1️⃣ Username + Password entry
    2️⃣ Password confirmation
    3️⃣ Face capture from webcam
    4️⃣ Face encoding extraction
    5️⃣ Secure storage in user database
    
    LOGIN:
    1️⃣ Username + Password verification
       ├─ Checks if user exists
       └─ Verifies password hash
    2️⃣ Face capture from webcam
    3️⃣ Face quality check
       ├─ Blur detection (Laplacian variance)
       └─ Brightness validation
    4️⃣ Face encoding comparison
       └─ 128-D face matching
    5️⃣ Deepfake detection
       └─ ML model verification
    
    DECISION LOGIC:
    ✅ Access GRANTED if:
       - Username exists
       - Password correct
       - Face quality good
       - Face matches registered face
       - Not detected as deepfake
       - All security checks pass
    
    ❌ Access DENIED if:
       - Username not found
       - Password incorrect
       - Face quality poor
       - Face doesn't match
       - Deepfake detected
       - Any security check fails
    
    TECHNOLOGIES:
    • OpenCV - Face detection, image processing
    • face_recognition - Face encoding (optional advanced mode)
    • scikit-learn - Deepfake detection ML model
    • SHA-256 - Password hashing
    • JSON - User database storage
    • NumPy - Array operations
    
    DATA STORAGE:
    
    User Database (JSON):
    └─ database/users.json
       ├─ Username
       ├─ Password hash
       ├─ Face encoding
       └─ Metadata
    
    System Directories:
    database/
    ├── users.json          # User credentials & encodings
    └── encodings/          # (Reserved for future use)
    
    models/
    ├── deepfake_model.joblib
    └── deepfake_model_threshold.txt
    
    WORKFLOW COMPARISON:
    
    OLD SYSTEM (Face only):
    Registration → Capture Face → Save Face
    Login → Capture Face → Compare → Access/Deny
    
    NEW SYSTEM v2 (Password + Face):
    Registration → Username/Password → Capture Face → Save All
    Login → Username/Password ✓ → Capture Face → Compare → Access/Deny
    
    ADVANTAGES:
    ✓ Two layers of security (username/password + face)
    ✓ Password can be reset/changed
    ✓ More resistant to spoofing attacks
    ✓ Traditional + biometric authentication
    ✓ Better accountability (username + face log)
    
    Press ENTER to return to main menu...
    """
    print(about)
    input()


def run_registration():
    """Run user registration flow"""
    clear_screen()
    print_banner()
    success = register_user()
    
    if success:
        input("\n✅ Press ENTER to return to main menu...")
    else:
        input("\n❌ Press ENTER to return to main menu...")
    
    return success


def run_authentication():
    """Run user authentication flow"""
    clear_screen()
    print_banner()
    
    success = authenticate_user()
    input("\nPress ENTER to return to main menu...")
    
    return success


def show_registered_users():
    """Display list of registered users"""
    clear_screen()
    print_banner()
    
    db = get_database()
    users = db.get_all_users()
    
    print("\n📋 REGISTERED USERS:")
    print("=" * 60)
    
    if not users:
        print("No users registered yet")
    else:
        for i, username in enumerate(users, 1):
            user_info = db.get_user_info(username)
            has_face = "✓" if user_info.get("face_encoding") else "✗"
            print(f"{i}. {username.ljust(20)} [Face: {has_face}]")
    
    print("=" * 60)
    input("\nPress ENTER to return to main menu...")


def validate_setup():
    """Validate that the system is properly set up"""
    issues = []
    
    # Check if model files exist
    if not Path("models/deepfake_model.joblib").exists():
        issues.append("⚠️ Deepfake model not found (models/deepfake_model.joblib)")
        issues.append("   Run: python train_model.py")
    
    # Check if dataset directories exist
    Path("dataset/users").mkdir(parents=True, exist_ok=True)
    Path("dataset/encodings").mkdir(parents=True, exist_ok=True)
    
    return issues


def main():
    """Main application loop"""
    while True:
        clear_screen()
        print_banner()
        
        # Validate setup
        issues = validate_setup()
        if issues:
            print("⚠️ SETUP WARNINGS:")
            for issue in issues:
                print(f"  {issue}")
            print()
        
        print_main_menu()
        
        choice = input("➤ Select option (1-5): ").strip()
        
        if choice == '1':
            run_registration()
        
        elif choice == '2':
            run_authentication()
        
        elif choice == '3':
            show_registered_users()
        
        elif choice == '4':
            clear_screen()
            print_about()
        
        elif choice == '5':
            clear_screen()
            print_banner()
            print("👋 Thank you for using Face Detection Authentication System v2!")
            print("Exiting...\n")
            sys.exit(0)
        
        else:
            print("❌ Invalid choice. Please select 1-5.")
            input("Press ENTER to continue...")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 Application interrupted by user. Exiting...")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ An unexpected error occurred: {e}")
        print("Please check your setup and try again.")
        sys.exit(1)

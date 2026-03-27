#!/usr/bin/env python
"""Quick demo of the menu system without requiring webcam"""

import sys
from pathlib import Path

def demo():
    print("\n" + "=" * 70)
    print("FACE DETECTION AUTHENTICATION SYSTEM - MENU DEMO")
    print("=" * 70)
    
    print("""
    ╔════════════════════════════════════════════════════════════════╗
    ║   FACE DETECTION BASED AUTHENTICATION SYSTEM                  ║
    ║   Protected Against Deepfake Attacks                          ║
    ╚════════════════════════════════════════════════════════════════╝
    """)
    
    print("\n    ┌─ MAIN MENU ─────────────────────────────────────────────────┐")
    print("    │                                                              │")
    print("    │  1. Register New User                                       │")
    print("    │  2. Login / Authenticate                                    │")
    print("    │  3. About This System                                       │")
    print("    │  4. Exit                                                    │")
    print("    │                                                              │")
    print("    └──────────────────────────────────────────────────────────────┘")
    
    print("\n" + "=" * 70)
    print("SYSTEM CAPABILITIES")
    print("=" * 70)
    
    print("\n📸 OPTION 1: REGISTER NEW USER")
    print("   Flow:")
    print("   ├─ Enter username")
    print("   ├─ Capture face from webcam (press SPACE)")
    print("   ├─ Extract face encoding")
    print("   └─ Save face image + encoding")
    print("\n   Output Files:")
    print("   ├─ dataset/users/username.jpg")
    print("   └─ dataset/encodings/username_encoding.pkl")
    
    print("\n🔐 OPTION 2: LOGIN / AUTHENTICATE")
    print("   Flow:")
    print("   ├─ Enter username")
    print("   ├─ Capture face from webcam (press SPACE)")
    print("   ├─ Quality Check (blur + brightness)")
    print("   ├─ Face Recognition (match with registered)")
    print("   ├─ Deepfake Detection (ML model)")
    print("   └─ Result: ACCESS GRANTED or ACCESS DENIED")
    
    print("\n   Security Checks:")
    print("   1️⃣  Quality: Laplacian blur ≥80, Brightness 45-210")
    print("   2️⃣  Recognition: Face encoding distance < 0.6")
    print("   3️⃣  Deepfake: Real probability ≥ 0.5")
    print("   4️⃣  Liveness: Face detected + quality OK")
    
    print("\n📚 OPTION 3: ABOUT THIS SYSTEM")
    print("   Displays detailed system information")
    
    print("\n" + "=" * 70)
    print("QUICK START COMMANDS")
    print("=" * 70)
    print(f"\n   cd \"{Path.cwd()}\"")
    print("   python main.py")
    print("\n" + "=" * 70)
    print("✅ System is ready to run!")
    print("=" * 70)

if __name__ == "__main__":
    demo()

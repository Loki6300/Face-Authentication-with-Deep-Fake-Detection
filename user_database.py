"""
User Database Manager
Handles user registration, password verification, and user data storage
Uses JSON for user credentials and face encodings
"""

import json
import hashlib
import os
from pathlib import Path
from typing import Dict, Optional, Tuple


class UserDatabase:
    """Manages user accounts with secure password hashing"""
    
    def __init__(self, db_file="database/users.json", encodings_dir="database/encodings"):
        """
        Initialize user database
        
        Args:
            db_file: Path to user database JSON file
            encodings_dir: Directory for storing face encodings
        """
        self.db_file = db_file
        self.encodings_dir = encodings_dir
        
        # Create directories
        Path(self.db_file).parent.mkdir(parents=True, exist_ok=True)
        Path(self.encodings_dir).mkdir(parents=True, exist_ok=True)
        
        # Initialize database if it doesn't exist
        if not os.path.exists(self.db_file):
            self._save_database({})
    
    def _hash_password(self, password: str) -> str:
        """
        Hash password using SHA-256
        
        Args:
            password: Plain text password
            
        Returns:
            Hashed password (hex string)
        """
        return hashlib.sha256(password.encode()).hexdigest()
    
    def _load_database(self) -> Dict:
        """
        Load user database from JSON file
        
        Returns:
            Dictionary of users or empty dict if file doesn't exist
        """
        try:
            if os.path.exists(self.db_file):
                with open(self.db_file, 'r') as f:
                    return json.load(f)
        except Exception as e:
            print(f"[WARN] Error loading database: {e}")
        
        return {}
    
    def _save_database(self, data: Dict) -> bool:
        """
        Save user database to JSON file
        
        Args:
            data: User data dictionary
            
        Returns:
            Boolean indicating success
        """
        try:
            with open(self.db_file, 'w') as f:
                json.dump(data, f, indent=4)
            return True
        except Exception as e:
            print(f"[ERROR] Error saving database: {e}")
            return False
    
    def user_exists(self, username: str) -> bool:
        """
        Check if user already exists
        
        Args:
            username: Username to check
            
        Returns:
            Boolean indicating if user exists
        """
        db = self._load_database()
        return username in db
    
    def register_user(self, username: str, password: str) -> Tuple[bool, str]:
        """
        Register a new user
        
        Args:
            username: Desired username
            password: Desired password
            
        Returns:
            Tuple of (success, message)
        """
        # Validate inputs
        if not username or not password:
            return False, "Username and password cannot be empty"
        
        if len(username) < 3:
            return False, "Username must be at least 3 characters"
        
        if len(password) < 8:
            return False, "Password must be at least 8 characters (e.g., Loki@248)."

        # 1st letter should be capital only (e.g., Loki@248)
        if not password[0].isupper():
            return False, "Password's 1st letter must be capital (e.g., Loki@248)."
        
        # Check if any other characters are uppercase
        if any(c.isupper() for c in password[1:]):
            return False, "Only the 1st letter should be capital (all other letters must be lowercase)."

        has_letter = any(c.isalpha() for c in password)
        has_digit = any(c.isdigit() for c in password)
        special_chars = set("@!#$%&*?")
        has_special = any(c in special_chars for c in password)

        if not (has_letter and has_digit and has_special):
            return False, "Use a strong password like Loki@248 (8+ chars, letter, number, symbol)."
        
        if not username.isalnum():
            return False, "Username must contain only letters and numbers"
        
        # Check if user already exists
        if self.user_exists(username):
            return False, f"User '{username}' already exists"
        
        # Hash password and save user
        db = self._load_database()
        hashed_pwd = self._hash_password(password)
        
        db[username] = {
            "password_hash": hashed_pwd,
            "face_encoding": None,
            "face_image": None,
            "created_at": str(Path(__file__).stat().st_mtime)
        }
        
        if self._save_database(db):
            print(f"[OK] User '{username}' registered successfully")
            return True, f"User '{username}' registered with password"
        else:
            return False, "Error saving user to database"
    
    def verify_password(self, username: str, password: str) -> Tuple[bool, str]:
        """
        Verify user password
        
        Args:
            username: Username
            password: Password to verify
            
        Returns:
            Tuple of (success, message)
        """
        if not self.user_exists(username):
            return False, f"User '{username}' not found"
        
        db = self._load_database()
        user_data = db[username]
        
        # Hash provided password and compare
        hashed_pwd = self._hash_password(password)
        
        if hashed_pwd == user_data["password_hash"]:
            return True, f"Password verified for user '{username}'"
        else:
            return False, "Incorrect password"
    
    def update_password(self, username: str, new_password: str) -> Tuple[bool, str]:
        """
        Update user password
        
        Args:
            username: Username of account to update
            new_password: New password (plain text)
            
        Returns:
            Tuple of (success: bool, message: str)
        """
        if not self.user_exists(username):
            return False, f"User '{username}' not found"
        
        db = self._load_database()
        
        # Hash and update password
        hashed_pwd = self._hash_password(new_password)
        db[username]["password_hash"] = hashed_pwd
        
        # Save updated database
        if self._save_database(db):
            return True, f"Password updated for user '{username}'"
        else:
            return False, "Failed to update password"
    
    def save_face_encoding(self, username: str, face_encoding) -> bool:
        """
        Save face encoding for user
        
        Args:
            username: Username
            face_encoding: Face encoding (can be dict or array)
            
        Returns:
            Boolean indicating success
        """
        if not self.user_exists(username):
            print(f"[ERROR] User '{username}' not found")
            return False
        
        try:
            db = self._load_database()
            
            # Convert numpy array to list if needed
            if hasattr(face_encoding, 'tolist'):
                face_encoding = face_encoding.tolist()
            
            db[username]["face_encoding"] = face_encoding
            
            if self._save_database(db):
                print(f"[OK] Face encoding saved for user '{username}'")
                return True
            return False
        
        except Exception as e:
            print(f"[ERROR] Error saving face encoding: {e}")
            return False
    
    def get_face_encoding(self, username: str):
        """
        Get face encoding for user
        
        Args:
            username: Username
            
        Returns:
            Face encoding or None if not found
        """
        if not self.user_exists(username):
            return None
        
        db = self._load_database()
        encoding = db[username].get("face_encoding")
        
        if encoding:
            # Convert list back to numpy array if needed
            try:
                import numpy as np
                return np.array(encoding)
            except Exception:
                return encoding
        
        return None
    
    def get_all_users(self) -> list:
        """
        Get list of all registered usernames
        
        Returns:
            List of usernames
        """
        db = self._load_database()
        return list(db.keys())
    
    def user_has_face(self, username: str) -> bool:
        """
        Check if user has registered face encoding
        
        Args:
            username: Username
            
        Returns:
            Boolean indicating if face is registered
        """
        if not self.user_exists(username):
            return False
        
        db = self._load_database()
        return db[username].get("face_encoding") is not None
    
    def delete_user(self, username: str) -> bool:
        """
        Delete a user account
        
        Args:
            username: Username to delete
            
        Returns:
            Boolean indicating success
        """
        if not self.user_exists(username):
            return False
        
        try:
            db = self._load_database()
            del db[username]
            return self._save_database(db)
        except Exception as e:
            print(f"[ERROR] Error deleting user: {e}")
            return False
    
    def get_user_info(self, username: str) -> Optional[Dict]:
        """
        Get user information
        
        Args:
            username: Username
            
        Returns:
            User data dictionary or None
        """
        if not self.user_exists(username):
            return None
        
        db = self._load_database()
        return db[username]


# Global database instance
_db = None

def get_database() -> UserDatabase:
    """Get or create global database instance"""
    global _db
    if _db is None:
        _db = UserDatabase()
    return _db

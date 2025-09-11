#!/usr/bin/env python3
"""
Setup script for Montreal Forced Aligner integration
"""

import subprocess
import sys
import os

def install_python_dependencies():
    """Install Python dependencies"""
    print("Installing Python dependencies...")
    try:
        subprocess.run([sys.executable, '-m', 'pip', 'install', '-r', 'requirements.txt'], check=True)
        print("Python dependencies installed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error installing Python dependencies: {e}")
        return False

def install_mfa():
    """Install Montreal Forced Aligner"""
    print("Installing Montreal Forced Aligner...")
    try:
        subprocess.run([sys.executable, '-m', 'pip', 'install', 'montreal-forced-aligner'], check=True)
        print("MFA installed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error installing MFA: {e}")
        return False

def download_english_model():
    """Download English acoustic model"""
    print("Downloading English acoustic model...")
    try:
        subprocess.run(['mfa', 'download', 'acoustic', 'english'], check=True)
        print("English model downloaded successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error downloading English model: {e}")
        return False

def main():
    """Main setup function"""
    print("Setting up Montreal Forced Aligner integration...")
    
    # Install Python dependencies
    if not install_python_dependencies():
        print("Failed to install Python dependencies")
        return False
    
    # Install MFA
    if not install_mfa():
        print("Failed to install MFA")
        return False
    
    # Download English model
    if not download_english_model():
        print("Failed to download English model")
        return False
    
    print("Setup completed successfully!")
    print("You can now run the voice simulator with MFA integration.")
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)







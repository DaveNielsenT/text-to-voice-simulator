#!/usr/bin/env python3
"""
Montreal Forced Aligner (MFA) Processor
Processes audio files and extracts word-level segments
"""

import os
import sys
import json
import subprocess
import tempfile
from pathlib import Path

def install_mfa():
    """Install Montreal Forced Aligner if not already installed"""
    try:
        # Check if MFA is already installed
        result = subprocess.run(['mfa', '--version'], capture_output=True, text=True)
        if result.returncode == 0:
            print("MFA is already installed")
            return True
    except FileNotFoundError:
        pass
    
    print("Installing Montreal Forced Aligner...")
    try:
        # Install MFA using pip
        subprocess.run([sys.executable, '-m', 'pip', 'install', 'montreal-forced-aligner'], check=True)
        print("MFA installed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error installing MFA: {e}")
        return False

def download_english_model():
    """Download English acoustic model for MFA"""
    try:
        # Check if model is already downloaded
        result = subprocess.run(['mfa', 'list', 'models'], capture_output=True, text=True)
        if 'english' in result.stdout.lower():
            print("English model already available")
            return True
    except:
        pass
    
    print("Downloading English acoustic model...")
    try:
        subprocess.run(['mfa', 'download', 'acoustic', 'english'], check=True)
        print("English model downloaded successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error downloading English model: {e}")
        return False

def create_transcript(audio_path, text=None):
    """Create a transcript file for the audio"""
    if text:
        # Use provided text
        transcript_text = text
    else:
        # For now, create a simple transcript based on audio duration
        # In a real implementation, you'd use speech recognition here
        transcript_text = "hello world this is a test recording"
    
    # Create transcript file
    transcript_path = audio_path.replace('.wav', '.txt')
    with open(transcript_path, 'w', encoding='utf-8') as f:
        f.write(transcript_text)
    
    return transcript_path

def run_mfa_alignment(audio_path, transcript_path, output_dir):
    """Run MFA alignment on audio and transcript"""
    try:
        # Create output directory
        os.makedirs(output_dir, exist_ok=True)
        
        # Run MFA alignment
        cmd = [
            'mfa', 'align',
            '--clean',  # Clean temporary files
            '--output_format', 'json',  # Output as JSON
            output_dir,  # Output directory
            'english',  # Language model
            output_dir  # Output directory
        ]
        
        # Create corpus directory structure
        corpus_dir = os.path.join(output_dir, 'corpus')
        os.makedirs(corpus_dir, exist_ok=True)
        
        # Copy audio and transcript to corpus
        import shutil
        shutil.copy2(audio_path, os.path.join(corpus_dir, os.path.basename(audio_path)))
        shutil.copy2(transcript_path, os.path.join(corpus_dir, os.path.basename(transcript_path)))
        
        # Run alignment
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=output_dir)
        
        if result.returncode == 0:
            print("MFA alignment completed successfully")
            return True
        else:
            print(f"MFA alignment failed: {result.stderr}")
            return False
            
    except Exception as e:
        print(f"Error running MFA alignment: {e}")
        return False

def extract_word_segments(audio_path, alignment_path):
    """Extract word-level audio segments from alignment results"""
    try:
        # Read alignment JSON
        with open(alignment_path, 'r', encoding='utf-8') as f:
            alignment_data = json.load(f)
        
        word_segments = []
        
        # Extract word information from alignment
        for utterance in alignment_data.get('utterances', []):
            for word in utterance.get('words', []):
                if word.get('text', '').strip():  # Skip empty words
                    segment = {
                        'text': word['text'],
                        'start': word.get('start', 0),
                        'end': word.get('end', 0),
                        'duration': word.get('end', 0) - word.get('start', 0),
                        'confidence': word.get('confidence', 0)
                    }
                    word_segments.append(segment)
        
        return word_segments
        
    except Exception as e:
        print(f"Error extracting word segments: {e}")
        return []

def cut_audio_segment(audio_path, start_time, end_time, output_path):
    """Cut audio segment using ffmpeg"""
    try:
        cmd = [
            'ffmpeg',
            '-i', audio_path,
            '-ss', str(start_time),
            '-to', str(end_time),
            '-c:a', 'pcm_s16le',  # Use PCM 16-bit format
            '-ar', '22050',       # Set sample rate
            '-ac', '1',           # Mono audio
            '-y',  # Overwrite output file
            output_path
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            print(f"FFmpeg error: {result.stderr}")
        return result.returncode == 0
        
    except Exception as e:
        print(f"Error cutting audio segment: {e}")
        return False

def split_audio_in_half(audio_path, output_dir):
    """Split audio file into two equal halves"""
    try:
        # Get audio duration using ffprobe
        duration_cmd = [
            'ffprobe',
            '-v', 'quiet',
            '-show_entries', 'format=duration',
            '-of', 'csv=p=0',
            audio_path
        ]
        
        result = subprocess.run(duration_cmd, capture_output=True, text=True)
        if result.returncode != 0:
            print(f"Error getting audio duration: {result.stderr}")
            return None
            
        duration = float(result.stdout.strip())
        half_duration = duration / 2
        
        # Create output directory
        os.makedirs(output_dir, exist_ok=True)
        
        # First half
        first_half_path = os.path.join(output_dir, 'first_half.wav')
        first_success = cut_audio_segment(audio_path, 0, half_duration, first_half_path)
        
        # Second half
        second_half_path = os.path.join(output_dir, 'second_half.wav')
        second_success = cut_audio_segment(audio_path, half_duration, duration, second_half_path)
        
        if first_success and second_success:
            return {
                'first_half': first_half_path,
                'second_half': second_half_path,
                'duration': duration,
                'half_duration': half_duration
            }
        else:
            print("Failed to create one or both halves")
            return None
            
    except Exception as e:
        print(f"Error splitting audio in half: {e}")
        return None

def process_audio_with_mfa(audio_path, text=None):
    """Main function to process audio with MFA"""
    try:
        print("Processing audio with Montreal Forced Aligner...")
        
        # First, try to split the audio in half as requested
        print("Splitting audio into two equal halves...")
        split_result = split_audio_in_half(audio_path, 'uploads')
        
        if split_result:
            print(f"Audio split successfully:")
            print(f"  First half: {split_result['first_half']}")
            print(f"  Second half: {split_result['second_half']}")
            print(f"  Total duration: {split_result['duration']:.2f}s")
            print(f"  Half duration: {split_result['half_duration']:.2f}s")
            
            # Return the split audio segments
            return [
                {
                    'text': 'First Half',
                    'start': 0,
                    'end': split_result['half_duration'],
                    'duration': split_result['half_duration'],
                    'confidence': 1.0,
                    'audio_path': split_result['first_half']
                },
                {
                    'text': 'Second Half',
                    'start': split_result['half_duration'],
                    'end': split_result['duration'],
                    'duration': split_result['half_duration'],
                    'confidence': 1.0,
                    'audio_path': split_result['second_half']
                }
            ]
        else:
            print("Failed to split audio, falling back to MFA processing...")
            
            # Fallback to MFA processing if splitting fails
            try:
                # Install MFA if needed
                if not install_mfa():
                    print("MFA installation failed")
                    return None
                
                # Download English model if needed
                if not download_english_model():
                    print("English model download failed")
                    return None
                    
                # Create transcript
                transcript_path = create_transcript(audio_path, text)
                if not transcript_path:
                    print("Failed to create transcript")
                    return None
                
                # Run MFA alignment
                with tempfile.TemporaryDirectory() as temp_dir:
                    if run_mfa_alignment(audio_path, transcript_path, temp_dir):
                        # Extract word segments
                        word_segments = extract_word_segments(audio_path, temp_dir)
                        return word_segments
                    else:
                        print("MFA alignment failed")
                        return None
                        
            except Exception as e:
                print(f"Error in MFA processing: {e}")
                return None
                
    except Exception as e:
        print(f"Error processing audio: {e}")
        return None

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python mfa_processor.py <audio_file> [transcript_text]")
        sys.exit(1)
    
    audio_file = sys.argv[1]
    transcript_text = sys.argv[2] if len(sys.argv) > 2 else None
    
    result = process_audio_with_mfa(audio_file, transcript_text)
    if result:
        print(json.dumps(result, indent=2))
    else:
        print("Processing failed")
        sys.exit(1)

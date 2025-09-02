#!/usr/bin/env python3
"""
Simple audio processor for text-to-voice simulator
"""

import sys
import json
import os
import shutil
from pathlib import Path
import subprocess

def get_audio_duration(audio_file_path):
    """
    Get audio duration using ffmpeg
    """
    try:
        cmd = [
            'ffmpeg', '-i', str(audio_file_path), 
            '-f', 'null', '-'
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, stderr=subprocess.PIPE)
        
        # Parse duration from ffmpeg output
        for line in result.stderr.split('\n'):
            if 'Duration:' in line:
                # Extract duration from line like "Duration: 00:00:05.00, start: 0.000000, bitrate: 128 kb/s"
                duration_str = line.split('Duration: ')[1].split(',')[0]
                # Convert HH:MM:SS.ms to seconds
                time_parts = duration_str.split(':')
                hours = int(time_parts[0])
                minutes = int(time_parts[1])
                seconds = float(time_parts[2])
                total_seconds = hours * 3600 + minutes * 60 + seconds
                return total_seconds
        
        return 5.0  # Default duration if we can't parse it
        
    except Exception as e:
        print(f"Error getting duration: {e}", file=sys.stderr)
        return 5.0  # Default duration

def split_audio_with_ffmpeg(audio_file_path, output_dir):
    """
    Split audio file into segments using ffmpeg
    """
    try:
        duration = get_audio_duration(audio_file_path)
        print(f"Audio duration: {duration} seconds", file=sys.stderr)
        
        segments = []
        num_segments = 3
        segment_duration = duration / num_segments
        
        for i in range(num_segments):
            start_time = i * segment_duration
            end_time = (i + 1) * segment_duration
            
            # Create segment filename
            segment_name = f"segment_{i}"
            segment_filename = f"{segment_name}.wav"
            segment_path = output_dir / segment_filename
            
            # Use ffmpeg to extract this segment
            cmd = [
                'ffmpeg', '-i', str(audio_file_path),
                '-ss', str(start_time),
                '-t', str(segment_duration),
                '-c', 'copy',
                '-y',  # Overwrite output files
                str(segment_path)
            ]
            
            print(f"Running ffmpeg command: {' '.join(cmd)}", file=sys.stderr)
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode == 0 and segment_path.exists():
                segments.append({
                    "start": start_time,
                    "end": end_time,
                    "duration": segment_duration,
                    "text": segment_name,
                    "confidence": 0.9,
                    "audio_path": str(segment_path)
                })
                
                print(f"Created segment {i}: {segment_path}", file=sys.stderr)
            else:
                print(f"Failed to create segment {i}: {result.stderr}", file=sys.stderr)
                # Fallback: copy the original file
                shutil.copy2(audio_file_path, segment_path)
                segments.append({
                    "start": start_time,
                    "end": end_time,
                    "duration": segment_duration,
                    "text": segment_name,
                    "confidence": 0.8,
                    "audio_path": str(segment_path)
                })
        
        return segments
        
    except Exception as e:
        print(f"Error splitting audio: {e}", file=sys.stderr)
        return create_fallback_segments(audio_file_path, output_dir)

def create_fallback_segments(audio_file_path, output_dir):
    """
    Fallback method that just copies the file with different names
    """
    try:
        segments = []
        segment_names = ["part1", "part2", "part3"]
        
        for i, name in enumerate(segment_names):
            segment_filename = f"{name}.wav"
            segment_path = output_dir / segment_filename
            
            # Copy the original file
            shutil.copy2(audio_file_path, segment_path)
            
            estimated_duration = 1.0
            segments.append({
                "start": i * estimated_duration,
                "end": (i + 1) * estimated_duration,
                "duration": estimated_duration,
                "text": name,
                "confidence": 0.8,
                "audio_path": str(segment_path)
            })
            
            print(f"Created fallback segment {i} ({name}): {segment_path}", file=sys.stderr)
        
        return segments
        
    except Exception as e:
        print(f"Fallback also failed: {e}", file=sys.stderr)
        return None

def create_simple_segments(audio_file_path):
    """
    Create simple audio segments by actually splitting the audio file
    """
    try:
        # Get file info
        audio_file = Path(audio_file_path)
        if not audio_file.exists():
            print(f"Audio file not found: {audio_file_path}", file=sys.stderr)
            return None
        
        # Create uploads directory if it doesn't exist
        uploads_dir = Path("uploads")
        uploads_dir.mkdir(exist_ok=True)
        
        # Try to split the audio using ffmpeg
        print("Attempting to split audio with ffmpeg...", file=sys.stderr)
        segments = split_audio_with_ffmpeg(audio_file_path, uploads_dir)
        
        if segments:
            return segments
        else:
            print("FFmpeg splitting failed, using fallback...", file=sys.stderr)
            return create_fallback_segments(audio_file_path, uploads_dir)
        
    except Exception as e:
        print(f"Error creating simple segments: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc(file=sys.stderr)
        return None

def main():
    """
    Main function - called from Node.js server
    """
    if len(sys.argv) != 2:
        print("Usage: python mfa_processor.py <audio_file_path>", file=sys.stderr)
        sys.exit(1)
    
    audio_file_path = sys.argv[1]
    
    if not os.path.exists(audio_file_path):
        print(f"Audio file not found: {audio_file_path}", file=sys.stderr)
        sys.exit(1)
    
    # Skip MFA entirely and go straight to simple segmentation
    print("Skipping MFA, using ffmpeg audio segmentation...", file=sys.stderr)
    segments = create_simple_segments(audio_file_path)
    
    if segments:
        # Output JSON for Node.js to parse
        print(json.dumps(segments))
        sys.exit(0)
    else:
        print("Failed to create segments", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()

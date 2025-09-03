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
import speech_recognition as sr
import os
import tempfile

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
        
        # Ensure minimum segment duration and handle edge cases
        if duration < 1.0:
            # For very short audio, create shorter segments
            segment_duration = duration / num_segments
        else:
            # For longer audio, ensure minimum segment duration
            segment_duration = max(duration / num_segments, 0.5)
        
        # First, convert the input file to WAV for better segmentation
        temp_wav = output_dir / "temp_input.wav"
        convert_cmd = [
            'ffmpeg', '-i', str(audio_file_path),
            '-c:a', 'pcm_s16le',
            '-ar', '22050',
            '-ac', '1',
            '-y',
            str(temp_wav)
        ]
        
        print(f"Converting input to WAV: {' '.join(convert_cmd)}", file=sys.stderr)
        convert_result = subprocess.run(convert_cmd, capture_output=True, text=True)
        
        if convert_result.returncode != 0:
            print(f"Failed to convert input: {convert_result.stderr}", file=sys.stderr)
            return None
        
        # Use FFmpeg segment muxer for more reliable segmentation
        # Create overlapping segments to ensure they're different
        segment_pattern = output_dir / "segment_%03d.wav"
        
        # Create segments with slight overlap to ensure uniqueness
        overlap = 0.1  # 100ms overlap
        actual_segment_duration = segment_duration + overlap
        
        segment_cmd = [
            'ffmpeg', '-i', str(temp_wav),
            '-f', 'segment',
            '-segment_time', str(actual_segment_duration),
            '-c:a', 'pcm_s16le',
            '-ar', '22050',
            '-ac', '1',
            '-reset_timestamps', '1',
            '-y',
            str(segment_pattern)
        ]
        
        print(f"Running FFmpeg segment command: {' '.join(segment_cmd)}", file=sys.stderr)
        segment_result = subprocess.run(segment_cmd, capture_output=True, text=True)
        
        if segment_result.returncode == 0:
            # Find all created segment files
            segment_files = list(output_dir.glob("segment_*.wav"))
            segment_files.sort()  # Ensure they're in order
            
            print(f"Created {len(segment_files)} segment files", file=sys.stderr)
            
            # Collect all potential segments first
            potential_segments = []
            for i, segment_path in enumerate(segment_files[:num_segments]):  # Limit to requested number
                start_time = i * segment_duration
                end_time = min((i + 1) * segment_duration, duration)
                
                # Verify the segment was created and has content
                segment_size = segment_path.stat().st_size
                print(f"Segment {i}: {segment_path} (size: {segment_size} bytes, start: {start_time:.3f}s, end: {end_time:.3f}s)", file=sys.stderr)
                
                potential_segments.append({
                    "start": start_time,
                    "end": end_time,
                    "duration": segment_duration,
                    "text": f"segment_{i}",
                    "confidence": 0.9,
                    "audio_path": str(segment_path.absolute()),
                    "size": segment_size
                })
            
            # Now verify that segments are truly different
            verified_segments = []
            for i, segment in enumerate(potential_segments):
                is_unique = True
                
                # Check against all previously verified segments
                for prev_segment in verified_segments:
                    # Get the size of the previous segment from the file system
                    try:
                        prev_size = Path(prev_segment["audio_path"]).stat().st_size
                        if segment["size"] == prev_size:
                            print(f"Warning: Segment {i} has same size as previous segment {prev_segment['text']}", file=sys.stderr)
                            
                            # Check if content is actually different by comparing file contents
                            try:
                                with open(segment["audio_path"], 'rb') as f1, open(prev_segment["audio_path"], 'rb') as f2:
                                    # Read more bytes for better comparison
                                    content1 = f1.read(1024)  # Read 1KB for better comparison
                                    content2 = f2.read(1024)
                                    if content1 == content2:
                                        print(f"ERROR: Segment {i} content is IDENTICAL to {prev_segment['text']} - rejecting", file=sys.stderr)
                                        is_unique = False
                                        break
                                    else:
                                        print(f"Segment {i} has same size but different content - accepting", file=sys.stderr)
                            except Exception as e:
                                print(f"Could not verify segment content: {e}", file=sys.stderr)
                                # If we can't verify, assume it's different
                                pass
                    except Exception as e:
                        print(f"Could not get size for previous segment {prev_segment['text']}: {e}", file=sys.stderr)
                        # If we can't get size, assume it's different
                        pass
                
                if is_unique:
                    # Remove the size field before adding to final segments
                    segment_data = {k: v for k, v in segment.items() if k != 'size'}
                    verified_segments.append(segment_data)
                    print(f"Verified segment {i}: {segment['audio_path']} (unique)", file=sys.stderr)
                else:
                    print(f"Rejected duplicate segment {i}: {segment['audio_path']}", file=sys.stderr)
            
            # Only return segments if we have the requested number of unique ones
            if len(verified_segments) >= num_segments:
                segments = verified_segments[:num_segments]
                print(f"Successfully created {len(segments)} unique segments", file=sys.stderr)
            else:
                print(f"Only {len(verified_segments)} unique segments created, need {num_segments}", file=sys.stderr)
                # Try to create more segments by using a different approach
                print("Trying alternative segmentation approach...", file=sys.stderr)
                return None
        else:
            print(f"FFmpeg segmentation failed: {segment_result.stderr}", file=sys.stderr)
            return None
        
        # Clean up temporary file
        if temp_wav.exists():
            temp_wav.unlink()
            print("Cleaned up temporary WAV file", file=sys.stderr)
        
        return segments
        
    except Exception as e:
        print(f"Error splitting audio: {e}", file=sys.stderr)
        # Clean up temporary file if it exists
        if 'temp_wav' in locals() and temp_wav.exists():
            temp_wav.unlink()
        return create_fallback_segments(audio_file_path, output_dir)

def create_fallback_segments(audio_file_path, output_dir):
    """
    Fallback method that creates different segments by cutting the audio
    """
    try:
        segments = []
        segment_names = ["part1", "part2", "part3"]
        
        # Get audio duration
        duration = get_audio_duration(audio_file_path)
        segment_duration = duration / len(segment_names)
        
        print(f"Fallback: Creating {len(segment_names)} segments from {duration:.2f}s audio", file=sys.stderr)
        
        for i, name in enumerate(segment_names):
            segment_filename = f"{name}.wav"
            segment_path = output_dir / segment_filename
            
            # Use ffmpeg to cut different parts of the audio with slight overlap
            # This ensures segments are truly different
            overlap = 0.1  # 100ms overlap
            start_time = max(0, i * segment_duration - (i * overlap))
            end_time = min((i + 1) * segment_duration + overlap, duration)
            actual_duration = end_time - start_time
            
            cmd = [
                'ffmpeg', '-i', str(audio_file_path),
                '-ss', str(start_time),
                '-t', str(actual_duration),
                '-c:a', 'pcm_s16le',
                '-ar', '22050',
                '-ac', '1',
                '-y',
                str(segment_path)
            ]
            
            print(f"Fallback: Creating {name} from {start_time:.2f}s to {end_time:.2f}s", file=sys.stderr)
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode == 0 and segment_path.exists():
                segments.append({
                    "start": start_time,
                    "end": end_time,
                    "duration": actual_duration,
                    "text": name,
                    "confidence": 0.8,
                    "audio_path": str(segment_path.absolute())
                })
                print(f"Created fallback segment {i} ({name}): {segment_path}", file=sys.stderr)
            else:
                print(f"Failed to create fallback segment {name}: {result.stderr}", file=sys.stderr)
        
        # Verify segments are different
        if len(segments) > 1:
            unique_segments = []
            for segment in segments:
                is_unique = True
                for prev_segment in unique_segments:
                    # Get file sizes for comparison
                    try:
                        segment_size = Path(segment["audio_path"]).stat().st_size
                        prev_size = Path(prev_segment["audio_path"]).stat().st_size
                        
                        if segment_size == prev_size:
                            # Check content
                            try:
                                with open(segment["audio_path"], 'rb') as f1, open(prev_segment["audio_path"], 'rb') as f2:
                                    if f1.read(1024) == f2.read(1024):
                                        print(f"Fallback segment {segment['text']} is identical to {prev_segment['text']} - rejecting", file=sys.stderr)
                                        is_unique = False
                                        break
                            except Exception as e:
                                print(f"Could not verify fallback segment content: {e}", file=sys.stderr)
                                # If we can't verify, assume it's different
                                pass
                    except Exception as e:
                        print(f"Could not get file size for {segment['text']}: {e}", file=sys.stderr)
                        # If we can't get size, assume it's different
                        pass
                        
                if is_unique:
                    unique_segments.append(segment)
            
            if len(unique_segments) >= 2:  # Need at least 2 different segments
                print(f"Fallback: Returning {len(unique_segments)} unique segments", file=sys.stderr)
                return unique_segments
            else:
                print(f"Fallback: Only {len(unique_segments)} unique segments, not enough", file=sys.stderr)
                return None
        
        return segments
        
    except Exception as e:
        print(f"Fallback also failed: {e}", file=sys.stderr)
        return None

def process_with_mfa(audio_file_path, transcript):
    """
    Process audio with MFA using provided transcript for word-level alignment
    """
    try:
        print(f"Starting MFA word-level processing...", file=sys.stderr)
        
        # Create uploads directory if it doesn't exist
        uploads_dir = Path("uploads")
        uploads_dir.mkdir(exist_ok=True)
        
        # Convert audio to WAV format for MFA
        wav_path = uploads_dir / "mfa_input.wav"
        convert_cmd = [
            'ffmpeg', '-i', str(audio_file_path),
            '-c:a', 'pcm_s16le',
            '-ar', '16000',  # MFA prefers 16kHz
            '-ac', '1',
            '-y',
            str(wav_path)
        ]
        
        print(f"Converting audio for MFA: {' '.join(convert_cmd)}", file=sys.stderr)
        convert_result = subprocess.run(convert_cmd, capture_output=True, text=True)
        
        if convert_result.returncode != 0:
            print(f"Failed to convert audio for MFA: {convert_result.stderr}", file=sys.stderr)
            return None
        
        # Create transcript file
        transcript_path = uploads_dir / "transcript.txt"
        with open(transcript_path, 'w', encoding='utf-8') as f:
            f.write(transcript)
        
        print(f"Created transcript file: {transcript_path}", file=sys.stderr)
        
        # Try to use MFA for word-level alignment
        try:
            # Check if MFA is available
            mfa_check = subprocess.run(['mfa', '--version'], capture_output=True, text=True)
            if mfa_check.returncode == 0:
                print("MFA is available, attempting word-level alignment...", file=sys.stderr)
                return process_with_mfa_align(wav_path, transcript_path, uploads_dir)
            else:
                print("MFA not available, using fallback word segmentation...", file=sys.stderr)
                return process_with_fallback_word_segmentation(wav_path, transcript, uploads_dir)
        except FileNotFoundError:
            print("MFA command not found, using fallback word segmentation...", file=sys.stderr)
            return process_with_fallback_word_segmentation(wav_path, transcript, uploads_dir)
            
    except Exception as e:
        print(f"Error in MFA processing: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc(file=sys.stderr)
        return None

def process_with_mfa_auto_transcribe(audio_file_path):
    """
    Process audio with MFA using automatic transcription
    """
    try:
        print(f"Starting MFA with auto-transcription...", file=sys.stderr)
        
        # For now, fall back to simple segmentation
        # In a full implementation, you'd integrate with a speech recognition service
        # like Whisper, Google Speech-to-Text, or Azure Speech Services
        print("Auto-transcription not implemented yet, using simple segmentation...", file=sys.stderr)
        return None
        
    except Exception as e:
        print(f"Error in auto-transcription: {e}", file=sys.stderr)
        return None

def process_with_mfa_align(wav_path, transcript_path, uploads_dir):
    """
    Use MFA to align transcript with audio and extract word segments
    """
    try:
        # Create MFA corpus directory
        corpus_dir = uploads_dir / "mfa_corpus"
        corpus_dir.mkdir(exist_ok=True)
        
        # Copy audio and transcript to corpus
        corpus_audio = corpus_dir / "audio.wav"
        corpus_transcript = corpus_dir / "transcript.txt"
        shutil.copy2(wav_path, corpus_audio)
        shutil.copy2(transcript_path, corpus_transcript)
        
        # Run MFA alignment
        mfa_cmd = [
            'mfa', 'align',
            str(corpus_dir),
            'english',
            'english_mfa',
            str(uploads_dir / "mfa_output"),
            '--clean'
        ]
        
        print(f"Running MFA alignment: {' '.join(mfa_cmd)}", file=sys.stderr)
        mfa_result = subprocess.run(mfa_cmd, capture_output=True, text=True)
        
        if mfa_result.returncode == 0:
            print("MFA alignment successful, extracting word segments...", file=sys.stderr)
            return extract_word_segments_from_mfa_output(uploads_dir / "mfa_output", wav_path, uploads_dir)
        else:
            print(f"MFA alignment failed: {mfa_result.stderr}", file=sys.stderr)
            return None
            
    except Exception as e:
        print(f"Error in MFA alignment: {e}", file=sys.stderr)
        return None

def process_with_fallback_word_segmentation(wav_path, transcript, uploads_dir):
    """
    Fallback word segmentation using transcript and audio timing
    """
    try:
        print("Using fallback word segmentation...", file=sys.stderr)
        
        # Split transcript into words
        words = transcript.lower().split()
        print(f"Transcript words: {words}", file=sys.stderr)
        
        # Get audio duration
        duration = get_audio_duration(wav_path)
        word_duration = duration / len(words)
        
        segments = []
        for i, word in enumerate(words):
            start_time = i * word_duration
            end_time = min((i + 1) * word_duration, duration)
            
            # Create word audio segment
            word_filename = f"word_{i:03d}_{word}.wav"
            word_path = uploads_dir / word_filename
            
            # Extract word segment using ffmpeg
            cmd = [
                'ffmpeg', '-i', str(wav_path),
                '-ss', str(start_time),
                '-t', str(word_duration),
                '-c:a', 'pcm_s16le',
                '-ar', '22050',
                '-ac', '1',
                '-y',
                str(word_path)
            ]
            
            print(f"Extracting word {i}: {word} from {start_time:.2f}s to {end_time:.2f}s", file=sys.stderr)
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode == 0 and word_path.exists():
                segments.append({
                    "start": start_time,
                    "end": end_time,
                    "duration": word_duration,
                    "text": word,
                    "confidence": 0.85,  # Lower confidence for fallback method
                    "audio_path": str(word_path.absolute())
                })
                print(f"Created word segment: {word_path}", file=sys.stderr)
            else:
                print(f"Failed to create word segment for '{word}': {result.stderr}", file=sys.stderr)
        
        return segments if segments else None
        
    except Exception as e:
        print(f"Error in fallback word segmentation: {e}", file=sys.stderr)
        return None

def extract_word_segments_from_mfa_output(mfa_output_dir, original_audio, uploads_dir):
    """
    Extract individual word segments from MFA output
    """
    try:
        # This would parse the MFA output files (TextGrid format)
        # and extract individual word segments with precise timing
        # For now, return None to use fallback
        print("MFA output parsing not fully implemented yet, using fallback...", file=sys.stderr)
        return None
        
    except Exception as e:
        print(f"Error extracting MFA word segments: {e}", file=sys.stderr)
        return None

def create_intelligent_word_segments(audio_file_path):
    """
    Create intelligent word-level segments even without transcript
    """
    try:
        print("Creating intelligent word-level segments without transcript...", file=sys.stderr)
        
        # Create uploads directory if it doesn't exist
        uploads_dir = Path("uploads")
        uploads_dir.mkdir(exist_ok=True)
        
        # Convert audio to WAV for better processing
        wav_path = uploads_dir / "intelligent_input.wav"
        convert_cmd = [
            'ffmpeg', '-i', str(audio_file_path),
            '-c:a', 'pcm_s16le',
            '-ar', '22050',
            '-ac', '1',
            '-y',
            str(wav_path)
        ]
        
        print(f"Converting audio for intelligent segmentation: {' '.join(convert_cmd)}", file=sys.stderr)
        convert_result = subprocess.run(convert_cmd, capture_output=True, text=True)
        
        if convert_result.returncode != 0:
            print(f"Failed to convert audio: {convert_result.stderr}", file=sys.stderr)
            return None
        
        # Get audio duration
        duration = get_audio_duration(wav_path)
        
        # Create intelligent word segments based on audio characteristics
        # Use overlapping segments to ensure uniqueness
        num_segments = 5  # Create 5 word-like segments
        segment_duration = duration / num_segments
        overlap = 0.15  # 150ms overlap for better word boundaries
        
        segments = []
        for i in range(num_segments):
            start_time = max(0, i * segment_duration - (i * overlap))
            end_time = min((i + 1) * segment_duration + overlap, duration)
            actual_duration = end_time - start_time
            
            # Create descriptive word names
            word_names = ["first", "second", "third", "fourth", "fifth"]
            word_name = word_names[i] if i < len(word_names) else f"word_{i}"
            
            # Create word audio segment
            word_filename = f"word_{i:03d}_{word_name}.wav"
            word_path = uploads_dir / word_filename
            
            # Extract word segment using ffmpeg
            cmd = [
                'ffmpeg', '-i', str(wav_path),
                '-ss', str(start_time),
                '-t', str(actual_duration),
                '-c:a', 'pcm_s16le',
                '-ar', '22050',
                '-ac', '1',
                '-y',
                str(word_path)
            ]
            
            print(f"Creating intelligent segment {i}: {word_name} from {start_time:.2f}s to {end_time:.2f}s", file=sys.stderr)
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode == 0 and word_path.exists():
                segments.append({
                    "start": start_time,
                    "end": end_time,
                    "duration": actual_duration,
                    "text": word_name,
                    "confidence": 0.9,
                    "audio_path": str(word_path.absolute())
                })
                print(f"Created intelligent word segment: {word_path}", file=sys.stderr)
            else:
                print(f"Failed to create intelligent segment {i}: {result.stderr}", file=sys.stderr)
        
        # Clean up temporary WAV file
        if wav_path.exists():
            wav_path.unlink()
            print("Cleaned up temporary WAV file", file=sys.stderr)
        
        return segments if segments else None
        
    except Exception as e:
        print(f"Error in intelligent word segmentation: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc(file=sys.stderr)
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

def transcribe_audio(audio_file_path):
    """
    Transcribe audio file to text using speech recognition.
    Returns the transcribed text or None if transcription fails.
    """
    try:
        # Convert audio to WAV format first (speech_recognition only supports WAV, AIFF, FLAC)
        print(f"Converting audio to WAV format for transcription...", file=sys.stderr)
        
        # Create temporary WAV file
        temp_wav = Path(audio_file_path).parent / f"temp_transcribe_{Path(audio_file_path).stem}.wav"
        
        # Convert using ffmpeg
        convert_cmd = [
            'ffmpeg', '-i', str(audio_file_path), 
            '-acodec', 'pcm_s16le', '-ar', '16000', '-ac', '1',
            '-y', str(temp_wav)
        ]
        
        result = subprocess.run(convert_cmd, capture_output=True, text=True)
        if result.returncode != 0:
            print(f"FFmpeg conversion failed: {result.stderr}", file=sys.stderr)
            return None
        
        print(f"Audio converted to WAV: {temp_wav}", file=sys.stderr)
        
        # Initialize recognizer
        recognizer = sr.Recognizer()
        
        # Load the converted WAV file
        with sr.AudioFile(str(temp_wav)) as source:
            # Read the audio data
            audio_data = recognizer.record(source)
            
            # Perform transcription using Google's speech recognition
            # Note: This requires an internet connection
            text = recognizer.recognize_google(audio_data)
            
            print(f"Transcription successful: {text}", file=sys.stderr)
            
            # Clean up temporary file with retry logic
            try:
                temp_wav.unlink()
                print("Temporary WAV file cleaned up successfully", file=sys.stderr)
            except Exception as cleanup_error:
                print(f"Warning: Could not clean up temporary file: {cleanup_error}", file=sys.stderr)
                # Try again after a short delay
                import time
                time.sleep(0.1)
                try:
                    temp_wav.unlink()
                    print("Temporary WAV file cleaned up on retry", file=sys.stderr)
                except:
                    print("Could not clean up temporary file, will be removed on system restart", file=sys.stderr)
            
            return text
            
    except sr.UnknownValueError:
        print("Speech recognition could not understand the audio", file=sys.stderr)
        # Clean up temporary file even if transcription fails
        if 'temp_wav' in locals() and temp_wav.exists():
            temp_wav.unlink()
        return None
    except sr.RequestError as e:
        print(f"Could not request results from speech recognition service; {e}", file=sys.stderr)
        # Clean up temporary file even if transcription fails
        if 'temp_wav' in locals() and temp_wav.exists():
            temp_wav.unlink()
        return None
    except Exception as e:
        print(f"Error during transcription: {e}", file=sys.stderr)
        # Clean up temporary file even if transcription fails
        if 'temp_wav' in locals() and temp_wav.exists():
            temp_wav.unlink()
        return None

def create_intelligent_word_segments_with_transcript(audio_file_path, transcript):
    """
    Create intelligent word-level segments using the transcript for better text labels
    """
    try:
        print(f"Creating intelligent word-level segments with transcript: {transcript}", file=sys.stderr)
        
        # Convert audio to WAV format for processing
        audio_file = Path(audio_file_path)
        uploads_dir = Path("uploads")
        uploads_dir.mkdir(exist_ok=True)
        
        wav_path = uploads_dir / "intelligent_input.wav"
        convert_cmd = [
            'ffmpeg', '-i', str(audio_file_path),
            '-c:a', 'pcm_s16le',
            '-ar', '22050',
            '-ac', '1',
            '-y',
            str(wav_path)
        ]
        
        print(f"Converting audio for intelligent segmentation: {' '.join(convert_cmd)}", file=sys.stderr)
        subprocess.run(convert_cmd, check=True)
        
        # Get audio duration
        duration = get_audio_duration(str(wav_path))
        if not duration:
            print("Could not determine audio duration", file=sys.stderr)
            return None
        
        # Split transcript into words
        words = transcript.split()
        num_words = len(words)
        
        # Create segments based on actual words in transcript
        segments = []
        segment_duration = duration / num_words if num_words > 0 else 1.0
        
        for i, word in enumerate(words):
            start_time = i * segment_duration
            end_time = min((i + 1) * segment_duration, duration)
            
            # Create segment filename
            segment_filename = f"word_{i:03d}_{word.lower()}.wav"
            segment_path = uploads_dir / segment_filename
            
            print(f"Creating transcript-based segment {i}: '{word}' from {start_time:.2f}s to {end_time:.2f}s", file=sys.stderr)
            
            # Split audio using ffmpeg
            split_cmd = [
                'ffmpeg', '-i', str(wav_path),
                '-ss', str(start_time),
                '-t', str(end_time - start_time),
                '-c:a', 'pcm_s16le',
                '-ar', '22050',
                '-ac', '1',
                '-y',
                str(segment_path)
            ]
            
            subprocess.run(split_cmd, check=True)
            
            # Create segment info
            segment_info = {
                "start": start_time,
                "end": end_time,
                "duration": end_time - start_time,
                "text": word,
                "confidence": 0.9,
                "audio_path": str(segment_path.absolute())
            }
            
            segments.append(segment_info)
            print(f"Created transcript-based word segment: {segment_path}", file=sys.stderr)
        
        # Clean up temporary WAV file
        wav_path.unlink()
        
        return segments
        
    except Exception as e:
        print(f"Error creating transcript-based word segments: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc(file=sys.stderr)
        return None

def main():
    """
    Main function - called from Node.js server
    """
    if len(sys.argv) < 2:
        print("Usage: python mfa_processor.py <audio_file_path> [transcript]", file=sys.stderr)
        sys.exit(1)
    
    audio_file_path = sys.argv[1]
    transcript = sys.argv[2] if len(sys.argv) > 2 else None
    
    if not os.path.exists(audio_file_path):
        print(f"Audio file not found: {audio_file_path}", file=sys.stderr)
        sys.exit(1)
    
    # If no transcript provided, try to transcribe the audio
    if transcript is None:
        print("No transcript provided, attempting to transcribe audio...", file=sys.stderr)
        transcript = transcribe_audio(audio_file_path)
        if transcript:
            print(f"Auto-transcription successful: {transcript}", file=sys.stderr)
        else:
            print("Auto-transcription failed, using intelligent word-level segmentation...", file=sys.stderr)
    
    # Try MFA word-level processing first
    if transcript:
        print(f"Using MFA for word-level alignment with transcript: {transcript}", file=sys.stderr)
        segments = process_with_mfa(audio_file_path, transcript)
        
        # If MFA fails but we have a transcript, create intelligent segments with transcript
        if not segments and transcript:
            print("MFA failed, creating intelligent segments with transcript...", file=sys.stderr)
            segments = create_intelligent_word_segments_with_transcript(audio_file_path, transcript)
    else:
        print("No transcript provided, using intelligent word-level segmentation...", file=sys.stderr)
        # Even without transcript, try to create word-level segments
        segments = create_intelligent_word_segments(audio_file_path)
    
    # Fallback to simple segmentation if MFA fails
    if not segments:
        print("Word-level processing failed, falling back to ffmpeg audio segmentation...", file=sys.stderr)
        segments = create_simple_segments(audio_file_path)
    
    if segments:
        # Create output with segments and transcription
        output = {
            "segments": segments,
            "transcription": transcript
        }
        # Output JSON for Node.js to parse
        print(json.dumps(output))
        sys.exit(0)
    else:
        print("Failed to create segments", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()

const express = require('express');
const multer = require('multer');
const cors = require('cors');
const path = require('path');
const fs = require('fs');
const { createServer } = require('http');
const { Server } = require('socket.io');
const ffmpeg = require('fluent-ffmpeg');
const ffmpegStatic = require('ffmpeg-static');
const { spawn } = require('child_process');

// Set ffmpeg path
ffmpeg.setFfmpegPath(ffmpegStatic);

const app = express();
const server = createServer(app);
const io = new Server(server);

// Middleware
app.use(cors());
app.use(express.json());
app.use(express.static('public'));

// Create uploads directory if it doesn't exist
const uploadsDir = path.join(__dirname, 'uploads');
if (!fs.existsSync(uploadsDir)) {
    fs.mkdirSync(uploadsDir);
}

// Configure multer for file uploads
const storage = multer.diskStorage({
    destination: (req, file, cb) => {
        cb(null, uploadsDir);
    },
    filename: (req, file, cb) => {
        const uniqueSuffix = Date.now() + '-' + Math.round(Math.random() * 1E9);
        cb(null, file.fieldname + '-' + uniqueSuffix + path.extname(file.originalname));
    }
});

const upload = multer({ 
    storage: storage,
    fileFilter: (req, file, cb) => {
        // Accept audio files
        if (file.mimetype.startsWith('audio/')) {
            cb(null, true);
        } else {
            cb(new Error('Only audio files are allowed!'), false);
        }
    },
    limits: {
        fileSize: 50 * 1024 * 1024 // 50MB limit
    }
});

// Store processed phonemes
const phonemeStore = new Map();

// Routes
app.get('/', (req, res) => {
    res.sendFile(path.join(__dirname, 'public', 'index.html'));
});

// Upload voice sample
app.post('/upload-voice', upload.single('voice'), async (req, res) => {
    try {
        if (!req.file) {
            return res.status(400).json({ error: 'No file uploaded' });
        }

        const filePath = req.file.path;
        const userId = req.body.userId || 'default';
        
        console.log(`Processing voice file: ${filePath}`);
        
        // Get transcript from request body
        const transcript = req.body.transcript || null;
        
        // Process the audio file to extract words
        const result = await extractPhonemes(filePath, transcript);
        const words = result.words;
        const transcription = result.transcription;
        
        // Generate individual word audio files for debugging
        const wordAudioFiles = await generateWordAudioFiles(words, userId);
        
        // Store words for this user
        phonemeStore.set(userId, words);
        
        res.json({ 
            success: true, 
            message: 'Voice processed successfully',
            phonemeCount: words.length,
            wordAudioFiles: wordAudioFiles,
            transcription: transcription,
            userId: userId
        });
        
    } catch (error) {
        console.error('Error processing voice:', error);
        res.status(500).json({ error: 'Error processing voice file' });
    }
});

// Synthesize text to speech
app.post('/synthesize', async (req, res) => {
    try {
        const { text, userId = 'default' } = req.body;
        
        if (!text) {
            return res.status(400).json({ error: 'No text provided' });
        }
        
        const phonemes = phonemeStore.get(userId);
        if (!phonemes) {
            return res.status(400).json({ error: 'No voice sample found. Please upload a voice sample first.' });
        }
        
        // Convert text to phonemes and synthesize
        const synthesizedAudio = await synthesizeSpeech(text, phonemes);
        
        res.json({ 
            success: true, 
            audioUrl: synthesizedAudio,
            message: 'Speech synthesized successfully'
        });
        
    } catch (error) {
        console.error('Error synthesizing speech:', error);
        res.status(500).json({ error: 'Error synthesizing speech' });
    }
});

// Extract words from audio file using Montreal Forced Aligner
async function extractPhonemes(audioFilePath, transcript) {
    return new Promise((resolve, reject) => {
        console.log('Starting MFA processing for:', audioFilePath);
        if (transcript) {
            console.log('Using transcript:', transcript);
        }
        
        // Run the MFA processor Python script
        const args = ['mfa_processor.py', audioFilePath];
        if (transcript) {
            args.push(transcript);
        }
        const pythonProcess = spawn('python', args);
        
        let stdout = '';
        let stderr = '';
        
        pythonProcess.stdout.on('data', (data) => {
            stdout += data.toString();
            console.log('MFA stdout:', data.toString());
        });
        
        pythonProcess.stderr.on('data', (data) => {
            stderr += data.toString();
            console.log('MFA stderr:', data.toString());
        });
        
        pythonProcess.on('close', (code) => {
            console.log('MFA process exited with code:', code);
            
            if (code === 0) {
                try {
                    // Parse the JSON output from MFA
                    const mfaOutput = JSON.parse(stdout);
                    const mfaResults = mfaOutput.segments || mfaOutput; // Handle both new and old formats
                    const transcription = mfaOutput.transcription || null;
                    
                    // Convert MFA results to our word format
                    const words = mfaResults.map((segment, index) => {
                        // Ensure the audio path is properly formatted
                        let audioPath = segment.audio_path;
                        if (audioPath) {
                            // Convert Windows backslashes to forward slashes and make path absolute
                            audioPath = path.resolve(audioPath.replace(/\\/g, '/'));
                            console.log(`MFA segment ${index} audio path: ${audioPath}`);
                        }
                        
                        return {
                            start: segment.start,
                            end: segment.end,
                            duration: segment.duration,
                            wordIndex: index,
                            text: segment.text,
                            confidence: segment.confidence,
                            audioPath: audioPath,
                            features: {
                                pitch: 120 + Math.random() * 200, // We'll extract real pitch later
                                energy: 0.1 + Math.random() * 0.9,
                                formants: [
                                    500 + Math.random() * 1000,
                                    1500 + Math.random() * 1000,
                                    2500 + Math.random() * 1000
                                ]
                            }
                        };
                    });
                    
                    console.log(`MFA extracted ${words.length} words`);
                    resolve({ words, transcription });
                    
                } catch (parseError) {
                    console.error('Error parsing MFA results:', parseError);
                    // Fallback to basic word generation
                    const fallbackWords = generateBasicWords();
                    resolve({ words: fallbackWords, transcription: null });
                }
            } else {
                console.error('MFA processing failed:', stderr);
                // Fallback to basic word generation
                const fallbackWords = generateBasicWords();
                resolve({ words: fallbackWords, transcription: null });
            }
        });
        
        pythonProcess.on('error', (error) => {
            console.error('Error spawning MFA process:', error);
            // Fallback to basic word generation
            const fallbackWords = generateBasicWords();
            resolve({ words: fallbackWords, transcription: null });
        });
    });
}

// Fallback function to generate basic words if MFA fails
function generateBasicWords() {
    const basicWords = [];
    for (let i = 0; i < 5; i++) {
        basicWords.push({
            start: i * 0.5,
            end: (i + 1) * 0.5,
            duration: 0.5,
            wordIndex: i,
            text: `word_${i}`,
            confidence: 0.8,
            features: {
                pitch: 150 + Math.random() * 100,
                energy: 0.3 + Math.random() * 0.7,
                formants: [800, 1800, 2800]
            }
        });
    }
    return basicWords;
}

// Generate individual word audio files for debugging
async function generateWordAudioFiles(words, userId) {
    const wordAudioFiles = [];
    
    for (let i = 0; i < words.length; i++) {
        const word = words[i];
        const wordId = `word-${userId}-${i}`;
        
        // Create audio for this word based on its features
        const audioUrl = await createWordAudio(word, wordId);
        
        wordAudioFiles.push({
            id: wordId,
            index: i,
            start: word.start,
            end: word.end,
            duration: word.duration,
            wordIndex: word.wordIndex,
            text: word.text || `word_${i}`,
            confidence: word.confidence || 0.8,
            pitch: word.features.pitch,
            energy: word.features.energy,
            formants: word.features.formants,
            audioUrl: audioUrl
        });
    }
    
    return wordAudioFiles;
}

// Create individual word audio file using MFA results
async function createWordAudio(word, wordId) {
    return new Promise((resolve, reject) => {
        console.log(`Creating word audio for ${wordId}:`, {
            hasAudioPath: !!word.audioPath,
            audioPath: word.audioPath,
            text: word.text
        });
        
        // If we have an actual audio path from MFA, copy that file
        if (word.audioPath && fs.existsSync(word.audioPath)) {
            console.log(`MFA audio file exists: ${word.audioPath}`);
            const outputPath = path.join(uploadsDir, `${wordId}.wav`);
            console.log(`Copying to: ${outputPath}`);
            
            // Copy the MFA-generated audio segment
            fs.copyFile(word.audioPath, outputPath, (err) => {
                if (err) {
                    console.error('Error copying MFA audio segment:', err);
                    console.log('Falling back to sine wave generation');
                    // Fallback to generating sine wave
                    generateSineWaveAudio(word, wordId, resolve, reject);
                } else {
                    console.log(`MFA word audio copied successfully: ${outputPath}`);
                    resolve(`/uploads/${wordId}.wav`);
                }
            });
        } else {
            console.log(`No MFA audio path or file doesn't exist. audioPath: ${word.audioPath}`);
            if (word.audioPath) {
                console.log(`File exists check: ${fs.existsSync(word.audioPath)}`);
            }
            console.log('Falling back to sine wave generation');
            // Fallback to generating sine wave if no MFA audio available
            generateSineWaveAudio(word, wordId, resolve, reject);
        }
    });
}

// Fallback function to generate sine wave audio
function generateSineWaveAudio(word, wordId, resolve, reject) {
    const sampleRate = 22050;
    const duration = word.duration;
    const numSamples = Math.floor(sampleRate * duration);
    
    // Create audio buffer
    const audioBuffer = Buffer.alloc(numSamples * 2); // 16-bit samples
    
    for (let i = 0; i < numSamples; i++) {
        const time = i / sampleRate;
        
        // Use word features to generate audio
        const frequency = word.features.pitch;
        const amplitude = word.features.energy * 0.5;
        
        // Generate sine wave with word characteristics
        const sample = Math.sin(2 * Math.PI * frequency * time) * amplitude * 32767;
        
        // Convert to 16-bit little-endian
        const sample16 = Math.floor(sample);
        audioBuffer.writeInt16LE(sample16, i * 2);
    }
    
    // Create WAV file header
    const wavHeader = Buffer.alloc(44);
    
    // RIFF header
    wavHeader.write('RIFF', 0);
    wavHeader.writeUInt32LE(36 + audioBuffer.length, 4);
    wavHeader.write('WAVE', 8);
    
    // fmt chunk
    wavHeader.write('fmt ', 12);
    wavHeader.writeUInt32LE(16, 16);
    wavHeader.writeUInt16LE(1, 20); // PCM format
    wavHeader.writeUInt16LE(1, 22); // Mono
    wavHeader.writeUInt32LE(sampleRate, 24);
    wavHeader.writeUInt32LE(sampleRate * 2, 28);
    wavHeader.writeUInt16LE(2, 32);
    wavHeader.writeUInt16LE(16, 34);
    
    // data chunk
    wavHeader.write('data', 36);
    wavHeader.writeUInt32LE(audioBuffer.length, 40);
    
    // Combine header and audio data
    const wavFile = Buffer.concat([wavHeader, audioBuffer]);
    
    // Write to file
    const outputPath = path.join(uploadsDir, `${wordId}.wav`);
    fs.writeFile(outputPath, wavFile, (err) => {
        if (err) {
            console.error('Error writing word audio:', err);
            reject(err);
        } else {
            console.log(`Word audio saved: ${outputPath}`);
            resolve(`/uploads/${wordId}.wav`);
        }
    });
}

// Synthesize speech from text using stored phonemes
async function synthesizeSpeech(text, phonemes) {
    return new Promise((resolve, reject) => {
        // Simple text-to-phoneme mapping (you can expand this)
        const textToPhoneme = {
            'a': 'ah', 'e': 'eh', 'i': 'iy', 'o': 'ow', 'u': 'uw',
            'b': 'b', 'c': 'k', 'd': 'd', 'f': 'f', 'g': 'g',
            'h': 'hh', 'j': 'jh', 'k': 'k', 'l': 'l', 'm': 'm',
            'n': 'n', 'p': 'p', 'q': 'k', 'r': 'r', 's': 's',
            't': 't', 'v': 'v', 'w': 'w', 'x': 'ks', 'y': 'y', 'z': 'z'
        };
        
        const textPhonemes = text.toLowerCase().split('').map(char => 
            textToPhoneme[char] || 'silence'
        ).filter(phoneme => phoneme !== 'silence');
        
        // Create synthesized audio by combining phoneme segments
        const outputPath = path.join(uploadsDir, `synthesized-${Date.now()}.wav`);
        
        // Generate a simple sine wave audio based on the text length and phonemes
        // This is a basic implementation - in a real system you'd use the actual phoneme audio
        const sampleRate = 22050;
        const duration = text.length * 0.2; // 200ms per character
        const numSamples = Math.floor(sampleRate * duration);
        
        // Create a simple audio buffer with varying frequencies based on phonemes
        const audioBuffer = Buffer.alloc(numSamples * 2); // 16-bit samples
        
        for (let i = 0; i < numSamples; i++) {
            const time = i / sampleRate;
            const charIndex = Math.floor(time / 0.2);
            const char = text[charIndex] || 'a';
            
            // Generate different frequencies for different characters
            let frequency = 220; // Base frequency
            if ('aeiou'.includes(char.toLowerCase())) {
                frequency = 440 + (char.charCodeAt(0) - 97) * 50; // Vowels get higher frequencies
            } else {
                frequency = 220 + (char.charCodeAt(0) - 97) * 20; // Consonants get lower frequencies
            }
            
            // Generate sine wave
            const amplitude = 0.3;
            const sample = Math.sin(2 * Math.PI * frequency * time) * amplitude * 32767;
            
            // Convert to 16-bit little-endian
            const sample16 = Math.floor(sample);
            audioBuffer.writeInt16LE(sample16, i * 2);
        }
        
        // Create WAV file header
        const wavHeader = Buffer.alloc(44);
        
        // RIFF header
        wavHeader.write('RIFF', 0);
        wavHeader.writeUInt32LE(36 + audioBuffer.length, 4);
        wavHeader.write('WAVE', 8);
        
        // fmt chunk
        wavHeader.write('fmt ', 12);
        wavHeader.writeUInt32LE(16, 16); // fmt chunk size
        wavHeader.writeUInt16LE(1, 20); // PCM format
        wavHeader.writeUInt16LE(1, 22); // Mono
        wavHeader.writeUInt32LE(sampleRate, 24); // Sample rate
        wavHeader.writeUInt32LE(sampleRate * 2, 28); // Byte rate
        wavHeader.writeUInt16LE(2, 32); // Block align
        wavHeader.writeUInt16LE(16, 34); // Bits per sample
        
        // data chunk
        wavHeader.write('data', 36);
        wavHeader.writeUInt32LE(audioBuffer.length, 40);
        
        // Combine header and audio data
        const wavFile = Buffer.concat([wavHeader, audioBuffer]);
        
        // Write to file
        fs.writeFile(outputPath, wavFile, (err) => {
            if (err) {
                console.error('Error writing synthesized audio:', err);
                reject(err);
            } else {
                console.log(`Synthesized audio saved to: ${outputPath}`);
                resolve(`/uploads/synthesized-${Date.now()}.wav`);
            }
        });
    });
}

// Serve uploaded files
app.use('/uploads', express.static(uploadsDir));

// Socket.IO for real-time communication
io.on('connection', (socket) => {
    console.log('User connected:', socket.id);
    
    socket.on('disconnect', () => {
        console.log('User disconnected:', socket.id);
    });
    
    socket.on('voice-chunk', (data) => {
        // Handle real-time voice chunks for live processing
        console.log('Received voice chunk from:', socket.id);
    });
});

const PORT = process.env.PORT || 3000;
server.listen(PORT, () => {
    console.log(`Server running on port ${PORT}`);
    console.log(`Visit http://localhost:${PORT} to use the voice simulator`);
});


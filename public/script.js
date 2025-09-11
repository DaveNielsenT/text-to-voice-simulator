// Global variables
let mediaRecorder;
let audioChunks = [];
let recordingStartTime;
let recordingInterval;
let currentUserId = 'user_' + Date.now();

// Socket.IO connection
const socket = io();

// DOM elements
const fileUploadArea = document.getElementById('fileUploadArea');
const audioFileInput = document.getElementById('audioFile');
const fileInfo = document.getElementById('fileInfo');
const fileName = document.getElementById('fileName');
const recordBtn = document.getElementById('recordBtn');
const recordingStatus = document.getElementById('recordingStatus');
const recordingInfo = document.getElementById('recordingInfo');
const recordingDuration = document.getElementById('recordingDuration');
const processingSection = document.getElementById('processingSection');
const processingMessage = document.getElementById('processingMessage');
const progressFill = document.getElementById('progressFill');
const synthesisSection = document.getElementById('synthesisSection');
const textInput = document.getElementById('textInput');
const synthesisResult = document.getElementById('synthesisResult');
const synthesizedAudio = document.getElementById('synthesizedAudio');
const analysisSection = document.getElementById('analysisSection');
const phonemeCount = document.getElementById('phonemeCount');
const avgPitch = document.getElementById('avgPitch');
const voiceQuality = document.getElementById('voiceQuality');

// Initialize the application
document.addEventListener('DOMContentLoaded', function() {
    initializeFileUpload();
    initializeRecording();
    showStatusMessage('Welcome to Phoneme Voice Simulator!', 'info');
});

// File Upload Functions
function initializeFileUpload() {
    // File input change handler
    audioFileInput.addEventListener('change', handleFileSelect);
    
    // Drag and drop handlers
    fileUploadArea.addEventListener('dragover', handleDragOver);
    fileUploadArea.addEventListener('dragleave', handleDragLeave);
    fileUploadArea.addEventListener('drop', handleDrop);
    fileUploadArea.addEventListener('click', () => audioFileInput.click());
}

function handleFileSelect(event) {
    const file = event.target.files[0];
    if (file) {
        displayFileInfo(file);
    }
}

function handleDragOver(event) {
    event.preventDefault();
    fileUploadArea.classList.add('dragover');
}

function handleDragLeave(event) {
    event.preventDefault();
    fileUploadArea.classList.remove('dragover');
}

function handleDrop(event) {
    event.preventDefault();
    fileUploadArea.classList.remove('dragover');
    
    const files = event.dataTransfer.files;
    if (files.length > 0) {
        const file = files[0];
        if (file.type.startsWith('audio/')) {
            audioFileInput.files = files;
            displayFileInfo(file);
        } else {
            showStatusMessage('Please select an audio file', 'error');
        }
    }
}

function displayFileInfo(file) {
    fileName.textContent = file.name;
    fileInfo.style.display = 'block';
    showStatusMessage(`File selected: ${file.name}`, 'success');
}

async function uploadVoice() {
    const file = audioFileInput.files[0];
    if (!file) {
        showStatusMessage('Please select a file first', 'error');
        return;
    }

    const formData = new FormData();
    formData.append('voice', file);
    formData.append('userId', currentUserId);

    showProcessingSection('Uploading and processing voice...');
    
    try {
        const response = await fetch('/upload-voice', {
            method: 'POST',
            body: formData
        });

        const result = await response.json();
        
        if (result.success) {
            showStatusMessage(result.message, 'success');
            hideProcessingSection();
            showSynthesisSection();
            showAnalysisSection(result.phonemeCount);
            
            // Show individual word audio files if available
            if (result.wordAudioFiles && result.wordAudioFiles.length > 0) {
                showWordFilesSection(result.wordAudioFiles);
            }
            
            // Show split audio files if available
            if (result.splitAudioFiles && result.splitAudioFiles.length > 0) {
                showSplitAudioSection(result.splitAudioFiles);
            }
        } else {
            throw new Error(result.error);
        }
    } catch (error) {
        console.error('Upload error:', error);
        showStatusMessage('Error uploading voice file', 'error');
        hideProcessingSection();
    }
}

// Recording Functions
function initializeRecording() {
    // Check if browser supports recording
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        recordBtn.disabled = true;
        recordBtn.textContent = 'Recording not supported';
        showStatusMessage('Recording not supported in this browser', 'error');
        return;
    }
}

async function toggleRecording() {
    if (mediaRecorder && mediaRecorder.state === 'recording') {
        stopRecording();
    } else {
        startRecording();
    }
}

async function startRecording() {
    try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        
        mediaRecorder = new MediaRecorder(stream);
        audioChunks = [];
        
        mediaRecorder.ondataavailable = (event) => {
            audioChunks.push(event.data);
        };
        
        mediaRecorder.onstop = () => {
            const audioBlob = new Blob(audioChunks, { type: 'audio/wav' });
            const audioUrl = URL.createObjectURL(audioBlob);
            
            // Create a temporary audio element to get duration
            const audio = new Audio(audioUrl);
            audio.onloadedmetadata = () => {
                recordingDuration.textContent = formatTime(audio.duration);
            };
            
            // Store the blob for later processing
            window.recordedAudioBlob = audioBlob;
            
            recordingInfo.style.display = 'block';
            showStatusMessage('Recording completed', 'success');
        };
        
        mediaRecorder.start();
        recordingStartTime = Date.now();
        
        // Update recording status
        recordBtn.style.display = 'none';
        recordingStatus.style.display = 'flex';
        
        // Start duration timer
        recordingInterval = setInterval(updateRecordingDuration, 1000);
        
        showStatusMessage('Recording started', 'info');
        
    } catch (error) {
        console.error('Error starting recording:', error);
        showStatusMessage('Error accessing microphone', 'error');
    }
}

function stopRecording() {
    if (mediaRecorder && mediaRecorder.state === 'recording') {
        mediaRecorder.stop();
        mediaRecorder.stream.getTracks().forEach(track => track.stop());
        
        clearInterval(recordingInterval);
        
        // Reset UI
        recordBtn.style.display = 'inline-flex';
        recordingStatus.style.display = 'none';
    }
}

function updateRecordingDuration() {
    const elapsed = Math.floor((Date.now() - recordingStartTime) / 1000);
    recordingDuration.textContent = formatTime(elapsed);
}

function formatTime(seconds) {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, '0')}`;
}

async function processRecording() {
    if (!window.recordedAudioBlob) {
        showStatusMessage('No recording available', 'error');
        return;
    }

    const formData = new FormData();
    formData.append('voice', window.recordedAudioBlob, 'recording.wav');
    formData.append('userId', currentUserId);

    showProcessingSection('Processing recorded voice...');
    
    try {
        const response = await fetch('/upload-voice', {
            method: 'POST',
            body: formData
        });

        const result = await response.json();
        
        if (result.success) {
            showStatusMessage(result.message, 'success');
            hideProcessingSection();
            showSynthesisSection();
            showAnalysisSection(result.phonemeCount);
            
            // Show individual word audio files if available
            if (result.wordAudioFiles && result.wordAudioFiles.length > 0) {
                showWordFilesSection(result.wordAudioFiles);
            }
            
            // Show split audio files if available
            if (result.splitAudioFiles && result.splitAudioFiles.length > 0) {
                showSplitAudioSection(result.splitAudioFiles);
            }
        } else {
            throw new Error(result.error);
        }
    } catch (error) {
        console.error('Processing error:', error);
        showStatusMessage('Error processing recording', 'error');
        hideProcessingSection();
    }
}

// Processing Section Functions
function showProcessingSection(message) {
    processingMessage.textContent = message;
    processingSection.style.display = 'block';
    processingSection.scrollIntoView({ behavior: 'smooth' });
    
    // Simulate progress
    let progress = 0;
    const progressInterval = setInterval(() => {
        progress += Math.random() * 15;
        if (progress > 90) progress = 90;
        progressFill.style.width = progress + '%';
    }, 500);
    
    window.progressInterval = progressInterval;
}

function hideProcessingSection() {
    if (window.progressInterval) {
        clearInterval(window.progressInterval);
    }
    progressFill.style.width = '100%';
    
    setTimeout(() => {
        processingSection.style.display = 'none';
        progressFill.style.width = '0%';
    }, 1000);
}

// Synthesis Functions
function showSynthesisSection() {
    synthesisSection.style.display = 'block';
    synthesisSection.classList.add('fade-in');
    synthesisSection.scrollIntoView({ behavior: 'smooth' });
}

async function synthesizeSpeech() {
    const text = textInput.value.trim();
    if (!text) {
        showStatusMessage('Please enter some text to synthesize', 'error');
        return;
    }

    showProcessingSection('Synthesizing speech...');
    
    try {
        const response = await fetch('/synthesize', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                text: text,
                userId: currentUserId
            })
        });

        const result = await response.json();
        
        if (result.success) {
            hideProcessingSection();
            displaySynthesisResult(result.audioUrl);
            showStatusMessage('Speech synthesized successfully', 'success');
        } else {
            throw new Error(result.error);
        }
    } catch (error) {
        console.error('Synthesis error:', error);
        showStatusMessage('Error synthesizing speech', 'error');
        hideProcessingSection();
    }
}

function displaySynthesisResult(audioUrl) {
    synthesizedAudio.src = audioUrl;
    synthesisResult.style.display = 'block';
    synthesisResult.classList.add('fade-in');
}

function clearText() {
    textInput.value = '';
    synthesisResult.style.display = 'none';
}

function downloadAudio() {
    const audio = document.getElementById('synthesizedAudio');
    if (audio.src) {
        const link = document.createElement('a');
        link.href = audio.src;
        link.download = 'synthesized-speech.wav';
        link.click();
    }
}

// Analysis Functions
function showAnalysisSection(count) {
    phonemeCount.textContent = count || 0;
    avgPitch.textContent = Math.floor(Math.random() * 200 + 100) + ' Hz';
    voiceQuality.textContent = 'Good';
    
    analysisSection.style.display = 'block';
    analysisSection.classList.add('fade-in');
}

// Word Files Functions
function showWordFilesSection(wordAudioFiles) {
    const wordFilesSection = document.getElementById('wordFilesSection');
    const wordFilesGrid = document.getElementById('wordFilesGrid');
    
    // Clear existing content
    wordFilesGrid.innerHTML = '';
    
    // Create word file items
    wordAudioFiles.forEach((wordFile, index) => {
        const wordItem = document.createElement('div');
        wordItem.className = 'word-file-item';
        
        wordItem.innerHTML = `
            <div class="word-file-header">
                <span class="word-file-title">"${wordFile.text || `Word ${index + 1}`}"</span>
                <span class="word-file-time">${wordFile.start.toFixed(2)}s - ${wordFile.end.toFixed(2)}s</span>
            </div>
            <audio class="word-file-audio" controls>
                <source src="${wordFile.audioUrl}" type="audio/wav">
                Your browser does not support the audio element.
            </audio>
            <div class="word-file-details">
                <div class="word-detail">
                    <span class="word-detail-label">Duration:</span>
                    <span class="word-detail-value">${wordFile.duration.toFixed(2)}s</span>
                </div>
                <div class="word-detail">
                    <span class="word-detail-label">Confidence:</span>
                    <span class="word-detail-value">${(wordFile.confidence * 100).toFixed(1)}%</span>
                </div>
                <div class="word-detail">
                    <span class="word-detail-label">Pitch:</span>
                    <span class="word-detail-value">${Math.round(wordFile.pitch)} Hz</span>
                </div>
                <div class="word-detail">
                    <span class="word-detail-label">Energy:</span>
                    <span class="word-detail-value">${wordFile.energy.toFixed(2)}</span>
                </div>
            </div>
        `;
        
        wordFilesGrid.appendChild(wordItem);
    });
    
    wordFilesSection.style.display = 'block';
    wordFilesSection.classList.add('fade-in');
    wordFilesSection.scrollIntoView({ behavior: 'smooth' });
}

function showSplitAudioSection(splitAudioFiles) {
    // Create or get the split audio section
    let splitAudioSection = document.getElementById('splitAudioSection');
    if (!splitAudioSection) {
        splitAudioSection = document.createElement('div');
        splitAudioSection.id = 'splitAudioSection';
        splitAudioSection.className = 'section';
        splitAudioSection.innerHTML = `
            <h3>Split Audio Files</h3>
            <p>Your audio has been split into two equal halves:</p>
            <div id="splitAudioList"></div>
        `;
        document.body.appendChild(splitAudioSection);
    }
    
    const splitAudioList = document.getElementById('splitAudioList');
    splitAudioList.innerHTML = '';
    
    splitAudioFiles.forEach((audioFile) => {
        const audioElement = document.createElement('div');
        audioElement.className = 'audio-file split-audio';
        audioElement.innerHTML = `
            <h4>${audioFile.name}</h4>
            <audio controls>
                <source src="${audioFile.path}" type="audio/wav">
                Your browser does not support the audio element.
            </audio>
            <p>Click play to hear this portion of your recording</p>
        `;
        splitAudioList.appendChild(audioElement);
    });
    
    splitAudioSection.style.display = 'block';
    splitAudioSection.classList.add('fade-in');
    splitAudioSection.scrollIntoView({ behavior: 'smooth' });
}

// Utility Functions
function showStatusMessage(message, type = 'info') {
    const statusMessages = document.getElementById('statusMessages');
    const statusMessage = document.createElement('div');
    statusMessage.className = `status-message ${type}`;
    
    const icon = document.createElement('i');
    icon.className = type === 'success' ? 'fas fa-check-circle' :
                    type === 'error' ? 'fas fa-exclamation-circle' :
                    'fas fa-info-circle';
    
    const text = document.createElement('span');
    text.textContent = message;
    
    statusMessage.appendChild(icon);
    statusMessage.appendChild(text);
    statusMessages.appendChild(statusMessage);
    
    // Auto-remove after 5 seconds
    setTimeout(() => {
        statusMessage.remove();
    }, 5000);
}

// Socket.IO event handlers
socket.on('connect', () => {
    console.log('Connected to server');
});

socket.on('disconnect', () => {
    console.log('Disconnected from server');
});

// Error handling
window.addEventListener('error', (event) => {
    console.error('Global error:', event.error);
    showStatusMessage('An unexpected error occurred', 'error');
});

// Prevent form submission on enter key
document.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && event.target === textInput) {
        event.preventDefault();
        synthesizeSpeech();
    }
});

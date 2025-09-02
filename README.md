# 🎤 Text-to-Voice Simulator

A sophisticated text-to-voice simulator that processes user voice into word-level segments using Montreal Forced Aligner (MFA) and enables real voice synthesis.

[![Node.js](https://img.shields.io/badge/Node.js-14+-green.svg)](https://nodejs.org/)
[![Python](https://img.shields.io/badge/Python-3.7+-blue.svg)](https://python.org/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

## Features

- **Voice Upload/Recording**: Upload audio files or record voice directly in the browser
- **Montreal Forced Aligner Integration**: Precise word-level audio segmentation with timing
- **Real Audio Segments**: Extract actual audio segments from user's voice (not synthetic beeps)
- **Word-Level Debugging**: View and play individual word segments with confidence scores
- **Text-to-Speech Synthesis**: Generate speech using extracted voice segments
- **Modern Web Interface**: Beautiful, responsive UI with real-time feedback

## Prerequisites

- Node.js (v14 or higher)
- Python 3.7 or higher
- FFmpeg (for audio processing)

## Installation

1. **Clone the repository**:
   ```bash
   git clone <repository-url>
   cd phoneme
   ```

2. **Install Node.js dependencies**:
   ```bash
   npm install
   ```

3. **Install Python dependencies and MFA**:
   ```bash
   python setup_mfa.py
   ```
   
   Or manually:
   ```bash
   pip install -r requirements.txt
   pip install montreal-forced-aligner
   mfa download acoustic english
   ```

## Usage

1. **Start the server**:
   ```bash
   npm start
   ```

2. **Open your browser** and navigate to `http://localhost:3000`

3. **Upload or record voice**:
   - Upload an audio file (WAV, MP3, etc.)
   - Or record your voice directly in the browser

4. **View word segments**:
   - After processing, you'll see individual word audio files
   - Each word shows the actual text, timing, and confidence score
   - Click play to hear the actual audio segment from your voice

5. **Synthesize speech**:
   - Enter text in the synthesis section
   - Generate speech using your voice characteristics

## How It Works

### Montreal Forced Aligner (MFA)
- **Audio-Text Alignment**: MFA aligns audio with text transcripts to find precise word boundaries
- **Real Audio Extraction**: Cuts actual audio segments from your voice file
- **Confidence Scoring**: Provides confidence scores for each word alignment
- **Professional Quality**: Used in speech recognition and synthesis research

### Processing Pipeline
1. **Audio Upload**: User uploads or records audio
2. **MFA Processing**: Audio is processed with Montreal Forced Aligner
3. **Word Segmentation**: Precise word-level timing and audio segments extracted
4. **Audio Storage**: Real audio segments saved as individual files
5. **Debug Display**: Show word segments with text, timing, and confidence
6. **Synthesis**: Use real audio segments for voice synthesis

## File Structure

```
phoneme/
├── server.js              # Main Node.js server with MFA integration
├── mfa_processor.py       # Python script for MFA processing
├── setup_mfa.py          # Setup script for MFA installation
├── requirements.txt      # Python dependencies
├── package.json          # Node.js dependencies
├── public/
│   ├── index.html        # Web interface
│   ├── styles.css        # Styling
│   └── script.js         # Frontend logic
└── uploads/              # Generated audio files
```

## Troubleshooting

### MFA Installation Issues
- Ensure Python 3.7+ is installed
- Try installing MFA manually: `pip install montreal-forced-aligner`
- Download English model: `mfa download acoustic english`

### Audio Processing Issues
- Ensure FFmpeg is installed and accessible
- Check audio file format (WAV, MP3, etc.)
- Verify audio file is not corrupted

### Performance
- MFA processing can take 30-60 seconds for longer audio files
- Processing time depends on audio length and system performance
- First run may take longer as models are downloaded

## Technical Details

### MFA Integration
- Uses Python subprocess to run MFA commands
- JSON output parsing for word alignment data
- FFmpeg integration for audio segment extraction
- Fallback to synthetic audio if MFA fails

### Audio Processing
- Supports multiple audio formats
- Real-time audio recording in browser
- Word-level audio segment extraction
- Confidence scoring for alignment quality

### Web Interface
- Real-time progress updates
- Drag-and-drop file upload
- Audio playback controls
- Responsive design for mobile/desktop

## Future Enhancements

- **Multiple Language Support**: Add support for other languages
- **Advanced Synthesis**: Implement more sophisticated voice synthesis
- **Real-time Processing**: Stream audio processing for live applications
- **Voice Cloning**: Advanced voice cloning capabilities
- **Batch Processing**: Process multiple audio files simultaneously

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🤝 Contributing

We welcome contributions! Please feel free to submit a Pull Request. For major changes, please open an issue first to discuss what you would like to change.

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## 📞 Support

For issues and questions:
- Check the troubleshooting section above
- Review [MFA documentation](https://montreal-forced-aligner.readthedocs.io/)
- Open an issue on GitHub
- Star the repository if you find it helpful!

## 🙏 Acknowledgments

- [Montreal Forced Aligner](https://montreal-forced-aligner.readthedocs.io/) for professional-grade audio-text alignment
- [FFmpeg](https://ffmpeg.org/) for audio processing capabilities
- The open-source community for inspiration and tools



For issues and questions:
- Check the troubleshooting section
- Review MFA documentation: https://montreal-forced-aligner.readthedocs.io/
- Open an issue on GitHub

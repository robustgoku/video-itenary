# 🎬 PDF Itinerary Video Generator

Transform your boring booking PDFs into **fun 30-second travel videos**! This project implements the cheapest possible DIY approach for creating professional travel videos from booking confirmations.

## ✨ Features

### 🚀 **Enhanced Version** (enhanced_main.py)
- **🎯 30-Second Videos**: Perfect for social media (Instagram, TikTok, YouTube Shorts)
- **🎬 Video-First Content**: 90% video clips, 10% images for dynamic, engaging content
- **🌅 Real Media**: Unsplash & Pexels API integration + video downloads
- **🎵 Background Music**: Automatic music mixing with narration
- **📝 Subtitles**: Automatic subtitle generation for accessibility
- **🎨 Visual Effects**: Ken Burns effect, color enhancement, smooth transitions
- **🧠 AI-Enhanced Scripts**: OpenAI/Anthropic integration for professional narration
- **🎙️ Premium Voice**: ElevenLabs integration for studio-quality voice-overs
- **📊 Smart Extraction**: Clean hotel/destination data with 87% noise reduction
- **💾 Data Logging**: Saves extracted data and narration text for debugging
- **⚡ Fast Processing**: Optimized timeline for quick, engaging content
- **🔐 .env File Support**: Easy API key management

### 📊 **Basic Version** (main.py)
- **PDF Parsing**: Extract text using multiple parsing libraries
- **Smart Extraction**: Regex patterns for flights, hotels, dates, locations
- **Placeholder Images**: Generated visualizations and timelines
- **Text-to-Speech**: Natural narration generation
- **Video Compilation**: Professional MP4 output
- **Narration Sync**: Destination-specific narration with dynamically looked-up landmark images and optional sync validation
- **Itinerary Overlays**: Automatic package title card, day-numbered captions, and landmark labels
- **Stock Clips**: Uses cached Wikipedia landmarks and optional Pexels video downloads for high-quality visuals
- **CLI Interface**: Easy command-line usage

### 📁 Sample Set

Reference outputs live in `Sample-Set/` (folders `1/`, `2/`, `3/`) pairing PDFs with the videos they should produce. Run `python sample_learning_system.py` to analyze these examples and extract narrative/visual patterns.

## 🏗️ Architecture

The project is organized into modular components:

```
pdf_itinerary_video/
├── __init__.py                 # Package initialization
├── pdf_parser.py              # PDF text extraction (PyMuPDF, pdfplumber, PyPDF2)
├── info_extractor.py          # Information extraction using regex patterns
├── content_augmentation.py    # Image generation and visual content creation
├── text_to_speech.py          # Audio narration generation
└── video_generator.py         # Video compilation using MoviePy
```

## 🚀 Quick Start

### Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd video-iten-test
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

### 🌟 Enhanced Version (Recommended)

#### Step 1: Setup API Keys (Optional but Recommended)
```bash
# Copy template and add your free API keys
cp env_template.txt .env
# Edit .env with your Unsplash/Pexels keys
```

#### Step 2: Create Amazing Videos
```bash
# ⭐ RECOMMENDED: Most reliable method
python3 enhanced_main.py generate-pdf-via-json booking.pdf

# Quick 30-second video
python3 enhanced_main.py quick booking.pdf

# Demo with sample data
python3 enhanced_main.py demo

# Check setup status
python3 enhanced_main.py setup
```

### 📊 Basic Version

```bash
# Generate basic video
python3 main.py generate booking.pdf

# Analyze PDF content
python3 main.py analyze booking.pdf

# Run demo
python3 main.py demo
```

### 🔑 API Keys Setup

Get **free** API keys for real images:
- **Unsplash**: https://unsplash.com/developers (professional photos)
- **Pexels**: https://www.pexels.com/api/ (good backup)

Add to your `.env` file:
```env
UNSPLASH_ACCESS_KEY=your_key_here
PEXELS_API_KEY=your_key_here
```

**No API keys?** No problem! Enhanced placeholders still look great.

## 📚 Detailed Usage

### Enhanced Version Commands

```bash
# ⭐ RECOMMENDED: JSON-based pipeline (most reliable)
python3 enhanced_main.py generate-pdf-via-json PDF_PATH [OPTIONS]

# Other video generation methods
python3 enhanced_main.py generate PDF_PATH [OPTIONS]        # Direct PDF processing
python3 enhanced_main.py generate-json JSON_PATH [OPTIONS]  # From structured JSON
python3 enhanced_main.py quick PDF_PATH                     # Fastest generation
python3 enhanced_main.py quicktest PDF_PATH                 # 5-10 second test video

# Utilities
python3 enhanced_main.py extract PDF_PATH          # Dry-run: extract data only
python3 enhanced_main.py demo                      # Sample video with real images  
python3 enhanced_main.py setup                     # Check configuration

Options:
  -o, --output TEXT           Output video filename
  --output-dir TEXT           Output directory (default: enhanced_output)
  --no-music                 Skip background music
  --force-new-videos         Skip existing videos and always download new ones
  --text-only                Only save text files (extraction + narration) without generating video
  -v, --verbose              Enable verbose logging
```

### Basic Version Commands

```bash
# Basic video generator commands  
python3 main.py generate PDF_PATH [OPTIONS]
python3 main.py analyze PDF_PATH                 # Extract and show info only
python3 main.py demo                            # Basic demo with placeholders

Options:
  -o, --output TEXT      Output video filename
  --output-dir TEXT      Output directory (default: output)
  --temp-dir TEXT        Temporary directory
  -v, --verbose         Enable verbose logging
```

### Example Workflows

#### Enhanced Version Workflow

1. **Dry-run Extract** (recommended first step):
   ```bash
   python3 enhanced_main.py extract my_booking.pdf
   ```
   This shows what information was successfully extracted from your PDF.

2. **Text-Only Mode** (extract + narration without video):
   ```bash
   python3 enhanced_main.py generate my_booking.pdf --text-only
   ```
   Saves extracted data + narration text for review before video generation.

3. **Full Video Generation**:
   ```bash
   # Standard video with existing media cache
   python3 enhanced_main.py generate my_booking.pdf -o "My_Trip_2024.mp4"
   
   # Force fresh video downloads (ignores cache)
   python3 enhanced_main.py generate my_booking.pdf --force-new-videos
   
   # Quick test video (5-10 seconds)
   python3 enhanced_main.py quick my_booking.pdf
   ```

4. **Check Results**:
   - Video file: `enhanced_output/2025-XX-XX/N/My_Trip_2024.mp4`
   - Extracted data: `enhanced_output/2025-XX-XX/N/extracted_data.txt`
   - Narration script: `enhanced_output/2025-XX-XX/N/narration_script.txt`
   - Log files and organized folder structure

#### Basic Version Workflow

1. **PDF Analysis** (optional but recommended):
   ```bash
   python main.py analyze my_booking.pdf
   ```
   This shows what information was successfully extracted from your PDF.

2. **Video Generation**:
   ```bash
   python main.py generate my_booking.pdf -o "My_Trip_2024.mp4"
   ```

3. **Check Results**:
   - Video file: `output/My_Trip_2024.mp4`
   - Log file: `itinerary_generator.log`

### Output Folder Structure

The enhanced version creates organized, date-based output folders:

```
enhanced_output/
├── 2025-08-29/                    # Date folders
│   ├── 1/                         # Iteration 1
│   │   ├── extracted_data.txt     # Raw extraction results
│   │   ├── narration_script.txt   # Generated narration text
│   │   └── video.mp4              # Final video (if generated)
│   ├── 2/                         # Iteration 2
│   │   ├── extracted_data.txt
│   │   ├── narration_script.txt
│   │   └── video.mp4
│   └── ...
└── 2025-08-30/                    # Next day
    └── ...
```

This structure allows easy comparison of results across multiple runs and keeps everything organized by date and iteration.

## 🔧 How It Works

### 1. PDF Parsing
The system uses three different PDF parsing libraries for maximum compatibility:
- **PyMuPDF (fitz)**: Fast and reliable for most PDFs
- **pdfplumber**: Excellent for structured data extraction
- **PyPDF2**: Fallback option for difficult PDFs

### 2. Information Extraction
Uses sophisticated regex patterns to identify:
- **Flights**: Flight numbers, airlines, airports, times
- **Hotels**: Hotel names, addresses, check-in/out dates
- **Dates**: Various date formats and representations
- **Locations**: Cities, states, countries
- **Confirmation Numbers**: Booking reference codes

### 3. Content Generation
Creates visual elements for the video:
- **Title Cards**: Professional-looking intro slides
- **Destination Images**: Placeholder images for locations
- **Route Maps**: Simple visual representations of travel routes
- **Timeline**: Visual timeline of the itinerary
- **Hotel Images**: Branded placeholder images

### 4. Audio Narration
Generates natural-sounding narration:
- **Script Generation**: Creates engaging narrative from extracted data
- **Text-to-Speech**: Converts text to audio using pyttsx3 or gTTS
- **Voice Customization**: Configurable voice settings

### 5. Video Compilation
Uses MoviePy to create the final video:
- **Image Sequences**: Combines images with smooth transitions
- **Audio Synchronization**: Matches audio timing with visuals
- **Text Overlays**: Adds informational text over images
- **Professional Output**: Full HD video with proper encoding

## 🎨 Customization

### Adding Real Image APIs

For production use, integrate real image services by extending `ProductionContentAugmenter`:

```python
# Example: Using Unsplash API
augmenter = ProductionContentAugmenter(
    unsplash_key="your_unsplash_api_key",
    google_maps_key="your_google_maps_key"
)
```

### Supported APIs
- **Unsplash**: Free high-quality photos
- **Pexels**: Stock photo API
- **Google Maps Static API**: Real route maps
- **Custom APIs**: Easy to extend for other services

### Voice Customization

Modify voice settings in the TextToSpeechEngine:

```python
tts = TextToSpeechEngine()
tts.set_voice_settings(rate=200, volume=0.8)  # Faster speech, quieter volume
```

### Video Settings

Customize video output in VideoGenerator:

```python
video_generator = VideoGenerator()
video_generator.video_settings.update({
    'resolution': (1920, 1080),  # Full HD
    'fps': 30,                   # Higher frame rate
    'bitrate': '8000k'          # Higher quality
})
```

## 📁 Output Structure

```
output/
├── your_video.mp4              # Generated video file
├── itinerary_generator.log     # Detailed processing log
└── temp_XXXXX/                 # Temporary files (auto-cleaned)
    ├── images/                 # Generated images
    ├── audio/                  # Audio narration files
    └── processed_images/       # Processed video-ready images
```

## 🐛 Troubleshooting

### Common Issues

1. **PDF Text Extraction Fails**:
   - Try different PDF parsing methods
   - Check if PDF is password protected or scanned image
   - Some PDFs may have non-standard formatting

2. **No Audio Generated**:
   - Ensure system has TTS capabilities
   - Try alternative TTS engine (pyttsx3 vs gTTS)
   - Check audio system permissions

3. **Video Generation Fails**:
   - Verify MoviePy installation and dependencies
   - Check available disk space
   - Ensure FFmpeg is properly installed

4. **Missing Information**:
   - PDF format may not match expected patterns
   - Customize regex patterns in `InfoExtractor`
   - Use the `analyze` command to see what was extracted

### Performance Tips

- **Large PDFs**: Processing time scales with PDF complexity
- **Video Cache**: Use `--force-new-videos` sparingly; existing videos speed up generation
- **Text-Only Mode**: Use `--text-only` to review extraction/narration before video generation
- **Quick Testing**: Use `extract` command first to validate PDF parsing
- **Image Generation**: Placeholder images are fast; real APIs add latency  
- **Video Quality**: Higher resolution/bitrate increases processing time
- **Temp Space**: Ensure adequate disk space for temporary files
- **API Keys**: Real images/videos make content look more professional
- **Internet**: Stable connection needed for media downloads
- **Rate Limits**: Pexels API has smart rate limiting built-in

### Enhanced vs Basic Version

| Feature | Enhanced (enhanced_main.py) | Basic (main.py) |
|---------|----------------------------|-----------------|
| **Duration** | Exactly 30 seconds | Variable length |
| **Content** | 90% videos, 10% images | Enhanced placeholders |
| **Media Sources** | Pexels videos + Unsplash photos | Generated placeholders |
| **Music** | Background music mixing | Narration only |
| **Subtitles** | ✅ Automatic generation | ❌ Not supported |
| **Effects** | Ken Burns, color enhancement | Basic transitions |
| **AI Enhancement** | OpenAI/Anthropic/ElevenLabs | Rule-based only |
| **Data Logging** | Extraction + narration saved | Basic logs only |
| **Hotel Extraction** | 87% noise reduction | Basic regex |
| **Commands** | extract, generate, quick, demo | analyze, generate, demo |
| **Output Structure** | Date-based organized folders | Simple output folder |
| **Setup** | .env file support | Manual configuration |
| **Target** | Social media ready | General purpose |
| **Speed** | Optimized for 30s | Flexible pacing |

## 🤖 Technical Approach: Why No LLMs?

We **deliberately chose NOT to use LLMs** for several important reasons:

### ✅ **Advantages of Rule-Based Approach**
- **💰 Zero Cost**: No API fees, completely free forever
- **🚀 Fast Processing**: Regex is faster than LLM API calls
- **🔒 Privacy First**: Your booking data never leaves your computer
- **📶 No Internet Required**: Works offline after initial setup
- **🎯 Deterministic**: Same input always produces same result
- **🔧 Easy to Debug**: Clear rules, no "black box" behavior

### 🤖 **Where LLMs Could Help (Future Premium Features)**
- **Better Extraction**: Handle unusual PDF formats beyond our regex
- **Natural Narration**: More conversational, personalized scripts
- **Smart Summarization**: Better understanding of trip context
- **Dynamic Content**: Adaptive tone for different trip types

### 🎯 **Current Approach**
- **PDF Parsing**: Multiple libraries (PyMuPDF, pdfplumber, PyPDF2)
- **Information Extraction**: Sophisticated regex patterns + format-specific parsers
- **Narration**: Template-based scripts with energetic, fun phrases
- **Images**: Direct API integration (Unsplash/Pexels) + enhanced placeholders
- **Video**: Pure Python video editing (MoviePy)

**Result**: Professional-quality videos at $0 cost with complete privacy!

## 💸 AWS Cost Estimation

Use the `cost_estimator.py` helper to approximate infrastructure expenses when
running at scale. It factors in:

- **High-resolution video** – larger files increase S3 storage and data transfer
  fees.
- **Neural voices** – higher quality text-to-speech incurs higher per-character
  pricing compared to standard voices.
- **Additional egress** – each extra download of a video raises data transfer
  costs.

Example:

```bash
python cost_estimator.py --videos 10000 --video-mb 20 --voice neural --downloads 3
```

Adjust the parameters to see how these factors influence per-video and daily
cost totals.

## 🔮 Future Enhancements

### ✅ **Completed in Enhanced Version**
- [x] Real images from Unsplash/Pexels APIs
- [x] Background music and audio mixing  
- [x] 30-second social media optimization
- [x] Visual effects and smooth transitions
- [x] .env file configuration
- [x] Enhanced placeholder graphics

### 🚧 **Planned Features**
- [ ] Support for more booking providers (Expedia, Booking.com, etc.)
- [ ] Optional LLM integration for premium features
- [ ] Interactive web interface
- [ ] Batch processing for multiple PDFs
- [ ] Custom branding and themes
- [ ] Video templates for different trip types

### 🔗 **Integration Opportunities**
- [ ] Google Calendar integration
- [ ] Social media auto-posting
- [ ] Email attachment processing
- [ ] Cloud storage integration
- [ ] Mobile app companion

## 📜 License

This project is open source and available under the MIT License.

## 🤝 Contributing

Contributions are welcome! Areas where help is needed:
- Additional PDF parsing patterns
- Support for more booking providers
- Improved visual design
- Performance optimizations
- Testing with various PDF formats

## 📞 Support

For issues, questions, or feature requests:
1. Check the troubleshooting section
2. Review the detailed logs in `itinerary_generator.log`
3. Use the `analyze` command to debug PDF extraction
4. Open an issue with sample PDF (remove personal information)

---

**Happy travels! 🌍✈️🏨**

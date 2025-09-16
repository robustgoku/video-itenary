"""
Premium voice generation using ElevenLabs API for human-like narration.
This replaces robotic gTTS with professional-quality voice.
"""

import requests
import json
import logging
import os
import tempfile
from pathlib import Path
from typing import Optional

try:
    from .text_to_speech import TextToSpeechEngine
except ImportError:  # pragma: no cover - fallback when running as script
    from text_to_speech import TextToSpeechEngine

logger = logging.getLogger(__name__)

class ElevenLabsVoice:
    """Professional voice generation using ElevenLabs API."""
    
    def __init__(self):
        self.api_key = os.getenv('ELEVENLABS_API_KEY')
        self.base_url = "https://api.elevenlabs.io/v1"
        self.available = bool(self.api_key)
        
        # Professional voice IDs (these are public ElevenLabs voices)
        self.voices = {
            "rachel": "21m00Tcm4TlvDq8ikWAM",    # Professional female
            "drew": "29vD33N1CtxCmqQRPOHJ",      # Professional male  
            "clyde": "2EiwWnXFnvU5JabPnv8n",     # Deep male
            "bella": "EXAVITQu4vr4xnSDxMaL",     # Warm female
            "josh": "TxGEqnHWrfWFTfGW9XjX",      # Young male
            "arnold": "VR6AewLTigWG4xSOukaG",    # Mature male
            "sam": "yoZ06aMxZJJ28mfd3POQ"        # Balanced male
        }
        
        self.default_voice = "rachel"  # Professional female voice
        
    def generate_audio(self, text: str, output_path: str, 
                      voice_id: str = None, stability: float = 0.75, 
                      similarity_boost: float = 0.75) -> Optional[str]:
        """Generate high-quality audio using ElevenLabs."""
        
        if not self.available:
            logger.warning("ElevenLabs API key not available")
            return None
            
        try:
            # Use specified voice or default
            voice = voice_id or self.voices[self.default_voice]
            
            # Prepare the request
            url = f"{self.base_url}/text-to-speech/{voice}"
            
            headers = {
                "Accept": "audio/mpeg",
                "Content-Type": "application/json",
                "xi-api-key": self.api_key
            }
            
            data = {
                "text": text,
                "model_id": "eleven_monolingual_v1",
                "voice_settings": {
                    "stability": stability,
                    "similarity_boost": similarity_boost,
                    "style": 0.0,
                    "use_speaker_boost": True
                }
            }
            
            logger.info(f"🎙️ Generating professional voice with ElevenLabs...")
            response = requests.post(url, json=data, headers=headers, timeout=60)
            
            if response.status_code == 200:
                # Save the audio file
                output_file = Path(output_path)
                output_file.parent.mkdir(parents=True, exist_ok=True)
                
                with open(output_file, 'wb') as f:
                    f.write(response.content)
                
                logger.info(f"✅ Professional voice generated: {output_path}")
                return str(output_file)
            else:
                logger.error(f"ElevenLabs API error: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            logger.error(f"Error generating ElevenLabs audio: {e}")
            return None
    
    def get_available_voices(self) -> dict:
        """Get available voices and their IDs."""
        if not self.available:
            return {}
            
        try:
            url = f"{self.base_url}/voices"
            headers = {"xi-api-key": self.api_key}
            
            response = requests.get(url, headers=headers, timeout=30)
            
            if response.status_code == 200:
                voices_data = response.json()
                voices = {}
                
                for voice in voices_data.get('voices', []):
                    name = voice.get('name', '').lower()
                    voice_id = voice.get('voice_id', '')
                    category = voice.get('category', '')
                    
                    voices[name] = {
                        'id': voice_id,
                        'category': category,
                        'description': voice.get('description', '')
                    }
                
                return voices
            else:
                logger.error(f"Failed to get voices: {response.status_code}")
                return {}
                
        except Exception as e:
            logger.error(f"Error getting voices: {e}")
            return {}

class PremiumVoiceGenerator:
    """Main interface for premium voice generation with fallbacks."""
    
    def __init__(self):
        self.elevenlabs = ElevenLabsVoice()
        self.fallback_available = True
        
        # Import gTTS as fallback
        try:
            from gtts import gTTS
            self.gtts = gTTS
        except ImportError:
            self.fallback_available = False
            logger.warning("gTTS not available as fallback")
    
    def generate_professional_audio(self, text: str, output_path: str, 
                                  voice_style: str = "professional") -> Optional[str]:
        """Generate professional audio with automatic fallback."""
        
        # Clean the text for better pronunciation
        clean_text = self._clean_text_for_speech(text)
        
        # Try ElevenLabs first (premium quality)
        if self.elevenlabs.available:
            voice_mapping = {
                "professional": "rachel",
                "energetic": "bella", 
                "authoritative": "arnold",
                "friendly": "josh",
                "warm": "sam"
            }
            
            voice_id = self.elevenlabs.voices.get(voice_mapping.get(voice_style, "rachel"))
            
            result = self.elevenlabs.generate_audio(
                clean_text, 
                output_path, 
                voice_id=voice_id,
                stability=0.8,  # More stable for travel content
                similarity_boost=0.8  # Higher quality
            )
            
            if result:
                return result
            else:
                logger.warning("ElevenLabs failed, switching to free narration fallbacks")
        
        # Fallback to enhanced free engines (gTTS, pyttsx3, silent backup)
        fallback_result = self._generate_free_fallback(clean_text, output_path)
        if fallback_result:
            return fallback_result

        logger.error("No voice generation services available")
        return None
    
    def _clean_text_for_speech(self, text: str) -> str:
        """Clean text for better speech synthesis."""
        
        # Remove emojis and special characters that cause issues
        import re
        
        # Remove emojis
        text = re.sub(r'[\U0001F600-\U0001F64F\U0001F300-\U0001F5FF\U0001F680-\U0001F6FF\U0001F1E0-\U0001F1FF\u2600-\u26FF\u2700-\u27BF]', '', text)
        
        # Fix common pronunciation issues
        replacements = {
            '&': 'and',
            '@': 'at',
            '%': 'percent',
            '$': 'dollars',
            '€': 'euros',
            '£': 'pounds',
            '!!': '!',
            '...': '.',
            '  ': ' '
        }
        
        for old, new in replacements.items():
            text = text.replace(old, new)
        
        # Remove extra whitespace
        text = ' '.join(text.split())
        
        return text.strip()
    
    def _generate_enhanced_gtts(self, text: str, output_path: str) -> Optional[str]:
        """Enhanced gTTS with better settings."""

        try:
            # Use optimized gTTS settings
            tts = self.gtts(
                text=text,
                lang='en',
                slow=False,
                tld='com'  # Use .com for better quality
            )
            
            output_file = Path(output_path)
            output_file.parent.mkdir(parents=True, exist_ok=True)
            
            tts.save(str(output_file))
            
            logger.info(f"Enhanced gTTS audio generated: {output_path}")
            return str(output_file)
            
        except Exception as e:
            logger.error(f"Enhanced gTTS failed: {e}")
            return None

    def _generate_free_fallback(self, text: str, output_path: str) -> Optional[str]:
        """Try progressively simpler (and free) narration engines."""

        # 1) Try gTTS with enhanced settings if available
        if self.fallback_available:
            gtts_result = self._generate_enhanced_gtts(text, output_path)
            if gtts_result:
                return gtts_result
            logger.warning("Enhanced gTTS fallback failed, trying offline narration")

        # 2) Try local/offline narration via TextToSpeechEngine (pyttsx3 or silence)
        try:
            output_path = Path(output_path)
            fallback_engine = TextToSpeechEngine(
                engine_type="pyttsx3",
                output_dir=str(output_path.parent)
            )
            result = fallback_engine.generate_audio(
                text,
                output_path.name,
                preferred_engines=["pyttsx3", "gtts"]
            )
            if result:
                logger.info(f"✅ Offline narration fallback generated: {result}")
                return result
        except Exception as exc:
            logger.error(f"Offline narration fallback failed: {exc}")

        return None

def create_premium_voice_generator() -> PremiumVoiceGenerator:
    """Factory function to create premium voice generator."""
    return PremiumVoiceGenerator()

# Quick test
if __name__ == "__main__":
    voice_gen = create_premium_voice_generator()
    
    print(f"🎙️ ElevenLabs Available: {voice_gen.elevenlabs.available}")
    print(f"🔄 Fallback Available: {voice_gen.fallback_available}")
    
    if voice_gen.elevenlabs.available:
        print("✅ Premium voice generation ready!")
        
        # Test with sample text
        test_text = "Welcome to your amazing European adventure! Get ready for incredible experiences!"
        
        with tempfile.NamedTemporaryFile(suffix='.mp3', delete=False) as tmp:
            result = voice_gen.generate_professional_audio(test_text, tmp.name)
            if result:
                print(f"🎵 Test audio generated: {result}")
            else:
                print("❌ Test failed")
    else:
        print("⚠️  Add ELEVENLABS_API_KEY to .env for premium voice quality")

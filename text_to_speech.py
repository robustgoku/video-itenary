"""
Text-to-Speech module for generating narration audio.
"""

from gtts import gTTS
import tempfile
import os
from pathlib import Path
from typing import Optional, List
import logging

logger = logging.getLogger(__name__)


class TextToSpeechEngine:
    """Generate audio narration from text using multiple TTS engines."""
    
    def __init__(self, engine_type: str = "gtts", output_dir: str = "temp_audio"):
        self.engine_type = engine_type.lower()
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Try pyttsx3 only if explicitly requested and available
        if self.engine_type == "pyttsx3":
            self.init_pyttsx3()
        else:
            # Default to gTTS for better compatibility
            self.engine = None
            logger.info("Using gTTS (Google Text-to-Speech) - more reliable than pyttsx3")
        
        # Voice settings
        self.voice_settings = {
            'rate': 180,  # Words per minute
            'volume': 0.9,  # Volume (0.0 to 1.0)
            'voice_id': None  # Voice ID (will be set based on available voices)
        }
    
    def init_pyttsx3(self):
        """Initialize pyttsx3 engine."""
        try:
            # Try importing pyttsx3 first
            import pyttsx3
            self.engine = pyttsx3.init()
            
            # Get available voices
            voices = self.engine.getProperty('voices')
            if voices:
                # Prefer female voice if available
                female_voices = [v for v in voices if 'female' in v.name.lower() or 'zira' in v.name.lower()]
                if female_voices:
                    self.voice_settings['voice_id'] = female_voices[0].id
                else:
                    self.voice_settings['voice_id'] = voices[0].id
            
            logger.info(f"Initialized pyttsx3 with voice: {self.voice_settings['voice_id']}")
            
        except ImportError:
            logger.warning("pyttsx3 not available, will use gTTS only")
            self.engine = None
        except Exception as e:
            logger.error(f"Failed to initialize pyttsx3: {e}")
            self.engine = None
    
    def set_voice_settings(self, rate: int = None, volume: float = None):
        """Configure voice settings."""
        if rate is not None:
            self.voice_settings['rate'] = rate
        if volume is not None:
            self.voice_settings['volume'] = volume
    
    def generate_audio_pyttsx3(self, text: str, output_path: str) -> bool:
        """Generate audio using pyttsx3 engine."""
        if not self.engine:
            return False
        
        try:
            # Apply voice settings
            self.engine.setProperty('rate', self.voice_settings['rate'])
            self.engine.setProperty('volume', self.voice_settings['volume'])
            
            if self.voice_settings['voice_id']:
                self.engine.setProperty('voice', self.voice_settings['voice_id'])
            
            # Generate audio
            self.engine.save_to_file(text, output_path)
            self.engine.runAndWait()
            
            return os.path.exists(output_path)
            
        except Exception as e:
            logger.error(f"pyttsx3 audio generation failed: {e}")
            return False
    
    def generate_audio_gtts(self, text: str, output_path: str, language: str = 'en') -> bool:
        """Generate audio using Google TTS with better quality settings."""
        try:
            # Clean up text to avoid voice cracking
            cleaned_text = text.strip()
            # Remove excessive punctuation that can cause issues
            cleaned_text = cleaned_text.replace('!!', '!').replace('..', '.')
            # Add slight pauses for better flow
            cleaned_text = cleaned_text.replace('. ', '. ').replace('! ', '! ')
            
            # Use slower speech for better quality
            tts = gTTS(text=cleaned_text, lang=language, slow=False, tld='com')
            tts.save(output_path)
            
            return os.path.exists(output_path)
            
        except Exception as e:
            logger.error(f"gTTS audio generation failed: {e}")
            return False
    
    def generate_audio(self, text: str, filename: str = None) -> Optional[str]:
        """Generate audio file from text."""
        if not text or not text.strip():
            logger.warning("Empty text provided for audio generation")
            return None
        
        # Create filename if not provided
        if not filename:
            filename = f"narration_{hash(text) % 10000}.wav"
        
        output_path = str(self.output_dir / filename)
        
        # Try the selected engine first
        success = False
        if self.engine_type == "pyttsx3":
            success = self.generate_audio_pyttsx3(text, output_path)
        elif self.engine_type == "gtts":
            # gTTS generates mp3, adjust extension
            if output_path.endswith('.wav'):
                output_path = output_path.replace('.wav', '.mp3')
            success = self.generate_audio_gtts(text, output_path)
        
        # Fallback to alternative engine if primary fails
        if not success:
            logger.warning(f"Primary engine {self.engine_type} failed, trying fallback")
            if self.engine_type == "pyttsx3" or not success:
                # Always fallback to gTTS as it's more reliable
                output_path = output_path.replace('.wav', '.mp3')
                success = self.generate_audio_gtts(text, output_path)
        
        if success:
            logger.info(f"Generated audio: {output_path}")
            return output_path
        else:
            logger.error("All TTS engines failed")
            return None
    
    def cleanup(self):
        """Clean up temporary audio files."""
        try:
            import shutil
            if self.output_dir.exists():
                shutil.rmtree(self.output_dir)
                logger.info(f"Cleaned up audio directory: {self.output_dir}")
        except Exception as e:
            logger.error(f"Error cleaning up audio files: {e}")


class ItineraryNarrationGenerator:
    """Generate narration scripts from itinerary data."""
    
    def __init__(self, tts_engine: TextToSpeechEngine = None):
        self.tts = tts_engine or TextToSpeechEngine()
    
    def create_intro_script(self, destination_count: int, trip_duration: str = None) -> str:
        """Create introduction script."""
        script = "Welcome to your personalized travel itinerary video! "
        
        if destination_count == 1:
            script += "We'll be exploring one amazing destination. "
        else:
            script += f"We'll be exploring {destination_count} exciting destinations. "
        
        if trip_duration:
            script += f"Your trip spans {trip_duration}. "
        
        script += "Let's dive into your adventure!"
        
        return script
    
    def create_flight_script(self, flight_info) -> str:
        """Create script for flight information."""
        script = f"Your flight {flight_info.flight_number or 'departure'} "
        
        if flight_info.airline:
            script += f"with {flight_info.airline} "
        
        if flight_info.departure_city and flight_info.arrival_city:
            script += f"takes you from {flight_info.departure_city} to {flight_info.arrival_city}. "
        elif flight_info.departure_airport and flight_info.arrival_airport:
            script += f"departs from {flight_info.departure_airport} and arrives at {flight_info.arrival_airport}. "
        
        if flight_info.departure_time:
            script += f"Departure is scheduled for {flight_info.departure_time}. "
        
        return script
    
    def create_hotel_script(self, hotel_info) -> str:
        """Create script for hotel information."""
        script = f"You'll be staying at {hotel_info.name or 'your selected hotel'}. "
        
        if hotel_info.city:
            script += f"This accommodation is located in {hotel_info.city}. "
        
        if hotel_info.check_in_date and hotel_info.check_out_date:
            script += f"Your stay is from {hotel_info.check_in_date} to {hotel_info.check_out_date}. "
        elif hotel_info.check_in_date:
            script += f"Check-in is on {hotel_info.check_in_date}. "
        
        return script
    
    def create_destination_script(self, destination: str) -> str:
        """Create script for destination information."""
        return f"Next, we'll explore the beautiful destination of {destination}. This location offers incredible experiences and unforgettable memories waiting to be made. "
    
    def create_conclusion_script(self) -> str:
        """Create conclusion script."""
        return "That completes your travel itinerary overview. Have an amazing trip, and don't forget to capture all those wonderful moments! Safe travels!"
    
    def generate_full_narration(self, itinerary_data, output_filename: str = "full_narration.wav") -> Optional[str]:
        """Generate complete narration for the itinerary."""
        script_parts = []
        
        # Introduction
        destination_count = len([
            f.departure_city or f.departure_airport or 'Unknown'
            for f in itinerary_data.flights
        ] + [
            f.arrival_city or f.arrival_airport or 'Unknown'
            for f in itinerary_data.flights
        ] + itinerary_data.destinations)
        
        script_parts.append(self.create_intro_script(destination_count))
        
        # Flight information
        for i, flight in enumerate(itinerary_data.flights):
            if i == 0:
                script_parts.append("Let's start with your flights. ")
            script_parts.append(self.create_flight_script(flight))
        
        # Hotel information
        if itinerary_data.hotels:
            script_parts.append("Now, let's look at your accommodations. ")
            for hotel in itinerary_data.hotels:
                script_parts.append(self.create_hotel_script(hotel))
        
        # Destinations
        if itinerary_data.destinations:
            for destination in itinerary_data.destinations[:5]:  # Limit to 5 destinations
                script_parts.append(self.create_destination_script(destination))
        
        # Conclusion
        script_parts.append(self.create_conclusion_script())
        
        # Combine all script parts
        full_script = " ".join(script_parts)
        
        # Generate audio
        return self.tts.generate_audio(full_script, output_filename)
    
    def generate_segment_narrations(self, itinerary_data) -> List[dict]:
        """Generate separate narration files for each itinerary segment.

        Returns a list of metadata dictionaries describing each segment so
        that visuals and audio can be synchronized later.
        """
        segments: List[dict] = []

        # Summary segment
        summary_parts = []
        if getattr(itinerary_data, "package_name", None):
            summary_parts.append(itinerary_data.package_name)
        dn_parts = []
        if getattr(itinerary_data, "total_days", None):
            dn_parts.append(f"{itinerary_data.total_days} days")
        if getattr(itinerary_data, "total_nights", None):
            dn_parts.append(f"{itinerary_data.total_nights} nights")
        if dn_parts:
            summary_parts.append(" / ".join(dn_parts))
        if itinerary_data.destinations:
            summary_parts.append(", ".join(itinerary_data.destinations))
        summary_script = " - ".join(summary_parts) if summary_parts else "Your trip summary"
        summary_audio = self.tts.generate_audio(summary_script, "summary_narration.wav")
        if summary_audio:
            segments.append({
                "type": "summary",
                "text": summary_script,
                "audio": summary_audio,
                "meta": {
                    "package_name": getattr(itinerary_data, "package_name", None),
                    "total_days": getattr(itinerary_data, "total_days", None),
                    "total_nights": getattr(itinerary_data, "total_nights", None),
                }
            })

        # Intro
        intro_script = self.create_intro_script(len(itinerary_data.destinations))
        intro_audio = self.tts.generate_audio(intro_script, "intro_narration.wav")
        if intro_audio:
            segments.append({
                "type": "intro",
                "text": intro_script,
                "audio": intro_audio
            })

        # Flights
        for i, flight in enumerate(itinerary_data.flights):
            flight_script = self.create_flight_script(flight)
            flight_audio = self.tts.generate_audio(flight_script, f"flight_{i}_narration.wav")
            if flight_audio:
                segments.append({
                    "type": "flight",
                    "text": flight_script,
                    "audio": flight_audio,
                    "meta": flight
                })

        # Hotels
        for i, hotel in enumerate(itinerary_data.hotels):
            hotel_script = self.create_hotel_script(hotel)
            hotel_audio = self.tts.generate_audio(hotel_script, f"hotel_{i}_narration.wav")
            if hotel_audio:
                segments.append({
                    "type": "hotel",
                    "text": hotel_script,
                    "audio": hotel_audio,
                    "meta": hotel
                })

        # Destinations
        for i, destination in enumerate(itinerary_data.destinations):
            day_idx = (itinerary_data.destination_days[i]
                       if i < len(itinerary_data.destination_days)
                       else i + 1)
            dest_script = self.create_destination_script(destination)
            dest_audio = self.tts.generate_audio(dest_script, f"destination_{day_idx}_narration.wav")
            if dest_audio:
                segments.append({
                    "type": "destination",
                    "text": dest_script,
                    "audio": dest_audio,
                    "meta": destination,
                    "day": day_idx
                })

        # Conclusion
        conclusion_script = self.create_conclusion_script()
        conclusion_audio = self.tts.generate_audio(conclusion_script, "conclusion_narration.wav")
        if conclusion_audio:
            segments.append({
                "type": "conclusion",
                "text": conclusion_script,
                "audio": conclusion_audio
            })

        return segments

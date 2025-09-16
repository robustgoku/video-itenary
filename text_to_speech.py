"""
Text-to-Speech module for generating narration audio.
"""

from gtts import gTTS
import tempfile
import os
from pathlib import Path
from typing import Optional, List
import wave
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

    def _create_silent_audio(self, duration: float, filename: str) -> str:
        """Create a silent audio file of ``duration`` seconds."""
        filepath = Path(self.tts.output_dir) / filename
        framerate = 16000
        nframes = int(duration * framerate)
        with wave.open(str(filepath), "w") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(framerate)
            wf.writeframes(b"\x00\x00" * nframes)
        return str(filepath)
    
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
        destination_names = [dest for _, dest in itinerary_data.destinations]
        destination_count = len([
            f.departure_city or f.departure_airport or 'Unknown'
            for f in itinerary_data.flights
        ] + [
            f.arrival_city or f.arrival_airport or 'Unknown'
            for f in itinerary_data.flights
        ] + destination_names)
        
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
            for _, destination in itinerary_data.destinations[:5]:  # Limit to 5 destinations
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
        missing_segments: List[str] = []

        # Summary/Title card
        summary_parts = []
        if itinerary_data.package_name:
            summary_parts.append(itinerary_data.package_name)
        if itinerary_data.total_days and itinerary_data.total_nights:
            summary_parts.append(f"{itinerary_data.total_days} Days / {itinerary_data.total_nights} Nights")
        summary_text = " - ".join(summary_parts) if summary_parts else "Your Trip"
        summary_audio = self.tts.generate_audio(summary_text, "summary_narration.wav")
        summary_silent = False
        if not summary_audio:
            duration = max(1.0, len(summary_text.split()) * 0.4)
            summary_audio = self._create_silent_audio(duration, "summary_narration.wav")
            summary_silent = True
            missing_segments.append("summary")
        segments.append({
            "type": "summary",
            "text": summary_text,
            "audio": summary_audio,
            "missing_narration": summary_silent
        })

        # Intro
        intro_script = self.create_intro_script(len(itinerary_data.destinations))
        intro_audio = self.tts.generate_audio(intro_script, "intro_narration.wav")
        intro_silent = False
        if not intro_audio:
            duration = max(1.0, len(intro_script.split()) * 0.4)
            intro_audio = self._create_silent_audio(duration, "intro_narration.wav")
            intro_silent = True
            missing_segments.append("intro")
        segments.append({
            "type": "intro",
            "text": intro_script,
            "audio": intro_audio,
            "missing_narration": intro_silent
        })

        # Flights
        destination_names = [dest for _, dest in itinerary_data.destinations]
        for i, flight in enumerate(itinerary_data.flights):
            # Skip spurious flights whose arrival city isn't part of the
            # detected destination list. This prevents unrelated overlays
            # (e.g., "Dubai") from appearing in videos for other trips.
            if destination_names and getattr(flight, "arrival_city", None) not in destination_names:
                continue
            flight_script = self.create_flight_script(flight)
            filename = f"flight_{i}_narration.wav"
            flight_audio = self.tts.generate_audio(flight_script, filename)
            flight_silent = False
            if not flight_audio:
                duration = max(1.0, len(flight_script.split()) * 0.4)
                flight_audio = self._create_silent_audio(duration, filename)
                flight_silent = True
                missing_segments.append(f"flight_{i}")
            segments.append({
                "type": "flight",
                "text": flight_script,
                "audio": flight_audio,
                "meta": flight,
                "missing_narration": flight_silent
            })
            
        # Hotels
        for i, hotel in enumerate(itinerary_data.hotels):
            hotel_script = self.create_hotel_script(hotel)
            filename = f"hotel_{i}_narration.wav"
            hotel_audio = self.tts.generate_audio(hotel_script, filename)
            hotel_silent = False
            if not hotel_audio:
                duration = max(1.0, len(hotel_script.split()) * 0.4)
                hotel_audio = self._create_silent_audio(duration, filename)
                hotel_silent = True
                missing_segments.append(f"hotel_{i}")
            segments.append({
                "type": "hotel",
                "text": hotel_script,
                "audio": hotel_audio,
                "meta": hotel,
                "missing_narration": hotel_silent
            })

        # Destinations
        for day, destination in sorted(itinerary_data.destinations, key=lambda x: x[0]):
            dest_script = self.create_destination_script(destination)
            filename = f"destination_{day}_narration.wav"
            dest_audio = self.tts.generate_audio(dest_script, filename)
            dest_silent = False
            if not dest_audio:
                duration = max(1.0, len(dest_script.split()) * 0.4)
                dest_audio = self._create_silent_audio(duration, filename)
                dest_silent = True
                missing_segments.append(f"destination_{i}")
            segments.append({
                "type": "destination",
                "text": dest_script,
                "audio": dest_audio,
                "meta": destination,
                "day": day
            })

        # Conclusion
        conclusion_script = self.create_conclusion_script()
        conclusion_audio = self.tts.generate_audio(conclusion_script, "conclusion_narration.wav")
        conclusion_silent = False
        if not conclusion_audio:
            duration = max(1.0, len(conclusion_script.split()) * 0.4)
            conclusion_audio = self._create_silent_audio(duration, "conclusion_narration.wav")
            conclusion_silent = True
            missing_segments.append("conclusion")
        segments.append({
            "type": "conclusion",
            "text": conclusion_script,
            "audio": conclusion_audio,
            "missing_narration": conclusion_silent
        })

        if missing_segments:
            logger.warning("Missing narration for segments: %s", ", ".join(missing_segments))

        return segments

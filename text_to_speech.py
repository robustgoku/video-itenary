"""
Text-to-Speech module for generating narration audio.
"""

from gtts import gTTS
import os
from pathlib import Path
from typing import Optional, List
import wave
import logging
from math import ceil

from destination_utils import normalize_destination_names, normalize_destination_pairs

logger = logging.getLogger(__name__)


class TextToSpeechEngine:
    """Generate audio narration from text using multiple TTS engines."""
    
    def __init__(self, engine_type: str = "gtts", output_dir: str = "temp_audio"):
        self.engine_type = engine_type.lower()
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

        # Track availability of engines
        self.pyttsx3_engine = None
        self.pyttsx3_available = False

        # Initialize requested engine first
        if self.engine_type == "pyttsx3":
            self.pyttsx3_engine = self.init_pyttsx3()
            if not self.pyttsx3_engine:
                logger.warning("pyttsx3 initialization failed, will rely on other engines")
        else:
            logger.info("Using gTTS (Google Text-to-Speech) by default")
            # Prepare pyttsx3 as potential fallback without failing loudly
            self.pyttsx3_engine = self.init_pyttsx3()

        self.pyttsx3_available = self.pyttsx3_engine is not None

        # Voice settings shared across engines
        self.voice_settings = {
            'rate': 180,  # Words per minute
            'volume': 0.9,  # Volume (0.0 to 1.0)
            'voice_id': None  # Voice ID (will be set based on available voices)
        }

    def init_pyttsx3(self):
        """Initialize pyttsx3 engine."""
        try:
            import pyttsx3
            engine = pyttsx3.init()

            voices = engine.getProperty('voices')
            if voices:
                female_voices = [v for v in voices if 'female' in v.name.lower() or 'zira' in v.name.lower()]
                selected_voice = female_voices[0] if female_voices else voices[0]
                self.voice_settings['voice_id'] = selected_voice.id

            logger.info("Initialized pyttsx3 for offline narration fallback")
            return engine

        except ImportError:
            logger.info("pyttsx3 not installed - offline narration fallback unavailable")
            return None
        except Exception as e:
            logger.warning(f"Failed to initialize pyttsx3: {e}")
            return None
    
    def set_voice_settings(self, rate: int = None, volume: float = None):
        """Configure voice settings."""
        if rate is not None:
            self.voice_settings['rate'] = rate
        if volume is not None:
            self.voice_settings['volume'] = volume
    
    def generate_audio_pyttsx3(self, text: str, output_path: str) -> bool:
        """Generate audio using pyttsx3 engine."""
        engine = self.pyttsx3_engine
        if not engine:
            return False

        try:
            # Apply voice settings
            engine.setProperty('rate', self.voice_settings['rate'])
            engine.setProperty('volume', self.voice_settings['volume'])

            if self.voice_settings['voice_id']:
                engine.setProperty('voice', self.voice_settings['voice_id'])

            engine.save_to_file(text, output_path)
            engine.runAndWait()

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
    
    def generate_audio(self, text: str, filename: str = None,
                       preferred_engines: Optional[List[str]] = None) -> Optional[str]:
        """Generate audio file from text."""
        if not text or not text.strip():
            logger.warning("Empty text provided for audio generation")
            return None

        # Create filename if not provided
        if not filename:
            filename = f"narration_{hash(text) % 10000}.wav"

        base_name = Path(filename).stem

        engine_order = self._build_engine_order(preferred_engines)

        for engine_name in engine_order:
            engine_path = self._build_engine_output_path(base_name, engine_name)

            if engine_name == "gtts":
                success = self.generate_audio_gtts(text, engine_path)
            elif engine_name == "pyttsx3":
                success = self.generate_audio_pyttsx3(text, engine_path)
            else:
                success = False

            if success:
                logger.info(f"Generated audio using {engine_name}: {engine_path}")
                return engine_path

            logger.warning(f"{engine_name} TTS failed, trying next fallback")

        # Final fallback: create silent audio so the pipeline can continue
        silent_duration = self._estimate_speech_duration(text)
        silent_path = self._build_engine_output_path(base_name, "silence")
        if self._create_silent_audio_file(silent_path, silent_duration):
            logger.warning(f"Generated silent audio fallback: {silent_path}")
            return silent_path

        logger.error("All TTS engines and silent fallback failed")
        return None

    def _build_engine_order(self, preferred_engines: Optional[List[str]]) -> List[str]:
        """Determine the order of engines to try based on availability."""
        order: List[str] = []
        base_preference = preferred_engines or [self.engine_type]

        for engine_name in base_preference:
            engine = engine_name.lower()
            if engine == "gtts" and "gtts" not in order:
                order.append("gtts")
            elif engine == "pyttsx3" and self.pyttsx3_available and "pyttsx3" not in order:
                order.append("pyttsx3")

        if "gtts" not in order:
            order.append("gtts")
        if self.pyttsx3_available and "pyttsx3" not in order:
            order.append("pyttsx3")

        return order

    def _build_engine_output_path(self, base_name: str, engine_name: str) -> str:
        """Return an appropriate file path for the engine output."""
        if engine_name == "gtts":
            filename = f"{base_name}.mp3"
        elif engine_name == "pyttsx3":
            filename = f"{base_name}.wav"
        else:
            filename = f"{base_name}_silence.wav"
        return str(self.output_dir / filename)

    def _estimate_speech_duration(self, text: str) -> float:
        """Estimate speech duration to size silent fallbacks appropriately."""
        words = max(len(text.split()), 1)
        words_per_minute = 160
        estimated_seconds = (words / words_per_minute) * 60.0
        return max(1.5, round(estimated_seconds, 2))

    def _create_silent_audio_file(self, output_path: str, duration: float) -> bool:
        """Create a silent WAV file when no TTS engines are available."""
        try:
            framerate = 16000
            frames = int(ceil(duration * framerate))
            path = Path(output_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            with wave.open(str(path), "w") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(framerate)
                wf.writeframes(b"\x00\x00" * frames)
            return True
        except Exception as exc:
            logger.error(f"Failed to create silent audio fallback: {exc}")
            return False
    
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

    def _destination_pairs(self, itinerary_data) -> List[tuple]:
        """Return normalized ``(day, name)`` destination tuples."""
        return normalize_destination_pairs(getattr(itinerary_data, "destinations", []))

    def _destination_names(self, itinerary_data) -> List[str]:
        """Return cleaned destination names preserving order."""
        return [name for _, name in self._destination_pairs(itinerary_data)]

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
        destination_pairs = self._destination_pairs(itinerary_data)
        destination_names = [dest for _, dest in destination_pairs]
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
        if destination_pairs:
            for _, destination in destination_pairs[:5]:  # Limit to 5 destinations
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
        destination_pairs = self._destination_pairs(itinerary_data)
        intro_script = self.create_intro_script(len(destination_pairs))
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
        destination_names = [dest for _, dest in destination_pairs]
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
        for day, destination in sorted(destination_pairs, key=lambda x: x[0]):
            dest_script = self.create_destination_script(destination)
            filename = f"destination_{day}_narration.wav"
            dest_audio = self.tts.generate_audio(dest_script, filename)
            dest_silent = False
            if not dest_audio:
                duration = max(1.0, len(dest_script.split()) * 0.4)
                dest_audio = self._create_silent_audio(duration, filename)
                dest_silent = True
                missing_segments.append(f"destination_{day}")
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

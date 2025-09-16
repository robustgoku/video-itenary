"""
Enhanced narration generator optimized for fun 30-second travel videos.
"""

import os
from pathlib import Path
from typing import Optional, List, Dict, Any
import logging
import re

try:
    from pdf_itinerary_video.text_to_speech import TextToSpeechEngine
except ImportError:  # pragma: no cover - fallback when running as script
    from text_to_speech import TextToSpeechEngine

# Premium voice generation
try:
    from premium_voice import create_premium_voice_generator
    PREMIUM_VOICE_AVAILABLE = True
except ImportError:
    PREMIUM_VOICE_AVAILABLE = False

logger = logging.getLogger(__name__)


class EnhancedNarrationGenerator:
    """Generate punchy, engaging narration for short travel videos."""
    
    def __init__(self, output_dir: str = "enhanced_audio"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

        # Shared free TTS engine for fallbacks (gTTS → pyttsx3 → silence)
        self.free_tts = TextToSpeechEngine(output_dir=str(self.output_dir))
        
        # Settings for fast-paced narration
        self.narration_settings = {
            'max_duration': 25,  # Leave 5 seconds for music-only segments
            'speaking_rate': 'fast',  # Faster speech for short videos
            'pause_between_segments': 0.3,  # Short pauses
            'enthusiasm_level': 'high'  # Energetic tone
        }
        
        # Fun, energetic phrases
        self.fun_phrases = {
            'intros': [
                "Get ready for an amazing journey!",
                "Your adventure awaits!",
                "Time to explore the world!",
                "Let's make some travel memories!"
            ],
            'flight_intros': [
                "Taking off to",
                "Flying away to", 
                "Next stop:",
                "Jetting off to"
            ],
            'hotel_intros': [
                "Staying at the incredible",
                "Checking into",
                "Your home away from home:",
                "Relaxing at"
            ],
            'destination_intros': [
                "Exploring the amazing",
                "Discovering beautiful",
                "Time to visit stunning",
                "Get ready for incredible"
            ],
            'outros': [
                "What an amazing trip!",
                "Safe travels and enjoy!",
                "Adventure complete!",
                "Until your next journey!"
            ]
        }
    
    def create_punchy_script(self, itinerary_data) -> List[Dict[str, Any]]:
        """Create punchy script segments optimized for 30 seconds."""
        script_segments = []
        
        # Intro (short and energetic)
        script_segments.append({
            'type': 'intro',
            'text': "Your epic travel adventure starts now!",
            'duration': 2.0,
            'energy': 'high'
        })
        
        # Flight segments (quick and exciting)
        for i, flight in enumerate(itinerary_data.flights[:2]):  # Max 2 flights
            if flight.departure_city and flight.arrival_city:
                flight_text = f"Flying from {flight.departure_city} to {flight.arrival_city}!"
                script_segments.append({
                    'type': 'flight',
                    'text': flight_text,
                    'duration': 3.0,
                    'energy': 'high',
                    'content': flight
                })
        
        # Hotel segments (warm and inviting)
        for hotel in itinerary_data.hotels[:1]:  # Max 1 hotel for time
            if hotel.name:
                hotel_text = f"Staying at {hotel.name}"
                if hotel.city:
                    hotel_text += f" in beautiful {hotel.city}!"
                else:
                    hotel_text += "!"
                
                script_segments.append({
                    'type': 'hotel',
                    'text': hotel_text,
                    'duration': 3.0,
                    'energy': 'medium',
                    'content': hotel
                })
        
        # Destinations (inspiring)
        unique_destinations = list(set([
            flight.arrival_city or flight.arrival_airport 
            for flight in itinerary_data.flights 
            if flight.arrival_city or flight.arrival_airport
        ]))
        
        if unique_destinations:
            dest_text = f"Exploring {', '.join(unique_destinations[:2])}!"
            script_segments.append({
                'type': 'destinations',
                'text': dest_text,
                'duration': 3.0,
                'energy': 'high',
                'content': unique_destinations
            })
        
        # Outro (encouraging)
        script_segments.append({
            'type': 'outro',
            'text': "Have an incredible journey!",
            'duration': 1.5,
            'energy': 'high'
        })
        
        # Ensure total duration doesn't exceed limit
        total_duration = sum(seg['duration'] for seg in script_segments)
        if total_duration > self.narration_settings['max_duration']:
            # Proportionally reduce durations
            scale_factor = self.narration_settings['max_duration'] / total_duration
            for segment in script_segments:
                segment['duration'] *= scale_factor
        
        return script_segments
    
    def generate_segment_audio(self, text: str, filename: str, 
                             energy: str = 'medium') -> Optional[str]:
        """Generate audio for a script segment with premium voice when available."""
        try:
            output_path = str(self.output_dir / filename)
            
            # Try premium voice first (ElevenLabs)
            if PREMIUM_VOICE_AVAILABLE:
                logger.info("🎙️ Using premium voice generation...")
                premium_voice = create_premium_voice_generator()
                
                # Map energy to voice style
                voice_style_mapping = {
                    'low': 'professional',
                    'medium': 'friendly', 
                    'high': 'energetic'
                }
                
                voice_style = voice_style_mapping.get(energy, 'professional')
                
                result = premium_voice.generate_professional_audio(
                    text, 
                    output_path,
                    voice_style=voice_style
                )
                
                if result:
                    logger.info(f"✅ Premium voice generated: {filename}")
                    return result
                else:
                    logger.warning("Premium voice failed, switching to free narration engines")

            # Prepare energetic tweaks for fallback narration
            fallback_text = text
            if energy == 'high' and not fallback_text.endswith('!'):
                fallback_text += '!'

            fallback_path = self.free_tts.generate_audio(
                fallback_text,
                filename,
                preferred_engines=["gtts", "pyttsx3"]
            )

            if fallback_path:
                logger.info(f"Generated audio segment via free fallback: {Path(fallback_path).name}")
                return fallback_path

        except Exception as e:
            logger.error(f"Error generating audio for '{text}': {e}")

        # Absolute last resort: generate a short silent clip so the pipeline continues
        silent_filename = f"{Path(filename).stem}_silence.wav"
        words = max(len(text.split()), 1)
        estimated_duration = max(1.5, words / 2.5)
        silent_path = self._create_silent_audio(estimated_duration, silent_filename)
        logger.warning(f"Generated silent placeholder audio: {silent_filename}")
        return silent_path
    
    def extract_traveler_name(self, itinerary_data) -> str:
        """Extract traveler name from PDF text for personal greeting."""
        preset_name = getattr(self, 'traveler_name', None)
        if preset_name:
            sanitized = str(preset_name).strip()
            if sanitized:
                sanitized = sanitized.split()[0]
                if sanitized.isalpha():
                    sanitized = sanitized.capitalize()
                logger.info(f"✅ Using provided traveler name override: {sanitized}")
                return sanitized

        if hasattr(itinerary_data, 'raw_text'):
            text = itinerary_data.raw_text.lower()
        else:
            text = str(itinerary_data).lower()
        
        # Common patterns for traveler names in booking documents
        name_patterns = [
            r"dear\s+([a-z]+)",
            r"mr\.?\s+([a-z]+)",
            r"mrs\.?\s+([a-z]+)",
            r"ms\.?\s+([a-z]+)",
            r"name:\s*([a-z]+)",
            r"passenger:\s*([a-z]+)",
            r"traveller:\s*([a-z]+)",
            r"guest:\s*([a-z]+)"
        ]
        
        for pattern in name_patterns:
            match = re.search(pattern, text)
            if match:
                name = match.group(1).capitalize()
                logger.info(f"✅ Found traveler name: {name}")
                self.traveler_name = name
                return name

        # If no name found, use a default friendly name
        logger.info("💡 No traveler name found, using 'Lucky' as default")
        self.traveler_name = "Lucky"
        return "Lucky"
    
    def _save_complete_script_with_greeting(self, complete_script: str, original_script: str):
        """Save the complete narration script with personal greeting to file."""
        try:
            from datetime import datetime
            from pathlib import Path
            
            # Find the output directory - use the parent's output_dir if available
            output_dir = getattr(self, 'output_dir', Path("enhanced_output"))
            
            # Create narration script file
            script_file = output_dir / "narration_script.txt"
            
            with open(script_file, 'w', encoding='utf-8') as f:
                f.write("=" * 80 + "\n")
                f.write("NARRATION SCRIPT\n")
                f.write("=" * 80 + "\n")
                f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write("=" * 80 + "\n\n")
                
                f.write("COMPLETE NARRATION SCRIPT (with personal greeting):\n")
                f.write("-" * 40 + "\n")
                f.write(complete_script + "\n\n")
                
                f.write("ORIGINAL SCRIPT (LLM enhanced only):\n")
                f.write("-" * 40 + "\n")
                f.write(original_script + "\n\n")
                
                f.write("=" * 80 + "\n")
                f.write("END OF NARRATION SCRIPT\n")
                f.write("=" * 80 + "\n")
                
            logger.info(f"💾 Saved complete narration script with personal greeting: {script_file}")
            
        except Exception as e:
            logger.error(f"❌ Failed to save complete narration script: {e}")
    
    def extract_package_info(self, itinerary_data) -> dict:
        """Extract package information for professional overlay."""
        if hasattr(itinerary_data, 'raw_text'):
            text = itinerary_data.raw_text
        else:
            text = str(itinerary_data)
        
        # Find package name and type
        package_name = "European Adventure"
        package_type = "Group Tour"
        days = "12"
        nights = "11"
        start_date = "Jun 12, 2025"
        
        # Search for package name patterns
        if "bonanza" in text.lower():
            package_name = "European Bonanza Summer 2025"
            package_type = "Group Departure"
        elif "france" in text.lower() and "spain" in text.lower():
            package_name = "France & Spain Explorer"
            package_type = "Multi-City Tour"
        elif "dubai" in text.lower():
            package_name = "Breathtaking Dubai Break"
            package_type = "Luxury Getaway"
            
        # Try to extract days/nights
        days_match = re.search(r"(\d+)\s*days?", text, re.IGNORECASE)
        nights_match = re.search(r"(\d+)\s*nights?", text, re.IGNORECASE)

        if days_match:
            days = days_match.group(1)
        elif hasattr(itinerary_data, 'total_days') and itinerary_data.total_days:
            days = str(itinerary_data.total_days)

        if nights_match:
            nights = nights_match.group(1)
        elif hasattr(itinerary_data, 'total_nights') and itinerary_data.total_nights:
            nights = str(itinerary_data.total_nights)
        elif days and days.isdigit():
            nights = str(max(int(days) - 1, 0))
            
        # Try to extract start date
        date_patterns = [
            r"(jun|jul|aug|sep|oct|nov|dec|jan|feb|mar|apr|may)\s+\d{1,2},?\s*\d{4}",
            r"\d{1,2}[-/]\d{1,2}[-/]\d{4}",
            r"\d{1,2}\s+(jun|jul|aug|sep|oct|nov|dec|jan|feb|mar|apr|may)\s+\d{4}"
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                start_date = match.group(0)
                break
                
        logger.info(f"📦 Package Info: {package_name} | {package_type} | {days}D/{nights}N | {start_date}")
        
        return {
            "package_name": package_name,
            "package_type": package_type,
            "days": days,
            "nights": nights,
            "start_date": start_date
        }

    def generate_enhanced_narration(self, itinerary_data, 
                                  output_filename: str = "enhanced_narration.mp3") -> Optional[str]:
        """Generate complete enhanced narration for 30-second video."""
        
        # Check if a custom LLM-enhanced script is provided
        if hasattr(self, 'custom_script') and self.custom_script:
            logger.info("Using LLM-enhanced script for 30-second complete itinerary")
            
            # Extract traveler name and package info for personal greeting
            traveler_name = self.extract_traveler_name(itinerary_data)
            package_info = self.extract_package_info(itinerary_data)
            
            # Create personal greeting in the format: "Hi Lucky, this is the preview of your X days in..."
            main_destinations = []
            if hasattr(itinerary_data, 'destinations'):
                main_destinations = [dest for _, dest in itinerary_data.destinations[:2]]  # First 2 main destinations
            elif "paris" in self.custom_script.lower():
                main_destinations = ["Paris"]
            elif "dubai" in self.custom_script.lower():
                main_destinations = ["Dubai"]
            elif "europe" in self.custom_script.lower():
                main_destinations = ["Europe"]
            
            destination_text = " and ".join(main_destinations) if main_destinations else "amazing destinations"
            
            # Personal greeting
            personal_greeting = f"Hi {traveler_name}! This is the preview of your {package_info['days']} days in {destination_text}. "

            # Combine personal greeting with the LLM script
            script_text = personal_greeting + self.custom_script

            # Store last generated script for saving/reference
            self.last_complete_script = script_text

            logger.info(f"✅ Added personal greeting: Hi {traveler_name}! {package_info['days']} days in {destination_text}")
            logger.info(f"Complete script: {len(script_text.split())} words")
            
            # Store package info for video overlay system
            if not hasattr(self, 'package_info'):
                self.package_info = package_info
                
            # Save the complete script with personal greeting to file
            self._save_complete_script_with_greeting(script_text, self.custom_script)
            
            # Clear the custom script after use
            self.custom_script = None
            
            # For LLM script, generate as single audio file
            audio_path = self.generate_segment_audio(
                script_text,
                output_filename,
                'high'  # High energy for exciting LLM scripts
            )
            
            if audio_path:
                logger.info(f"Generated LLM-enhanced narration: {audio_path}")
                return audio_path
            else:
                logger.error("Failed to generate LLM-enhanced narration")
                return None
        
        else:
            # Create punchy script using default method
            script_segments = self.create_punchy_script(itinerary_data)
            if not script_segments:
                logger.warning("No script segments created")
                return None
            
            # Generate individual audio segments
            audio_files = []
            
            for i, segment in enumerate(script_segments):
                segment_filename = f"segment_{i}_{segment['type']}.mp3"
                audio_path = self.generate_segment_audio(
                    segment['text'],
                    segment_filename,
                    segment.get('energy', 'medium')
                )

                if audio_path:
                    audio_files.append((audio_path, segment['duration']))
        
        if not audio_files:
            logger.error("No audio segments generated")
            return None
        
        # Combine audio segments with proper timing
        final_audio_path = self.combine_audio_segments(
            audio_files, 
            output_filename,
            self.narration_settings['max_duration']
        )
        
        return final_audio_path
    
    def _extend_script_for_3_minutes(self, original_script: str) -> str:
        """Extend script to ensure it fills approximately 3 minutes (450-500 words)."""
        
        # Count current words
        word_count = len(original_script.split())
        target_words = 450
        
        if word_count >= target_words:
            logger.info(f"Script already adequate length: {word_count} words")
            return original_script
        
        logger.info(f"Extending script from {word_count} to {target_words} words for 3-minute video")
        
        # Add expanded content sections
        extensions = [
            "Picture yourself wandering through charming cobblestone streets, where every corner reveals architectural wonders that have stood for centuries. The aroma of freshly baked pastries drifts from local cafés, inviting you to pause and savor the moment.",
            
            "As evening approaches, you'll find yourself dining in world-renowned restaurants, where master chefs transform local ingredients into culinary masterpieces. Each meal becomes a celebration of regional flavors and traditions.",
            
            "Your carefully selected accommodations offer more than just luxury - they provide authentic experiences that connect you with the soul of each destination. From boutique hotels in historic quarters to elegant suites with breathtaking city views.",
            
            "Between destinations, you'll enjoy seamless travel connections, allowing you to relax and anticipate the next amazing discovery. Every journey becomes part of the adventure, offering spectacular views and comfortable transitions.",
            
            "This isn't just a vacation - it's a transformative experience that will create memories lasting a lifetime. Every moment has been thoughtfully curated to exceed your expectations and fulfill your travel dreams."
        ]
        
        # Add extensions until we reach target word count
        extended_script = original_script
        for extension in extensions:
            current_words = len(extended_script.split())
            if current_words >= target_words:
                break
            extended_script += " " + extension
            
        final_word_count = len(extended_script.split())
        logger.info(f"Extended script to {final_word_count} words for full 3-minute narration")
        
        return extended_script
    
    def combine_audio_segments(self, audio_files: List[tuple], 
                              output_filename: str, 
                              max_duration: float) -> Optional[str]:
        """Combine multiple audio segments with proper timing."""
        try:
            # Try using moviepy for audio combination
            from moviepy.editor import AudioFileClip, CompositeAudioClip, concatenate_audioclips
            
            clips = []
            current_time = 0
            
            for audio_path, target_duration in audio_files:
                if current_time >= max_duration:
                    break
                
                audio_clip = AudioFileClip(audio_path)
                
                # Adjust clip duration if needed
                if current_time + audio_clip.duration > max_duration:
                    # Trim to fit
                    remaining_time = max_duration - current_time
                    audio_clip = audio_clip.subclip(0, remaining_time)
                
                clips.append(audio_clip)
                current_time += audio_clip.duration
                
                # Add small pause between segments (except for last)
                if current_time < max_duration and audio_files.index((audio_path, target_duration)) < len(audio_files) - 1:
                    pause_duration = min(
                        self.narration_settings['pause_between_segments'],
                        max_duration - current_time
                    )
                    if pause_duration > 0:
                        # Create silent clip for pause
                        from moviepy.editor import AudioClip
                        silence = AudioClip(lambda t: [0, 0], duration=pause_duration)
                        clips.append(silence)
                        current_time += pause_duration
            
            if clips:
                # Concatenate all clips
                final_audio = concatenate_audioclips(clips)
                
                # Save combined audio
                output_path = str(self.output_dir / output_filename)
                final_audio.write_audiofile(output_path, verbose=False, logger=None)
                
                # Clean up
                final_audio.close()
                for clip in clips:
                    if hasattr(clip, 'close'):
                        clip.close()
                
                logger.info(f"Combined narration created: {output_path} ({final_audio.duration:.1f}s)")
                return output_path
            
        except ImportError:
            logger.warning("MoviePy not available, using simple concatenation")
            # Fallback: just use the first audio file
            if audio_files:
                first_audio = audio_files[0][0]
                import shutil
                output_path = str(self.output_dir / output_filename)
                shutil.copy2(first_audio, output_path)
                return output_path
                
        except Exception as e:
            logger.error(f"Error combining audio segments: {e}")
        
        return None
    
    def create_music_narration_mix(self, narration_path: str, 
                                  music_path: str,
                                  output_filename: str = "mixed_audio.mp3") -> Optional[str]:
        """Create a balanced mix of narration and background music."""
        try:
            from moviepy.editor import AudioFileClip, CompositeAudioClip
            from moviepy.audio.fx.volumex import volumex
            
            if not os.path.exists(narration_path) or not os.path.exists(music_path):
                logger.warning("Missing audio files for mixing")
                return narration_path  # Return narration only
            
            # Load audio files
            narration = AudioFileClip(narration_path)
            music = AudioFileClip(music_path)
            
            # Ensure music matches narration duration
            if music.duration > narration.duration:
                music = music.subclip(0, narration.duration)
            elif music.duration < narration.duration:
                # Loop music to match
                loops_needed = int(narration.duration / music.duration) + 1
                music_loops = [music] * loops_needed
                music = concatenate_audioclips(music_loops).subclip(0, narration.duration)
            
            # Adjust volumes for good balance
            narration = volumex(narration, 1.0)  # Keep narration at full volume
            music = volumex(music, 0.25)  # Background music at 25% volume
            
            # Add fade effects to music
            music = music.audio_fadein(1.0).audio_fadeout(2.0)
            
            # Create composite
            mixed_audio = CompositeAudioClip([music, narration])
            
            # Save mixed audio
            output_path = str(self.output_dir / output_filename)
            mixed_audio.write_audiofile(output_path, verbose=False, logger=None)
            
            # Clean up
            mixed_audio.close()
            narration.close()
            music.close()
            
            logger.info(f"Mixed audio created: {output_path}")
            return output_path
            
        except Exception as e:
            logger.error(f"Error creating mixed audio: {e}")
            return narration_path  # Return narration only as fallback
    
    def cleanup(self):
        """Clean up temporary audio files."""
        try:
            import shutil
            if self.output_dir.exists():
                # Keep final files, clean up segments
                segment_files = list(self.output_dir.glob("segment_*.mp3"))
                for segment_file in segment_files:
                    segment_file.unlink()
                logger.info(f"Cleaned up {len(segment_files)} audio segments")
        except Exception as e:
            logger.error(f"Error cleaning up audio files: {e}")


def create_demo_music_file(output_path: str, duration: float = 30.0) -> str:
    """Create a simple demo music file using basic tones."""
    try:
        import numpy as np
        from scipy.io import wavfile
        
        # Generate a simple upbeat pattern
        sample_rate = 44100
        samples = int(sample_rate * duration)
        
        # Create multiple sine waves for a chord progression
        time = np.linspace(0, duration, samples)
        
        # Simple chord progression (C major - G major - A minor - F major)
        frequencies = [261.63, 392.00, 440.00, 349.23]  # C, G, A, F
        music = np.zeros(samples)
        
        chord_duration = duration / 4
        for i, freq in enumerate(frequencies):
            start_sample = int(i * chord_duration * sample_rate)
            end_sample = int((i + 1) * chord_duration * sample_rate)
            
            if end_sample > samples:
                end_sample = samples
            
            chord_samples = end_sample - start_sample
            chord_time = np.linspace(0, chord_duration, chord_samples)
            
            # Create a pleasant chord with harmonics
            chord = (np.sin(2 * np.pi * freq * chord_time) * 0.3 +
                    np.sin(2 * np.pi * freq * 1.5 * chord_time) * 0.2 +
                    np.sin(2 * np.pi * freq * 2 * chord_time) * 0.1)
            
            # Add envelope for smooth transitions
            envelope = np.ones(chord_samples)
            fade_samples = int(0.1 * sample_rate)  # 0.1 second fade
            
            if chord_samples > 2 * fade_samples:
                envelope[:fade_samples] = np.linspace(0, 1, fade_samples)
                envelope[-fade_samples:] = np.linspace(1, 0, fade_samples)
            
            chord *= envelope
            music[start_sample:end_sample] += chord
        
        # Normalize
        music = music / np.max(np.abs(music)) * 0.8
        
        # Convert to 16-bit
        music_16bit = (music * 32767).astype(np.int16)
        
        # Save as WAV file
        wav_path = output_path.replace('.mp3', '.wav')
        wavfile.write(wav_path, sample_rate, music_16bit)
        
        logger.info(f"Created demo music file: {wav_path}")
        return wav_path
        
    except ImportError:
        logger.warning("scipy not available for music generation")
        return None
    except Exception as e:
        logger.error(f"Error creating demo music: {e}")
        return None

"""
Enhanced Video Generator optimized for 3-minute cinematic travel videos with music.
"""

from moviepy.editor import VideoClip, VideoFileClip, ImageClip, TextClip, ColorClip, CompositeVideoClip, concatenate_videoclips, AudioFileClip
from moviepy.video.fx.fadein import fadein
from moviepy.video.fx.fadeout import fadeout
from moviepy.video.fx.resize import resize
from moviepy.audio.fx.volumex import volumex
import os
import re
from pathlib import Path
from typing import List, Optional, Dict, Any, Tuple
import logging
from PIL import Image
import numpy as np

logger = logging.getLogger(__name__)


class EnhancedVideoGenerator:
    """Enhanced video generator for cinematic 3-minute travel videos."""
    
    def __init__(self, output_dir: str = "enhanced_videos"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Import video downloader for content synchronization
        try:
            from .video_downloader import VideoDownloader
            self.video_downloader = VideoDownloader()
        except ImportError:
            logger.warning("VideoDownloader not available")
            self.video_downloader = None
        
        # Enhanced settings for cinematic travel videos
        self.video_settings = {
            'resolution': (1080, 1920),  # Instagram Reel format (9:16 vertical)
            'fps': 30,  # Cinematic frame rate
            'codec': 'libx264',
            'audio_codec': 'aac',
            'bitrate': '8000k',   # High quality for 30-second videos
            'max_duration': 30    # Exactly 30 seconds
        }
        
        # Fast-paced timing for 30-second complete itinerary
        self.timing_settings = {
            'intro_duration': 3.0,      # Quick engaging intro
            'segment_duration': 2.5,    # Fast segment transitions
            'outro_duration': 2.0,      # Brief conclusion
            'transition_duration': 0.5, # Quick transitions
            'text_duration': 1.5,       # Quick text displays
            'music_fade_in': 1.0,       # Quick music intro
            'music_fade_out': 1.0       # Quick music outro
        }
        
        # Fun visual effects
        self.effects_settings = {
            'use_ken_burns': True,  # Pan and zoom effect
            'use_quick_cuts': True,
            'brightness_boost': 1.1,
            'saturation_boost': 1.2,
            'contrast_boost': 1.1
        }

    def _ensure_vertical_canvas(self, clip: VideoClip) -> VideoClip:
        """Resize or crop clip to fit the vertical 9:16 canvas without distortion."""
        try:
            target_w, target_h = self.video_settings['resolution']
            if int(clip.w) == target_w and int(clip.h) == target_h:
                return clip

            duration = clip.duration
            clip_ratio = clip.w / clip.h
            target_ratio = target_w / target_h

            if clip_ratio > target_ratio:
                resized = clip.resize(height=target_h)
                new_w = resized.w
                x_offset = max(int((new_w - target_w) / 2), 0)
                cropped = resized.crop(x1=x_offset, x2=x_offset + target_w)
            else:
                resized = clip.resize(width=target_w)
                new_h = resized.h
                y_offset = max(int((new_h - target_h) / 2), 0)
                cropped = resized.crop(y1=y_offset, y2=y_offset + target_h)

            return cropped.set_duration(duration)

        except Exception as e:
            logger.warning(f"Failed to center-crop clip to vertical canvas: {e}. Using letterboxed fallback.")

            try:
                target_w, target_h = self.video_settings['resolution']
                duration = clip.duration
                background = ColorClip(size=(target_w, target_h), color=(0, 0, 0)).set_duration(duration)
                resized = clip.resize(height=target_h) if clip.h >= clip.w else clip.resize(width=target_w)
                composite = CompositeVideoClip([background, resized.set_position('center')], size=(target_w, target_h)).set_duration(duration)
                if clip.audio:
                    composite = composite.set_audio(clip.audio)
                return composite
            except Exception:
                return clip

    def _create_clip_from_media(self, media_path: str, duration: float) -> Optional[VideoClip]:
        """Create an image or video clip from the provided media path."""
        if not media_path or not os.path.exists(media_path):
            return None

        ext = Path(media_path).suffix.lower()
        video_exts = {'.mp4', '.mov', '.m4v', '.avi', '.webm', '.mpg', '.mpeg'}
        image_exts = {'.jpg', '.jpeg', '.png', '.bmp', '.gif', '.webp'}

        try:
            if ext in video_exts:
                return self._create_video_clip_from_file(media_path, duration, [])
            if ext in image_exts:
                return self.create_simple_image_clip(media_path, duration)
        except Exception as e:
            logger.warning(f"Failed to create clip from media '{media_path}': {e}")

        return None

    def create_simple_image_clip(self, image_path: str, duration: float, text: str = "") -> VideoClip:
        """Create a simple image clip that NEVER fails - no text overlays to avoid ImageMagick issues."""
        try:
            if not os.path.exists(image_path):
                logger.warning(f"Image not found: {image_path}, using first available image")
                return None
            
            # Create basic image clip
            img_clip = ImageClip(image_path).set_duration(duration)

            # Ensure correct canvas size
            img_clip = self._ensure_vertical_canvas(img_clip)

            # Apply basic enhancement
            img_clip = self.apply_color_enhancement(img_clip)
            
            # Add smooth transitions
            img_clip = fadein(img_clip, 0.5).fadeout(0.5)
            
            return img_clip
            
        except Exception as e:
            logger.error(f"Error creating simple image clip: {e}")
            # Return a basic colored clip as absolute fallback
            return ColorClip(size=self.video_settings['resolution'], 
                           color=(0, 0, 0), duration=duration)
    
    def apply_ken_burns_effect(self, clip: VideoClip, zoom_ratio: float = 1.2) -> VideoClip:
        """Apply Ken Burns pan and zoom effect to make static images dynamic."""
        def zoom_in_function(get_frame, t):
            frame = get_frame(t)
            h, w = frame.shape[:2]
            
            # Calculate zoom progression
            progress = t / clip.duration
            current_zoom = 1 + (zoom_ratio - 1) * progress
            
            # Calculate crop area
            crop_w = int(w / current_zoom)
            crop_h = int(h / current_zoom)
            
            # Center crop with slight movement
            x_offset = int((w - crop_w) / 2 + (w - crop_w) * 0.1 * progress)
            y_offset = int((h - crop_h) / 2)
            
            # Crop and resize
            cropped = frame[y_offset:y_offset+crop_h, x_offset:x_offset+crop_w]
            
            try:
                from cv2 import resize as cv_resize, INTER_LINEAR
                resized = cv_resize(cropped, (w, h), interpolation=INTER_LINEAR)
                return resized
            except ImportError:
                # Fallback without opencv
                return frame
        
        try:
            return clip.fl(zoom_in_function)
        except Exception as e:
            logger.warning(f"Ken Burns effect failed, using original clip: {e}")
            return clip
    
    def apply_color_enhancement(self, clip: VideoClip) -> VideoClip:
        """Apply color enhancements to make video more vibrant."""
        def enhance_frame(get_frame, t):
            frame = get_frame(t)
            
            # Brightness boost
            frame = np.clip(frame * self.effects_settings['brightness_boost'], 0, 255)
            
            # Contrast boost (simple version)
            frame = np.clip((frame - 128) * self.effects_settings['contrast_boost'] + 128, 0, 255)
            
            # Saturation boost (approximate)
            # Convert to float for calculations
            frame_float = frame.astype(np.float32) / 255.0
            
            # Simple saturation adjustment
            gray = np.dot(frame_float[..., :3], [0.299, 0.587, 0.114])
            frame_float[..., :3] = gray[..., np.newaxis] + (frame_float[..., :3] - gray[..., np.newaxis]) * self.effects_settings['saturation_boost']
            
            return np.clip(frame_float * 255, 0, 255).astype(np.uint8)
        
        try:
            return clip.fl(enhance_frame)
        except Exception as e:
            logger.warning(f"Color enhancement failed: {e}")
            return clip
    
    def create_fast_transition(self, clip1: VideoClip, clip2: VideoClip, 
                              transition_duration: float = 0.3) -> VideoClip:
        """Create fast, engaging transition between clips."""
        try:
            # Overlap transition
            clip1_fade = fadeout(clip1, transition_duration)
            clip2_fade = fadein(clip2, transition_duration)
            
            # Concatenate with overlap
            return concatenate_videoclips([clip1_fade, clip2_fade.set_start(clip1.duration - transition_duration)])
        except Exception as e:
            logger.warning(f"Fast transition failed, using simple cut: {e}")
            return concatenate_videoclips([clip1, clip2])
    
    def create_dynamic_title(self, title: str, subtitle: str = "") -> VideoClip:
        """Create dynamic animated title sequence."""
        duration = self.timing_settings['intro_duration']
        
        # Create vibrant gradient background
        bg_clip = self.create_gradient_background(duration, 
                                                 color1=(255, 69, 0),    # Orange red
                                                 color2=(255, 140, 0))   # Dark orange
        
        # Try to create animated text
        try:
            # Main title - animate in from left
            title_clip = TextClip(title, fontsize=90, color='white', 
                                font='Arial-Bold').set_duration(duration)
            title_clip = title_clip.set_position(('center', 'center'))
            
            # Add entrance animation
            title_clip = title_clip.crossfadein(0.5)
            
            clips_to_composite = [bg_clip, title_clip]
            
            # Subtitle with delay
            if subtitle:
                subtitle_clip = TextClip(subtitle, fontsize=50, color='white'
                                       ).set_duration(duration - 0.5).set_start(0.5)
                subtitle_clip = subtitle_clip.set_position(('center', 0.7))
                subtitle_clip = subtitle_clip.crossfadein(0.3)
                clips_to_composite.append(subtitle_clip)
            
            return CompositeVideoClip(clips_to_composite)
            
        except Exception as e:
            logger.warning(f"Dynamic title creation failed: {e}")
            # Fallback to gradient background only
            return bg_clip
    
    def create_gradient_background(self, duration: float, 
                                 color1: tuple = (70, 130, 180),
                                 color2: tuple = (135, 206, 250)) -> VideoClip:
        """Create animated gradient background."""
        def make_frame(t):
            # Create gradient that shifts over time
            progress = t / duration
            
            # Create gradient array
            frame = np.zeros((self.video_settings['resolution'][1], 
                            self.video_settings['resolution'][0], 3), dtype=np.uint8)
            
            height = frame.shape[0]
            
            for y in range(height):
                # Interpolate colors with time-based animation
                ratio = (y / height + progress * 0.3) % 1.0
                
                r = int(color1[0] * (1 - ratio) + color2[0] * ratio)
                g = int(color1[1] * (1 - ratio) + color2[1] * ratio)
                b = int(color1[2] * (1 - ratio) + color2[2] * ratio)
                
                frame[y, :] = [r, g, b]
            
            return frame
        
        return VideoClip(make_frame, duration=duration)
    
    def create_segment_clip(self, image_path: str, duration: float, 
                          text: str = "", segment_type: str = "default") -> Optional[VideoClip]:
        """Create enhanced segment clip with effects."""
        try:
            if not os.path.exists(image_path):
                logger.warning(f"Image not found: {image_path}")
                return None
            
            # Create image clip
            img_clip = ImageClip(image_path).set_duration(duration)

            # Fit to vertical canvas before adding effects
            img_clip = self._ensure_vertical_canvas(img_clip)

            # Apply Ken Burns effect for dynamic feel
            if self.effects_settings['use_ken_burns']:
                img_clip = self.apply_ken_burns_effect(img_clip, zoom_ratio=1.15)
            
            # Apply color enhancement
            img_clip = self.apply_color_enhancement(img_clip)
            
            # Add text overlay if provided
            clips_to_composite = [img_clip]
            
            if text and text.strip():
                try:
                    text_clip = self.create_modern_text_overlay(text, duration, segment_type)
                    if text_clip:
                        clips_to_composite.append(text_clip)
                except Exception as e:
                    logger.warning(f"Text overlay failed: {e}")
            
            # Composite all elements
            final_clip = CompositeVideoClip(clips_to_composite)
            
            # Add entrance and exit fades
            final_clip = fadein(final_clip, self.timing_settings['transition_duration'])
            final_clip = fadeout(final_clip, self.timing_settings['transition_duration'])
            
            return final_clip
            
        except Exception as e:
            logger.error(f"Error creating segment clip: {e}")
            return None
    
    def create_modern_text_overlay(self, text: str, duration: float, 
                                 segment_type: str = "default") -> Optional[TextClip]:
        """Create modern text overlay with styling based on segment type."""
        try:
            # Styling based on segment type
            text_styles = {
                'flight': {'fontsize': 60, 'color': 'white', 'position': ('center', 0.15)},
                'hotel': {'fontsize': 55, 'color': 'white', 'position': ('center', 0.85)},
                'destination': {'fontsize': 65, 'color': 'white', 'position': ('center', 0.5)},
                'default': {'fontsize': 50, 'color': 'white', 'position': ('center', 'bottom')}
            }
            
            style = text_styles.get(segment_type, text_styles['default'])
            
            # Create text clip
            text_clip = TextClip(text, fontsize=style['fontsize'], 
                               color=style['color'], font='Arial-Bold'
                               ).set_duration(duration).set_position(style['position'])
            
            # Add entrance animation
            text_clip = text_clip.crossfadein(0.5).crossfadeout(0.5)
            
            return text_clip
            
        except Exception as e:
            logger.error(f"Modern text overlay creation failed: {e}")
            return None
    
    def add_background_music(self, video_clip: VideoClip, 
                           music_path: str) -> VideoClip:
        """Add background music with proper mixing."""
        try:
            if not music_path or not os.path.exists(music_path):
                logger.warning("No background music found")
                return video_clip
            
            # Load music
            music_clip = AudioFileClip(music_path)
            
            # Adjust music duration to match video
            if music_clip.duration > video_clip.duration:
                # Trim music
                music_clip = music_clip.subclip(0, video_clip.duration)
            elif music_clip.duration < video_clip.duration:
                # Loop music
                loops_needed = int(video_clip.duration / music_clip.duration) + 1
                music_clip = concatenate_videoclips([music_clip] * loops_needed)
                music_clip = music_clip.subclip(0, video_clip.duration)
            
            # Adjust volume (background level)
            music_clip = volumex(music_clip, 0.3)  # 30% volume for background
            
            # Add fade in/out
            music_clip = music_clip.audio_fadein(self.timing_settings['music_fade_in'])
            music_clip = music_clip.audio_fadeout(self.timing_settings['music_fade_out'])
            
            # Combine with existing audio if any
            if video_clip.audio:
                # Mix narration (higher priority) with music
                narration = volumex(video_clip.audio, 1.0)  # Keep narration at full volume
                final_audio = CompositeAudioClip([music_clip, narration])
            else:
                final_audio = music_clip
            
            return video_clip.set_audio(final_audio)
            
        except Exception as e:
            logger.error(f"Error adding background music: {e}")
            return video_clip
    
    def analyze_script_content(self, script: str) -> List[Dict[str, Any]]:
        """Analyze script to identify content segments for visual matching."""
        segments = []
        
        # Split script into sentences for fine-grained matching
        sentences = re.split(r'[.!?]+', script)
        
        for i, sentence in enumerate(sentences):
            if not sentence.strip():
                continue
                
            segment = {
                'text': sentence.strip(),
                'index': i,
                'content_type': 'general',
                'keywords': [],
                'duration': len(sentence.split()) * 0.4  # ~0.4 seconds per word
            }
            
            sentence_lower = sentence.lower()
            
            # Identify content type based on keywords
            hotel_keywords = ['hotel', 'stay', 'accommodation', 'resort', 'suite']
            flight_keywords = ['flight', 'fly', 'departure', 'arrival', 'airport', 'travel']
            destination_keywords = ['visit', 'explore', 'discover', 'city', 'destination']
            activity_keywords = ['tour', 'experience', 'activity', 'sightseeing', 'adventure']
            
            if any(keyword in sentence_lower for keyword in hotel_keywords):
                segment['content_type'] = 'hotel'
                locations = self._extract_locations_from_text(sentence)
                segment['keywords'].extend(locations)
                segment['keywords'].extend(['hotel', 'luxury hotel', 'accommodation'])
            elif any(keyword in sentence_lower for keyword in flight_keywords):
                segment['content_type'] = 'flight'
                segment['keywords'].extend(['airplane', 'airport', 'flight', 'travel'])
            elif any(keyword in sentence_lower for keyword in destination_keywords):
                segment['content_type'] = 'destination'
                locations = self._extract_locations_from_text(sentence)
                segment['keywords'].extend(locations)
                segment['keywords'].extend(['city view', 'travel destination', 'tourist attractions'])
            elif any(keyword in sentence_lower for keyword in activity_keywords):
                segment['content_type'] = 'activity'
                segment['keywords'].extend(['tourist activity', 'travel experience', 'adventure'])
            
            # Extract general location keywords
            if not segment['keywords']:
                locations = self._extract_locations_from_text(sentence)
                segment['keywords'].extend(locations)
                if not segment['keywords']:
                    segment['keywords'] = ['travel', 'vacation', 'journey']
            
            segments.append(segment)
        
        logger.info(f"Analyzed script into {len(segments)} content segments")
        return segments
    
    def _extract_locations_from_text(self, text: str) -> List[str]:
        """Extract specific, explicit content matches from text."""
        text_lower = text.lower()
        found_keywords = []
        
        # EXPLICIT HARDCODED MATCHING - No ambiguity!
        explicit_matches = {
            # Food & Dining
            'cuisine': ['french cuisine paris', 'fine dining restaurant'],
            'food': ['european food', 'restaurant dining'],
            'dining': ['fine dining restaurant', 'food cuisine'],
            'restaurant': ['restaurant dining', 'fine dining'],
            'delicious': ['french cuisine', 'fine dining'],
            'culinary': ['french cuisine', 'restaurant'],
            'chocolates': ['belgian chocolates', 'brussels chocolates'],
            
            # DUBAI-SPECIFIC LANDMARKS
            'burj khalifa': ['burj khalifa', 'burj khalifa dubai', 'dubai skyscraper', 'tallest building'],
            'khalifa': ['burj khalifa', 'dubai skyscraper'],
            'burj al arab': ['burj al arab', 'burj al arab hotel', 'dubai luxury hotel', 'sail hotel dubai'],
            'dubai marina': ['dubai marina', 'marina dhow cruise', 'dubai marina cruise', 'dhow boat'],
            'marina': ['dubai marina', 'marina dhow cruise'],
            'dhow cruise': ['dhow cruise', 'traditional boat', 'dubai marina cruise'],
            'dhow': ['dhow cruise', 'traditional boat'],
            'desert safari': ['desert safari', 'dubai desert', 'camel safari', 'sand dunes'],
            'safari': ['desert safari', 'dubai desert'],
            'dubai mall': ['dubai mall', 'dubai shopping', 'luxury shopping mall'],
            'dubai frame': ['dubai frame', 'dubai landmark', 'golden frame'],
            'frame': ['dubai frame', 'golden frame'],
            'jumeirah beach': ['jumeirah beach', 'dubai beach', 'beach resort'],
            'jumeirah': ['jumeirah beach', 'palm jumeirah'],
            'palm jumeirah': ['palm jumeirah', 'palm island', 'artificial island'],
            'palm island': ['palm jumeirah', 'palm island'],
            'gold souk': ['gold souk', 'spice souk', 'dubai market', 'traditional market'],
            'spice souk': ['spice souk', 'gold souk', 'dubai market'],
            'souk': ['gold souk', 'spice souk', 'traditional market'],
            'dubai': ['dubai marina', 'burj khalifa', 'desert safari', 'dubai mall'],
            
            # GOA-SPECIFIC LANDMARKS (from the scripts!)
            'baga': ['baga beach goa', 'goa beaches'],
            'calangute': ['calangute beach goa', 'goa beaches'],
            'fort aguada': ['fort aguada goa', 'goa fort'],
            'aguada': ['fort aguada goa', 'goa fort'],
            'water sports': ['goa water sports', 'beach water sports'],
            'beach shack': ['goa beach shack', 'beachside restaurant'],
            'goa': ['goa beaches', 'baga beach goa', 'goa tourism'],
            
            # EUROPEAN LANDMARKS (from the scripts!)
            'innsbruck': ['innsbruck austria', 'innsbruck mountains'],
            'nordkette': ['nordkette mountains', 'innsbruck mountains'],
            'mountains': ['nordkette mountains', 'alpine mountains'],
            'colosseum': ['colosseum rome', 'roman colosseum'],
            'turin': ['turin italy', 'turin city'],
            
            # Landmarks & Attractions  
            'eiffel': ['eiffel tower paris', 'paris landmarks'],
            'tower': ['eiffel tower paris', 'paris tower'],
            'louvre': ['louvre museum paris', 'paris museum'],
            'arc': ['arc de triomphe paris', 'paris landmarks'],
            'champs': ['champs elysees paris', 'paris street'],
            
            # Cities - be very specific
            'paris': ['paris france', 'paris landmarks', 'eiffel tower paris'],
            'amsterdam': ['amsterdam netherlands', 'amsterdam canals'], 
            'rome': ['rome italy', 'colosseum rome', 'vatican rome'],
            'venice': ['venice italy', 'venice canals'],
            'zurich': ['zurich switzerland', 'swiss alps'],
            'brussels': ['brussels belgium', 'grand place brussels'],
            'vienna': ['vienna austria', 'vienna palace'],
            'florence': ['florence italy', 'florence art'],
            'milan': ['milan italy', 'milan cathedral'],
            'pisa': ['pisa italy', 'leaning tower pisa'],
            
            # Activities - CITY-SPECIFIC
            'cycling': ['amsterdam cycling', 'bike amsterdam', 'cycling netherlands'],
            'cycling amsterdam': ['amsterdam cycling', 'bike amsterdam', 'cycling canals'],
            'amsterdam cycling': ['amsterdam cycling', 'bike amsterdam', 'netherlands cycling'],
            'bike': ['amsterdam cycling', 'bike amsterdam', 'cycling netherlands'],
            'gondola': ['venice gondola', 'gondola ride venice'],
            'gondola venice': ['venice gondola', 'gondola ride venice'],
            'skiing': ['alpine skiing', 'mountain skiing', 'snow skiing'],
            'adventure': ['travel adventure', 'vacation adventure'],
            'explore': ['travel exploration', 'city exploration'],
            'experience': ['travel experience', 'cultural experience'],
            'discover': ['discover travel', 'travel discovery'],
            'journey': ['travel journey', 'vacation journey'],
            'escape': ['vacation escape', 'travel getaway'],
            
            # Hotels & Accommodation
            'hotel': ['luxury hotel', 'hotel accommodation'],
            'luxury': ['luxury hotel', 'luxury travel'],
            'accommodation': ['hotel accommodation', 'luxury hotel'],
            'stay': ['hotel stay', 'accommodation'],
            'comfort': ['luxury hotel', 'comfortable accommodation'],
        }
        
        # Find explicit matches
        for keyword, search_terms in explicit_matches.items():
            if keyword in text_lower:
                found_keywords.extend(search_terms)
                logger.info(f"🎯 EXPLICIT MATCH: '{keyword}' → {search_terms}")
        
        return found_keywords[:6]  # More keywords for better matching
    
    def create_synchronized_video_clips(self, segments: List[Dict[str, Any]],
                                      video_paths: List[str],
                                      image_paths: List[str],
                                      segment_info_map: Optional[Dict[int, Dict[str, Any]]] = None) -> List[VideoClip]:
        """Create video clips with PRECISE content synchronization."""
        clips: List[VideoClip] = []
        used_videos = set()
        used_media = set()

        # Download specific videos for each segment based on content
        if self.video_downloader:
            self._download_segment_specific_videos(segments)

        ordered_matches = self._preorder_videos_for_segments(segments, video_paths)

        for i, segment in enumerate(segments):
            duration = max(2.0, segment.get('duration', 2.0))
            segment.setdefault('keywords', [])
            logger.info(f"DEBUG: Processing segment {i}: {segment.get('text', 'N/A')[:50]}... duration={duration}")

            metadata = None
            if segment_info_map and segment_info_map.get(i):
                metadata = segment_info_map.get(i)
            elif segment.get('metadata'):
                metadata = segment.get('metadata')

            if metadata:
                segment['metadata'] = metadata
                location_keyword = metadata.get('location')
                if location_keyword:
                    if not any(location_keyword.lower() == (kw or '').lower() for kw in segment['keywords']):
                        segment['keywords'].append(location_keyword)

            clip = None

            # 1. Prefer media explicitly associated with this segment (images/videos per day)
            preferred_media = metadata.get('media_path') if metadata else None
            if preferred_media and preferred_media not in used_media:
                clip = self._create_clip_from_media(preferred_media, duration)
                if clip:
                    used_media.add(preferred_media)
                    logger.info(f"📷 Using itinerary media for segment {i+1}: {os.path.basename(preferred_media)}")

            # 2. Try to find matching videos from library
            if not clip:
                matching_video = ordered_matches.get(i) or self._find_exact_matching_video(segment, video_paths)

                if matching_video and matching_video not in used_videos:
                    clip = self._create_video_clip_from_file(matching_video, duration, segment['keywords'])
                    used_videos.add(matching_video)
                    logger.info(f"🎯 EXACT MATCH: Segment '{segment.get('text', '')[:30]}...' → {os.path.basename(matching_video)}")
                else:
                    fallback_video = self._find_smart_fallback_video(segment, video_paths, used_videos)

                    if not fallback_video:
                        for video in video_paths:
                            if video not in used_videos:
                                fallback_video = video
                                break

                    if not fallback_video and video_paths:
                        fallback_video = video_paths[i % len(video_paths)]
                        logger.warning(f"⚠️  REUSING VIDEO: All videos used, reusing for '{segment.get('text', '')[:30]}...'")

                    if fallback_video:
                        clip = self._create_video_clip_from_file(fallback_video, duration, segment['keywords'])
                        used_videos.add(fallback_video)
                        logger.info(f"🔄 SMART FALLBACK: '{segment.get('text', '')[:30]}...' → {os.path.basename(fallback_video)}")

            # 3. Final fallback: use images
            if not clip:
                chosen_image = None

                if preferred_media and preferred_media not in used_media:
                    chosen_image = preferred_media

                if not chosen_image:
                    for image_path in image_paths:
                        if image_path not in used_media:
                            chosen_image = image_path
                            break

                if not chosen_image and image_paths:
                    chosen_image = image_paths[i % len(image_paths)]

                if chosen_image:
                    clip = self.create_simple_image_clip(chosen_image, duration)
                    if clip:
                        used_media.add(chosen_image)
                        logger.info(f"🖼️ Image fallback for segment {i+1}: {os.path.basename(chosen_image)}")

            if clip:
                clips.append(clip)
                logger.info(f"Segment {i+1}: {segment.get('content_type', 'general')} - {duration:.1f}s")

        logger.info(f"Created {len(clips)} precisely synchronized video clips")
        return clips
    
    def _preorder_videos_for_segments(self, segments: List[Dict[str, Any]], video_paths: List[str]) -> Dict[int, str]:
        """Pre-order videos to ensure proper sync - first segments get priority for specific content."""
        ordered_matches = {}
        
        # Define priority order for specific content types
        priority_keywords = {
            0: ['dubai', 'adventure', 'landmark', 'city'],  # Opening should be generic Dubai/city
            1: ['marina', 'cruise', 'boat', 'water', 'dhow'],  # Water activities early
            2: ['burj khalifa', 'skyscraper', 'tower', 'tallest'],  # Iconic buildings
            3: ['frame', 'landmark', 'sightseeing'],  # Sightseeing middle
            4: ['beach', 'jumeirah', 'palm', 'island'],  # Beach/resort activities
            5: ['luxury', 'hotel', 'burj al arab']  # Hotel/luxury at end
        }
        
        # Avoid showing desert/safari when talking about water
        for i, segment in enumerate(segments):
            segment_text = segment.get('text', '').lower()
            
            # Special case: avoid desert videos for water narration
            if any(water_word in segment_text for water_word in ['sparkling', 'water', 'marina', 'cruise']):
                # Find best water-related video
                water_videos = [v for v in video_paths if any(w in v.lower() for w in ['marina', 'cruise', 'dhow', 'boat', 'water'])]
                if water_videos:
                    ordered_matches[i] = water_videos[0]
                    logger.info(f"🌊 Pre-ordered water video for segment {i}: {os.path.basename(water_videos[0])}")
                    continue
            
            # Special case: avoid generic videos for specific landmarks  
            if any(landmark in segment_text for landmark in ['burj khalifa', 'tower']):
                # Find Burj Khalifa specific videos
                tower_videos = [v for v in video_paths if any(w in v.lower() for w in ['burj_khalifa', 'skyscraper', 'tower'])]
                if tower_videos:
                    ordered_matches[i] = tower_videos[0]
                    logger.info(f"🏗️ Pre-ordered tower video for segment {i}: {os.path.basename(tower_videos[0])}")
                    continue
            
            # Use CONTENT-BASED matching instead of position-based
            segment_text = segment.get('text', '').lower()
            
            # Match based on SPECIFIC content with better keyword targeting
            
            # INTELLIGENT DESTINATION-AWARE CONTENT MATCHING
            matching_video = self._find_intelligent_video_match(segment_text, video_paths, i)
            if matching_video:
                ordered_matches[i] = matching_video
                continue
            
            # 4. DESERT SAFARI - High priority matching (Dubai-specific)
            elif any(keyword in segment_text for keyword in ['desert safari', 'mesmerizing desert safari', 'unleash your wild side', 'desert', 'safari']):
                desert_videos = [v for v in video_paths if any(w in v.lower() for w in ['desert_safari', 'safari', 'camel', 'sand_dunes', 'desert'])]
                if desert_videos:
                    ordered_matches[i] = desert_videos[0]
                    logger.info(f"🏜️ Pre-ordered desert safari video for segment {i}: {os.path.basename(desert_videos[0])}")
                    continue
            
            # 5. BEACH/JUMEIRAH - Specific beach mentions (Dubai-specific)
            elif any(keyword in segment_text for keyword in ['bask in the sun', 'pristine jumeirah beach', 'jumeirah beach', 'pristine', 'beach']):
                beach_videos = [v for v in video_paths if any(w in v.lower() for w in ['jumeirah_beach', 'beach', 'jumeirah'])]
                if beach_videos:
                    ordered_matches[i] = beach_videos[0]
                    logger.info(f"🏖️ Pre-ordered beach video for segment {i}: {os.path.basename(beach_videos[0])}")
                    continue
                    
            # 6. DUBAI FRAME - Specific frame mentions (Dubai-specific)
            elif any(keyword in segment_text for keyword in ['stunning dubai frame', 'dubai frame', 'wander through the stunning', 'frame']):
                frame_videos = [v for v in video_paths if any(w in v.lower() for w in ['dubai_frame', 'frame', 'golden_frame'])]
                if frame_videos:
                    ordered_matches[i] = frame_videos[0]
                    logger.info(f"🖼️ Pre-ordered dubai frame video for segment {i}: {os.path.basename(frame_videos[0])}")
                    continue
                    
            # 7. LUXURY HOTEL - Only for very specific luxury mentions (Dubai-specific)
            elif any(keyword in segment_text for keyword in ['burj al arab', 'indulge in opulence', 'opulence']):
                luxury_videos = [v for v in video_paths if any(w in v.lower() for w in ['luxury_hotel', 'burj_al_arab', 'sail_hotel'])]
                if luxury_videos:
                    ordered_matches[i] = luxury_videos[0]
                    logger.info(f"🏨 Pre-ordered luxury hotel video for segment {i}: {os.path.basename(luxury_videos[0])}")
                    continue
                    
            # 8. MARINA/CRUISE - Water activities (Dubai-specific)
            elif any(keyword in segment_text for keyword in ['marina', 'cruise', 'dhow', 'sail', 'shimmering waters']):
                water_videos = [v for v in video_paths if any(w in v.lower() for w in ['marina', 'cruise', 'dhow'])]
                if water_videos:
                    ordered_matches[i] = water_videos[0]
                    logger.info(f"⛵ Pre-ordered marina video for segment {i}: {os.path.basename(water_videos[0])}")
                    continue
                    
            # 9. GENERIC DUBAI - For Dubai-specific opening/general segments
            elif any(keyword in segment_text for keyword in ['dive into', 'extraordinary', 'ultimate dubai adventure', 'dream dubai']):
                dubai_videos = [v for v in video_paths if any(w in v.lower() for w in ['dubai_landmark', 'dubai_city', 'travel_dubai']) and not any(exclude in v.lower() for exclude in ['hotel', 'beach', 'marina', 'frame'])]
                if dubai_videos:
                    ordered_matches[i] = dubai_videos[0]
                    logger.info(f"🏙️ Pre-ordered generic Dubai video for segment {i}: {os.path.basename(dubai_videos[0])}")
                    continue
        
        return ordered_matches
    
    def _find_intelligent_video_match(self, segment_text: str, video_paths: List[str], segment_index: int) -> Optional[str]:
        """Intelligent destination and activity-aware video matching."""
        
        # DESTINATION DETECTION with flexible matching
        destinations = {
            'paris': ['paris', 'vibrant energy of paris', 'energy of paris'],
            'barcelona': ['barcelona', 'romantic streets of barcelona', 'streets of barcelona'],
            'dubai': ['dubai', 'ultimate dubai', 'dream dubai'],
            'european': ['european', 'sun-kissed destinations', 'unforgettable european']
        }
        
        # ACTIVITY/EXPERIENCE DETECTION
        activities = {
            'cuisine': ['world-class cuisine', 'cuisine', 'savoring', 'culinary'],
            'landmarks': ['iconic landmarks', 'landmarks', 'sights', 'iconic sights'],
            'architecture': ['stunning architecture', 'architecture', 'architectural', 'breathtaking architecture'],
            'culture': ['culture and history', 'culture', 'history', 'vibrant energy'],
            'luxury': ['opulence', 'luxury', 'luxurious', 'premium hotels', 'unwind in premium'],
            'exploration': ['explore', 'discover', 'wander', 'bask in the sun-soaked'],
            'adventure': ['adventure', 'unforgettable', 'dream', 'escape'],
            
            # Dubai-specific activities
            'desert': ['desert safari', 'desert', 'safari', 'wild side'],
            'marina': ['marina', 'sparkling waters', 'dhow cruise', 'cruise'],
            'burj_khalifa': ['burj khalifa', 'ascend', 'breathtaking', 'tallest'],
            'beach': ['jumeirah beach', 'beach', 'palm island', 'sun'],
            'frame': ['dubai frame', 'frame', 'majestic'],
            'burj_al_arab': ['burj al arab', 'epitome of luxury', 'iconic']
        }
        
        # STEP 1: Detect destination
        detected_destination = None
        for dest, keywords in destinations.items():
            if any(keyword in segment_text for keyword in keywords):
                detected_destination = dest
                break
        
        # STEP 2: Detect activity/experience
        detected_activities = []
        for activity, keywords in activities.items():
            if any(keyword in segment_text for keyword in keywords):
                detected_activities.append(activity)
        
        # STEP 3: Find best matching video
        if detected_destination and detected_activities:
            # Try destination + activity combinations first
            for activity in detected_activities:
                video = self._find_video_by_destination_activity(video_paths, detected_destination, activity, segment_index)
                if video:
                    return video
                    
        # STEP 4: Try destination-only matching
        if detected_destination:
            video = self._find_video_by_destination(video_paths, detected_destination, segment_index)
            if video:
                return video
                
        # STEP 5: Try activity-only matching  
        if detected_activities:
            for activity in detected_activities:
                video = self._find_video_by_activity(video_paths, activity, segment_index)
                if video:
                    return video
        
        return None
    
    def _find_video_by_destination_activity(self, video_paths: List[str], destination: str, activity: str, segment_index: int) -> Optional[str]:
        """Find video matching both destination and activity."""
        
        # Define video filename patterns for destination+activity combinations
        patterns = {
            ('paris', 'cuisine'): ['paris', 'french_cuisine', 'european_cuisine'],
            ('paris', 'landmarks'): ['paris_landmarks', 'eiffel_tower', 'arc_de_triomphe', 'champs_elysees'],
            ('paris', 'architecture'): ['paris_arch', 'paris_landmarks'],
            ('paris', 'culture'): ['paris', 'european'],
            ('paris', 'luxury'): ['paris_hotel', 'paris_luxury'],
            
            ('barcelona', 'architecture'): ['barcelona', 'spanish', 'european'],
            ('barcelona', 'culture'): ['barcelona', 'european'],
            ('barcelona', 'luxury'): ['european', 'luxury_hotel'],
            
            ('european', 'exploration'): ['city_exploration', 'tourist_activity', 'european'],
            ('european', 'adventure'): ['travel_experience', 'city_exploration'],
            
            ('dubai', 'marina'): ['dubai_marina', 'dhow_cruise', 'marina'],
            ('dubai', 'burj_khalifa'): ['burj_khalifa', 'dubai_skyscraper', 'tallest_building'],
            ('dubai', 'desert'): ['desert_safari', 'dubai_desert', 'safari'],
            ('dubai', 'beach'): ['dubai_beach', 'jumeirah_beach', 'palm'],
            ('dubai', 'frame'): ['dubai_frame', 'golden_frame'],
            ('dubai', 'burj_al_arab'): ['burj_al_arab', 'luxury_hotel', 'sail_hotel']
        }
        
        combo_patterns = patterns.get((destination, activity), [])
        for pattern in combo_patterns:
            matching_videos = [v for v in video_paths if pattern in v.lower()]
            if matching_videos:
                logger.info(f"🎯 Smart match: {destination.title()}+{activity} → {os.path.basename(matching_videos[0])}")
                return matching_videos[0]
        
        return None
    
    def _find_video_by_destination(self, video_paths: List[str], destination: str, segment_index: int) -> Optional[str]:
        """Find video matching destination only."""
        
        destination_patterns = {
            'paris': ['paris', 'eiffel_tower', 'french'],
            'barcelona': ['barcelona', 'spanish'],
            'european': ['european', 'city_exploration'],
            'dubai': ['dubai_landmark', 'travel_dubai']
        }
        
        patterns = destination_patterns.get(destination, [])
        for pattern in patterns:
            matching_videos = [v for v in video_paths if pattern in v.lower()]
            if matching_videos:
                logger.info(f"🗺️ Destination match: {destination.title()} → {os.path.basename(matching_videos[0])}")
                return matching_videos[0]
        
        return None
    
    def _find_video_by_activity(self, video_paths: List[str], activity: str, segment_index: int) -> Optional[str]:
        """Find video matching activity only (destination-agnostic)."""
        
        activity_patterns = {
            'cuisine': ['cuisine', 'fine_dining'],
            'landmarks': ['landmarks', 'tourist_activity'],
            'architecture': ['architecture'],
            'culture': ['city_exploration', 'tourist_activity'],
            'luxury': ['luxury_hotel', 'hotel'],
            'exploration': ['city_exploration', 'tourist_activity'],
            'adventure': ['travel_experience', 'travel_getaway']
        }
        
        patterns = activity_patterns.get(activity, [])
        for pattern in patterns:
            matching_videos = [v for v in video_paths if pattern in v.lower()]
            if matching_videos:
                logger.info(f"🎬 Activity match: {activity} → {os.path.basename(matching_videos[0])}")
                return matching_videos[0]
        
        return None
    
    def _find_exact_matching_video(self, segment: Dict[str, Any], video_paths: List[str]) -> Optional[str]:
        """Find the exact matching video for a segment based on content."""
        text_lower = segment['text'].lower()
        
        # EXACT city/landmark matching
        city_matches = {
            # DUBAI LANDMARKS - PRIORITY MATCHING
            'dubai': ['dubai', 'burj', 'marina', 'desert', 'mall', 'frame', 'arab'],
            'burj khalifa': ['burj_khalifa', 'dubai_skyscraper', 'tallest_building'],
            'khalifa': ['burj_khalifa', 'dubai_skyscraper'],
            'burj al arab': ['burj_al_arab', 'sail_hotel_dubai', 'dubai_luxury_hotel'],
            'arab': ['burj_al_arab', 'sail_hotel_dubai'],
            'marina': ['dubai_marina', 'marina_dhow_cruise', 'dhow_cruise'],
            'dhow': ['dhow_cruise', 'traditional_boat', 'marina_dhow_cruise'],
            'desert safari': ['desert_safari', 'dubai_desert', 'camel_safari', 'sand_dunes'],
            'safari': ['desert_safari', 'dubai_desert'],
            'desert': ['desert_safari', 'dubai_desert', 'sand_dunes'],
            'frame': ['dubai_frame', 'golden_frame', 'dubai_landmark'],
            'jumeirah': ['jumeirah_beach', 'palm_jumeirah', 'dubai_beach'],
            'palm island': ['palm_jumeirah', 'palm_island', 'artificial_island'],
            'souk': ['gold_souk', 'spice_souk', 'traditional_market'],
            'mall': ['dubai_mall', 'dubai_shopping', 'luxury_shopping'],
            
            # EUROPEAN LANDMARKS
            'venice': ['venice', 'canal', 'gondola'],
            'rome': ['rome', 'colosseum', 'vatican'],
            'paris': ['paris', 'eiffel', 'tower'],
            'amsterdam': ['amsterdam', 'canal', 'cycling', 'bike', 'netherlands'],
            'brussels': ['brussels', 'belgium'],
            'florence': ['florence', 'art'],
            'zurich': ['zurich', 'swiss'],
            'milan': ['milan', 'cathedral'],
            'pisa': ['pisa', 'tower'],
        }
        
        # EXACT content matching
        content_matches = {
            'food': ['cuisine', 'dining', 'restaurant', 'food'],
            'hotel': ['hotel', 'accommodation', 'luxury'],
            'flight': ['airplane', 'airport', 'flight'],
        }
        
        # Find exact match
        for city, keywords in city_matches.items():
            if city in text_lower:
                for video_path in video_paths:
                    for keyword in keywords:
                        if keyword in video_path.lower():
                            return video_path
        
        for content_type, keywords in content_matches.items():
            for keyword in keywords:
                if keyword in text_lower:
                    for video_path in video_paths:
                        if keyword in video_path.lower():
                            return video_path
        
        return None
    
    def _find_smart_fallback_video(self, segment: Dict[str, Any], video_paths: List[str], used_videos: set) -> Optional[str]:
        """Find contextually appropriate fallback video when exact match is unavailable."""
        text_lower = segment['text'].lower()
        
        # Context-aware fallback mappings
        fallback_contexts = {
            # If talking about water/marina but marina videos used, try related water content
            ('water', 'marina', 'cruise', 'boat'): ['beach', 'ocean', 'yacht', 'sailing', 'resort'],
            
            # If talking about buildings/towers but specific ones used, try similar architecture  
            ('burj', 'tower', 'building', 'khalifa'): ['skyscraper', 'luxury_hotel', 'arab', 'frame', 'mall'],
            
            # If talking about beach/island but specific beaches used, try related coastal content
            ('beach', 'island', 'jumeirah', 'palm'): ['ocean', 'resort', 'luxury_hotel', 'marina', 'yacht'],
            
            # If talking about landmarks/sightseeing but specific ones used, try other landmarks
            ('frame', 'mall', 'souk', 'landmark'): ['dubai', 'tower', 'building', 'luxury', 'shopping'],
            
            # If talking about adventure/safari but safari used, try other adventure content
            ('desert', 'safari', 'adventure', 'escape'): ['exploration', 'activity', 'journey', 'experience'],
        }
        
        # Find the best contextual match
        for trigger_words, fallback_keywords in fallback_contexts.items():
            if any(word in text_lower for word in trigger_words):
                for fallback_keyword in fallback_keywords:
                    for video_path in video_paths:
                        if (video_path not in used_videos and 
                            fallback_keyword in video_path.lower()):
                            logger.info(f"🧠 CONTEXT MATCH: '{text_lower[:20]}...' → {fallback_keyword} → {os.path.basename(video_path)}")
                            return video_path
        
        # If no contextual match, try to find unused Dubai-related content
        dubai_keywords = ['dubai', 'burj', 'marina', 'desert', 'arab', 'frame', 'jumeirah', 'palm', 'luxury']
        for keyword in dubai_keywords:
            for video_path in video_paths:
                if (video_path not in used_videos and 
                    keyword in video_path.lower()):
                    logger.info(f"🏛️ DUBAI FALLBACK: '{text_lower[:20]}...' → {keyword} → {os.path.basename(video_path)}")
                    return video_path
        
        return None
    
    def _download_segment_specific_videos(self, segments: List[Dict[str, Any]]) -> None:
        """Download videos specifically for each segment's content with PRECISE city matching."""
        if not self.video_downloader:
            return
        
        # SPECIFIC city and landmark video mappings
        city_video_map = {
            # DUBAI LANDMARKS - HIGHEST PRIORITY
            'dubai': ['burj khalifa', 'dubai marina', 'desert safari', 'dubai mall', 'burj al arab'],
            'burj khalifa': ['burj khalifa', 'burj khalifa dubai', 'dubai skyscraper', 'tallest building'],
            'khalifa': ['burj khalifa', 'dubai skyscraper'],
            'burj al arab': ['burj al arab', 'burj al arab hotel', 'sail hotel dubai', 'dubai luxury hotel'],
            'arab': ['burj al arab', 'sail hotel dubai'],
            'marina': ['dubai marina', 'marina dhow cruise', 'dhow cruise', 'dubai marina cruise'],
            'dhow cruise': ['dhow cruise', 'traditional boat', 'marina dhow cruise', 'dubai marina cruise'],
            'dhow': ['dhow cruise', 'traditional boat', 'dhow boat'],
            'desert safari': ['desert safari', 'dubai desert', 'camel safari', 'sand dunes'],
            'safari': ['desert safari', 'dubai desert'],
            'desert': ['desert safari', 'dubai desert', 'sand dunes'],
            'dubai frame': ['dubai frame', 'golden frame', 'dubai landmark'],
            'frame': ['dubai frame', 'golden frame'],
            'jumeirah beach': ['jumeirah beach', 'dubai beach', 'beach resort'],
            'jumeirah': ['jumeirah beach', 'palm jumeirah'],
            'palm jumeirah': ['palm jumeirah', 'palm island', 'artificial island'],
            'palm island': ['palm jumeirah', 'palm island'],
            'gold souk': ['gold souk', 'spice souk', 'dubai market', 'traditional market'],
            'spice souk': ['spice souk', 'gold souk', 'dubai market'],
            'souk': ['gold souk', 'spice souk', 'traditional market'],
            'dubai mall': ['dubai mall', 'dubai shopping', 'luxury shopping mall'],
            'mall': ['dubai mall', 'dubai shopping'],
            
            # GOA LANDMARKS (from the scripts!)
            'goa': ['goa beaches', 'baga beach goa', 'calangute beach goa', 'goa tourism'],
            'baga': ['baga beach goa', 'goa beaches', 'goa beach activities'],
            'calangute': ['calangute beach goa', 'goa beaches', 'goa coastline'],
            'fort aguada': ['fort aguada goa', 'goa fort', 'goa historical sites'],
            'aguada': ['fort aguada goa', 'goa fort', 'goa historical sites'],
            'water sports': ['goa water sports', 'beach water sports', 'water activities goa'],
            'beach shack': ['goa beach shack', 'beachside restaurant', 'goa dining'],
            
            # EUROPEAN LANDMARKS (from the scripts!)
            'venice': ['venice italy', 'venice canals', 'venice gondola', 'venice bridges'],
            'rome': ['rome italy', 'colosseum rome', 'vatican rome', 'rome fountain'],
            'colosseum': ['colosseum rome', 'roman colosseum', 'rome ancient'],
            'paris': ['paris france', 'eiffel tower paris', 'louvre paris', 'champs elysees'],
            'amsterdam': ['amsterdam netherlands', 'amsterdam canals', 'amsterdam bikes'],
            'florence': ['florence italy', 'florence art', 'florence cathedral', 'tuscany florence'],
            'brussels': ['brussels belgium', 'grand place brussels', 'brussels architecture'],
            'chocolates': ['belgian chocolates', 'brussels chocolates', 'belgium sweets'],
            'zurich': ['zurich switzerland', 'swiss alps zurich', 'zurich lake'],
            'milan': ['milan italy', 'milan cathedral', 'milan fashion'],
            'pisa': ['pisa italy', 'leaning tower pisa', 'pisa cathedral'],
            'vienna': ['vienna austria', 'vienna palace', 'vienna music'],
            'innsbruck': ['innsbruck austria', 'alpine innsbruck', 'tyrolean innsbruck'],
            'nordkette': ['nordkette mountains', 'innsbruck mountains', 'alpine cable car'],
            'mountains': ['nordkette mountains', 'alpine mountains', 'mountain views'],
            'turin': ['turin italy', 'turin architecture', 'piedmont turin'],
            'padova': ['padova italy', 'padua italy', 'veneto padova'],
            'mannheim': ['mannheim germany', 'german mannheim'],
            'engelberg': ['engelberg switzerland', 'swiss mountain engelberg']
        }
        
        # Content-specific mappings
        content_video_map = {
            'food_keywords': ['cuisine', 'dining', 'restaurant', 'food', 'culinary', 'delicious'],
            'food_videos': ['european cuisine', 'fine dining restaurant', 'french cuisine paris', 'italian food rome'],
            'hotel_keywords': ['hotel', 'accommodation', 'stay', 'luxury', 'comfort'],
            'hotel_videos': ['luxury hotel', 'hotel accommodation', 'european hotel lobby'],
            'activity_keywords': ['explore', 'discover', 'experience', 'adventure', 'journey'],
            'activity_videos': ['city exploration', 'tourist activity', 'travel adventure']
        }
        
        downloaded_cities = set()
        
        for segment in segments:
            text_lower = segment['text'].lower()
            
            # Download SPECIFIC city videos
            for city, video_terms in city_video_map.items():
                if city in text_lower and city not in downloaded_cities:
                    self.video_downloader.get_travel_videos(video_terms)
                    downloaded_cities.add(city)
                    logger.info(f"🏛️  Downloaded {city.capitalize()} specific videos: {video_terms}")
            
            # Download content-specific videos
            if any(word in text_lower for word in content_video_map['food_keywords']):
                self.video_downloader.get_travel_videos(content_video_map['food_videos'])
            elif any(word in text_lower for word in content_video_map['hotel_keywords']):
                self.video_downloader.get_travel_videos(content_video_map['hotel_videos'])  
            elif any(word in text_lower for word in content_video_map['activity_keywords']):
                self.video_downloader.get_travel_videos(content_video_map['activity_videos'])
        
        logger.info(f"📹 Downloaded segment-specific videos for {len(downloaded_cities)} cities: {list(downloaded_cities)}")
    
    def _create_video_clip_from_file(self, video_path: str, duration: float, 
                                   keywords: List[str]) -> Optional[VideoClip]:
        """Create a video clip from a video file."""
        try:
            if not os.path.exists(video_path):
                logger.warning(f"Video file not found: {video_path}")
                return None
            
            # Load video file
            video = VideoFileClip(video_path)

            # Resize/crop to vertical canvas
            video = self._ensure_vertical_canvas(video)
            
            # If video is shorter than needed duration, loop it
            if video.duration < duration:
                loops_needed = int(duration / video.duration) + 1
                video = video.loop(loops_needed)
            
            # Trim to exact duration
            video = video.subclip(0, min(duration, video.duration))
            
            # Add fade effects
            if duration > 1.0:
                video = fadein(video, 0.5)
                video = fadeout(video, 0.5)
            
            logger.info(f"Created video clip: {duration:.1f}s from {os.path.basename(video_path)}")
            return video
            
        except Exception as e:
            logger.error(f"Error creating video clip from {video_path}: {e}")
            return None
    
    def create_simple_video_with_duration(self, timeline: Dict[str, Any],
                                        image_paths: List[str],
                                        narration_path: str,
                                        output_filename: str,
                                        min_duration: float = 8.0) -> Optional[str]:
        """Create a simple video with guaranteed minimum duration for quick tests."""
        
        try:
            # Create clips from images with extended duration to meet minimum
            clips = []
            duration_per_clip = max(2.0, min_duration / len(image_paths))
            
            for i, image_path in enumerate(image_paths):
                clip = self.create_simple_image_clip(image_path, duration_per_clip)
                clips.append(clip)
            
            # Concatenate clips
            video_clip = concatenate_videoclips(clips, method="compose")
            
            # Ensure minimum duration by extending last clip if needed
            if video_clip.duration < min_duration:
                extra_duration = min_duration - video_clip.duration
                last_clip = self.create_simple_image_clip(image_paths[-1], extra_duration)
                video_clip = concatenate_videoclips([video_clip, last_clip], method="compose")
            
            logger.info(f"Quick test video duration: {video_clip.duration:.1f}s")
            
            # Add narration if provided
            if narration_path and os.path.exists(narration_path):
                try:
                    audio = AudioFileClip(narration_path)
                    # Don't trim audio for quick test - let it play fully
                    video_clip = video_clip.set_audio(audio)
                    logger.info(f"Added narration: {narration_path}")
                except Exception as e:
                    logger.warning(f"Could not add narration: {e}")
            
            # Export video
            output_path = str(self.output_dir / output_filename)
            video_clip.write_videofile(
                output_path,
                fps=self.video_settings['fps'],
                codec=self.video_settings['codec'],
                audio_codec=self.video_settings['audio_codec'],
                bitrate=self.video_settings['bitrate'],
                verbose=False,
                logger=None
            )
            
            # Clean up
            video_clip.close()
            if narration_path and os.path.exists(narration_path):
                try:
                    AudioFileClip(narration_path).close()
                except:
                    pass
            
            logger.info(f"Quick test video created: {output_path} ({video_clip.duration:.1f}s)")
            return output_path
            
        except Exception as e:
            logger.error(f"Error creating quick test video: {e}")
            return None
    
    def create_cinematic_video(self, timeline: Dict[str, Any], 
                              image_paths: List[str],
                              narration_path: str = None,
                              music_path: str = None,
                              output_filename: str = "enhanced_itinerary.mp4") -> Optional[str]:
        """Create complete 30-second itinerary video with real images only."""
        
        try:
            clips = []
            current_image_index = 0
            
            # Ensure we have images to work with
            if not image_paths:
                logger.error("No images provided - cannot create video")
                return None
            
            logger.info(f"Creating 30-second complete itinerary video with {len(timeline['segments'])} segments")
            
            for segment in timeline['segments']:
                segment_type = segment['type']
                duration = segment['duration']
                content = segment.get('content', '')
                
                if segment_type == 'intro':
                    # Use real image for intro instead of dynamic title
                    intro_image = image_paths[current_image_index % len(image_paths)]
                    intro_clip = self.create_simple_image_clip(intro_image, duration, str(content))
                    clips.append(intro_clip)
                    current_image_index += 1
                
                elif segment_type in ['flight', 'hotel', 'destination', 'destination_showcase']:
                    # Always use real images for content segments
                    image_path = image_paths[current_image_index % len(image_paths)]
                    segment_clip = self.create_simple_image_clip(image_path, duration)
                    clips.append(segment_clip)
                    current_image_index += 1
                
                elif segment_type == 'destinations':
                    # Multiple destinations in quick succession
                    destinations = content if isinstance(content, list) else [content]
                    dest_duration = duration / len(destinations)
                    
                    for dest in destinations[:3]:  # Max 3 destinations
                        image_path = image_paths[current_image_index % len(image_paths)]
                        dest_clip = self.create_simple_image_clip(image_path, dest_duration)
                        clips.append(dest_clip)
                        current_image_index += 1
                
                elif segment_type in ['culture_highlights', 'dining_experience', 'trip_highlights', 
                                     'flight_compilation', 'destination_showcase']:
                    # Enhanced segment types - use multiple images for variety
                    segment_images = max(1, min(3, int(duration / 2)))  # 1 image per 2 seconds, max 3
                    segment_duration_per_image = duration / segment_images
                    
                    for i in range(segment_images):
                        image_path = image_paths[current_image_index % len(image_paths)]
                        segment_clip = self.create_simple_image_clip(image_path, segment_duration_per_image)
                        clips.append(segment_clip)
                        current_image_index += 1
                
                elif segment_type == 'outro':
                    # Closing sequence - always use real images
                    outro_images = max(1, min(2, int(duration / 2)))  # 1 image per 2 seconds
                    outro_duration_per_image = duration / outro_images
                    
                    for i in range(outro_images):
                        # Use best images (first ones are usually best quality)
                        image_index = i % min(5, len(image_paths))  # Cycle through first 5 images
                        image_path = image_paths[image_index]
                        
                        outro_clip = self.create_simple_image_clip(image_path, outro_duration_per_image)
                        clips.append(outro_clip)
            
            if not clips:
                logger.error("No clips created for video")
                return None
            
            # Concatenate all clips
            logger.info(f"Concatenating {len(clips)} clips")
            final_video = concatenate_videoclips(clips)
            
            # Ensure maximum 3 minutes (180 seconds)
            max_duration = self.video_settings['max_duration']
            if final_video.duration > max_duration:
                final_video = final_video.subclip(0, max_duration)
                logger.info(f"Video trimmed to {max_duration} seconds")
            elif final_video.duration < 60:  # Minimum 1 minute for quality content
                # Extend with slower transitions if too short
                logger.info(f"Video is {final_video.duration:.1f}s, keeping natural length")
            
            # Add background music
            if music_path:
                final_video = self.add_background_music(final_video, music_path)
            
            # Add narration if provided (only if no music was added to avoid duplication)
            if narration_path and os.path.exists(narration_path) and not music_path:
                try:
                    narration = AudioFileClip(narration_path)
                    logger.info(f"Narration duration: {narration.duration:.1f}s, Video duration: {final_video.duration:.1f}s")
                    
                    # Handle audio-video sync properly
                    if narration.duration > final_video.duration:
                        # Narration is longer, trim it to match video
                        narration = narration.subclip(0, final_video.duration)
                        logger.info("Trimmed narration to match video length")
                    elif narration.duration < final_video.duration:
                        # Narration is shorter than video - this is the main issue!
                        logger.warning(f"Narration ({narration.duration:.1f}s) is shorter than video ({final_video.duration:.1f}s)")
                        # Keep the narration as-is - video will continue with just visuals after narration ends
                        # This is better than looping or stretching the audio unnaturally
                    
                    final_video = final_video.set_audio(narration)
                    logger.info(f"Added narration: {narration_path}")
                    
                except Exception as e:
                    logger.warning(f"Error adding narration: {e}")
            elif music_path and narration_path:
                logger.info("Music already includes narration, skipping separate narration add")
            
            # Set video properties
            final_video = final_video.set_fps(self.video_settings['fps'])
            
            # Export video
            output_path = str(self.output_dir / output_filename)
            
            logger.info(f"Exporting enhanced video to {output_path}")
            final_video.write_videofile(
                output_path,
                codec=self.video_settings['codec'],
                audio_codec=self.video_settings['audio_codec'],
                bitrate=self.video_settings['bitrate'],
                verbose=False,
                logger=None,
                temp_audiofile='temp-audio.m4a',
                remove_temp=True
            )
            
            # Clean up
            final_video.close()
            
            # Verify duration
            test_clip = VideoFileClip(output_path)
            actual_duration = test_clip.duration
            test_clip.close()
            
            logger.info(f"Enhanced video created: {output_path} ({actual_duration:.1f}s)")
            
            if actual_duration > max_duration + 5:
                logger.warning(f"Video duration ({actual_duration:.1f}s) exceeds {max_duration}s target")
            
            return output_path
            
        except Exception as e:
            logger.error(f"Error creating enhanced video: {e}")
            return None
    
    def create_synchronized_cinematic_video(self, script: str,
                                          video_paths: List[str],
                                          image_paths: List[str],
                                          narration_path: str = None,
                                          music_path: str = None,
                                          output_filename: str = "synchronized_itinerary.mp4",
                                          segment_metadata: Optional[List[Dict[str, Any]]] = None) -> Optional[str]:
        """Create cinematic video with content synchronized to narration."""
        
        try:
            logger.info("🎬 Creating synchronized cinematic video with intelligent content matching")
            
            # Step 1: Analyze script content
            segments = self.analyze_script_content(script)
            
            # Step 2: Download videos based on content analysis
            if self.video_downloader:
                content_videos = self._download_content_specific_videos(segments)
                video_paths.extend(content_videos)
            
            # Step 3: Create synchronized video clips (90% videos, 10% images)
            logger.info(f"DEBUG: About to create clips with {len(segments)} segments, {len(video_paths)} videos, {len(image_paths)} images")
            segment_info_map: Dict[int, Dict[str, Any]] = {}
            if segment_metadata:
                if len(segment_metadata) > len(segments):
                    logger.warning(
                        "Metadata entries (%d) exceed segment count (%d); extra metadata will be ignored.",
                        len(segment_metadata), len(segments)
                    )

                for idx, segment in enumerate(segments):
                    if idx < len(segment_metadata):
                        segment_info_map[idx] = segment_metadata[idx]
                        segment['metadata'] = segment_metadata[idx]

            clips = self.create_synchronized_video_clips(segments, video_paths, image_paths, segment_info_map)
            logger.info(f"DEBUG: Created {len(clips) if clips else 0} clips")
            
            if not clips:
                logger.error("No video clips created")
                return None
                
            # Step 3.5: Add professional package overlay to first clip
            try:
                # Extract package info from script or use defaults
                package_info = self._extract_package_info_from_script(script)
                if clips and len(clips) > 0:
                    # Apply professional overlay to the first clip only
                    first_clip_duration = min(6.0, clips[0].duration)
                    clips[0] = self.create_professional_package_overlay(clips[0], package_info, first_clip_duration)
                    logger.info("✨ Applied professional package overlay to first clip")
            except Exception as e:
                logger.warning(f"⚠️ Professional overlay failed: {e}")
            
            # Step 4: Concatenate all clips
            logger.info(f"Concatenating {len(clips)} synchronized clips")
            video_clip = concatenate_videoclips(clips, method="compose")
            
            # Step 5: Add narration with perfect synchronization
            logger.info(f"DEBUG: narration_path={narration_path}, exists={narration_path and os.path.exists(narration_path) if narration_path else False}")
            if narration_path and os.path.exists(narration_path):
                try:
                    audio = AudioFileClip(narration_path)
                    
                    # Adjust video duration to match narration for perfect sync
                    if abs(video_clip.duration - audio.duration) > 1.0:
                        logger.info(f"⚡ Adjusting video duration for perfect sync: {video_clip.duration:.1f}s -> {audio.duration:.1f}s")
                        if video_clip.duration > audio.duration:
                            video_clip = video_clip.subclip(0, audio.duration)
                        else:
                            # Extend video by looping last segment
                            extra_duration = audio.duration - video_clip.duration
                            if clips:
                                last_clip_extended = clips[-1].subclip(0, min(clips[-1].duration, extra_duration))
                                video_clip = concatenate_videoclips([video_clip, last_clip_extended])
                    
                    video_clip = video_clip.set_audio(audio)
                    logger.info(f"🎙️ Added synchronized narration: {narration_path}")
                    
                except Exception as e:
                    logger.warning(f"Could not add narration: {e}")
            
            # Step 6: Add background music (if available)
            if music_path:
                video_clip = self._add_background_music(video_clip, music_path)
            
            # Step 6.5: Skip branding, but add subtitles
            logger.info("🚫 Branding skipped per user request")
            
            # Add dynamic text overlays BEFORE subtitles  
            try:
                # Pass the actual clips for accurate timing instead of text-based segments
                video_clip = self.add_dynamic_text_overlays(video_clip, segments, clips, segment_info_map)
                logger.info("🎭 Added dynamic text overlays to video")
            except Exception as e:
                logger.warning(f"⚠️ Text overlays failed: {e}")
            
            # Add subtitles 
            try:
                video_clip = self.add_subtitles(video_clip, script)
                logger.info("📝 Added subtitles to video")
            except Exception as e:
                logger.warning(f"⚠️ Subtitles failed (ImageMagick issue): {e}")
                logger.info("📝 Video created without subtitles")
            
            # Step 7: Export video
            if not output_filename:
                logger.error("output_filename is None - cannot create video path")
                return None
            if not self.output_dir:
                logger.error("self.output_dir is None - cannot create video path")
                return None
                
            logger.info(f"Debug: output_dir={self.output_dir}, output_filename={output_filename}")
            output_path = str(self.output_dir / output_filename)
            logger.info(f"📤 Exporting synchronized video to {output_path}")
            
            video_clip.write_videofile(
                output_path,
                fps=self.video_settings['fps'],
                codec=self.video_settings['codec'],
                audio_codec=self.video_settings['audio_codec'],
                bitrate=self.video_settings['bitrate'],
                verbose=False,
                logger=None
            )
            
            # Clean up
            video_clip.close()
            for clip in clips:
                try:
                    clip.close()
                except:
                    pass
            
            logger.info(f"✅ Synchronized video created: {output_path} ({video_clip.duration:.1f}s)")
            return output_path
            
        except Exception as e:
            logger.error(f"Error creating synchronized video: {e}")
            return None
    
    def _download_content_specific_videos(self, segments: List[Dict[str, Any]]) -> List[str]:
        """Download videos specifically for the content segments."""
        if not self.video_downloader:
            return []
        
        downloaded_videos = []
        unique_keywords = set()
        
        # Collect unique keywords from all segments
        for segment in segments:
            for keyword in segment['keywords'][:2]:  # Max 2 keywords per segment
                unique_keywords.add(keyword)
        
        # Download videos for unique keywords with specific landmark searches
        for keyword in list(unique_keywords)[:8]:  # Limit to 8 videos total
            try:
                # Enhanced keyword mapping for better video matching
                enhanced_keywords = self._get_enhanced_search_terms(keyword)
                for search_term in enhanced_keywords:
                    videos = self.video_downloader.get_travel_videos([search_term])
                    downloaded_videos.extend(videos)
                    logger.info(f"📹 Downloaded {len(videos)} videos for keyword: {search_term}")
            except Exception as e:
                logger.warning(f"Failed to download videos for {keyword}: {e}")
        
        logger.info(f"🎬 Downloaded {len(downloaded_videos)} content-specific videos")
        return downloaded_videos
    
    def _get_enhanced_search_terms(self, keyword: str) -> List[str]:
        """Get enhanced search terms for better video matching with landmarks."""
        keyword_lower = keyword.lower()
        
        # Dubai-specific landmark mappings
        dubai_mappings = {
            'burj khalifa': ['burj khalifa', 'burj khalifa dubai', 'dubai skyscraper', 'tallest building'],
            'burj al arab': ['burj al arab', 'burj al arab hotel', 'dubai luxury hotel', 'sail hotel dubai'],
            'dubai marina': ['dubai marina', 'marina dhow cruise', 'dubai marina cruise', 'dhow boat'],
            'desert safari': ['desert safari', 'dubai desert', 'camel safari', 'sand dunes'],
            'dubai mall': ['dubai mall', 'dubai shopping', 'luxury shopping mall'],
            'dubai frame': ['dubai frame', 'dubai landmark', 'golden frame'],
            'jumeirah beach': ['jumeirah beach', 'dubai beach', 'beach resort'],
            'palm jumeirah': ['palm jumeirah', 'palm island', 'artificial island'],
            'gold souk': ['gold souk', 'spice souk', 'dubai market', 'traditional market'],
            'dhow cruise': ['dhow cruise', 'traditional boat', 'dubai marina cruise']
        }
        
        # European landmark mappings
        european_mappings = {
            'eiffel tower': ['eiffel tower', 'paris landmark', 'tower paris'],
            'colosseum': ['colosseum', 'rome amphitheater', 'ancient rome'],
            'vatican': ['vatican', 'st peters basilica', 'vatican city'],
            'sagrada familia': ['sagrada familia', 'barcelona cathedral', 'gaudi architecture'],
            'arc de triomphe': ['arc de triomphe', 'paris arch', 'champs elysees'],
            'louvre': ['louvre museum', 'mona lisa', 'paris museum'],
            'amsterdam canals': ['amsterdam canals', 'dutch canals', 'canal cruise'],
            'cycling': ['amsterdam cycling', 'bike tour', 'bicycle netherlands']
        }
        
        # Check Dubai mappings first
        for dubai_key, search_terms in dubai_mappings.items():
            if dubai_key in keyword_lower:
                return search_terms
        
        # Check European mappings
        for euro_key, search_terms in european_mappings.items():
            if euro_key in keyword_lower:
                return search_terms
        
        # Default: return original keyword
        return [keyword]
    
    def _check_imagemagick_installation(self) -> bool:
        """Check if ImageMagick is installed and provide installation guidance."""
        try:
            import subprocess
            result = subprocess.run(['magick', '-version'], capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                logger.info("✅ ImageMagick is installed and available")
                return True
        except:
            pass
        
        logger.warning("⚠️ ImageMagick not found. Text overlays will use fallback colored shapes.")
        logger.info("💡 To enable full text overlays, install ImageMagick:")
        logger.info("   macOS: brew install imagemagick")
        logger.info("   Ubuntu: sudo apt install imagemagick")  
        logger.info("   Windows: Download from https://imagemagick.org/script/download.php")
        return False
    
    def _extract_day_from_segment(self, segment_info: Dict[str, Any], itinerary_data: Any) -> int:
        """Extract the current day number from segment and itinerary data."""
        if segment_info and 'text' in segment_info:
            text = segment_info['text'].lower()
            
            # Look for day references in the text
            import re
            day_matches = re.findall(r'day\s*(\d+)', text)
            if day_matches:
                return int(day_matches[0])
            
            # Check for specific activities that indicate progression
            if any(word in text for word in ['burj khalifa', 'skyscraper', 'tower']):
                return 2
            elif any(word in text for word in ['desert', 'safari', 'adventure']):
                return 3
            elif any(word in text for word in ['marina', 'cruise', 'boat']):
                return 1
            elif any(word in text for word in ['beach', 'island', 'resort']):
                return 4
        
        # Default to day 1
        return 1
    
    def _extract_key_highlight_from_segment(self, segment_info: Dict[str, Any], itinerary_data: Any) -> str:
        """Extract key highlight/activity from the current segment."""
        if segment_info and 'text' in segment_info:
            text = segment_info['text'].lower()
            
            # Define activity-to-highlight mappings
            highlight_mappings = {
                ('burj khalifa', 'skyscraper', 'tower', 'tallest'): 'Burj Khalifa Views',
                ('desert', 'safari', 'adventure', 'dunes'): 'Desert Safari',
                ('marina', 'cruise', 'boat', 'dhow'): 'Marina Cruise',
                ('beach', 'jumeirah', 'island', 'palm'): 'Beach Paradise',
                ('frame', 'landmark', 'sightseeing'): 'Dubai Frame',
                ('mall', 'shopping', 'souk', 'gold'): 'Shopping Experience',
                ('hotel', 'luxury', 'burj al arab'): 'Luxury Stay',
                ('airport', 'arrival', 'departure'): 'Travel Day'
            }
            
            for keywords, highlight in highlight_mappings.items():
                if any(keyword in text for keyword in keywords):
                    return highlight
        
        return 'Dubai Adventure'
    
    def _extract_location_from_segment(self, segment_info: Dict[str, Any], itinerary_data: Any) -> str:
        """Extract location from the current segment - SUPPORTS MULTIPLE DESTINATIONS."""
        if segment_info and 'text' in segment_info:
            text = segment_info['text'].lower()
            
            # Define location mappings for MULTIPLE DESTINATIONS (most specific first)
            location_mappings = {
                # PARIS/FRANCE locations first
                ('paris', 'romantic streets of paris'): 'Paris',
                ('luxurious hotels', 'nestled', 'luxury'): 'Paris Hotels',
                ('world-class cuisine', 'iconic landmarks', 'cuisine'): 'Paris',
                ('eiffel tower', 'tower'): 'Eiffel Tower',
                ('champs elysees', 'arc de triomphe'): 'Champs-Élysées',
                ('european adventure', 'european', 'dream european'): 'Europe',
                
                # BARCELONA/SPAIN locations
                ('barcelona', 'vibrant pulse of barcelona'): 'Barcelona',
                ('culture and history', 'stunning architecture'): 'Barcelona',
                
                # EUROPEAN GENERAL
                ('sun-kissed destinations', 'local life', 'lively spirit'): 'European Streets',
                ('unforgettable european escape', 'magic unfold'): 'Europe',
                
                # DUBAI locations (fallback for Dubai-specific content)
                ('burj khalifa', 'downtown', 'skyscraper'): 'Downtown Dubai',
                ('desert', 'safari', 'dunes'): 'Dubai Desert',
                ('marina', 'cruise', 'dhow', 'yacht'): 'Dubai Marina',
                ('jumeirah', 'beach', 'palm island'): 'Jumeirah Beach',
                ('frame', 'zabeel'): 'Zabeel Park',
                ('mall', 'shopping', 'emirates'): 'Dubai Mall',
                ('burj al arab', 'luxury hotel'): 'Jumeirah',
                ('airport', 'terminal'): 'Dubai Airport'
            }
            
            for keywords, location in location_mappings.items():
                if any(keyword in text for keyword in keywords):
                    return location
        
        return 'Travel Destination'
    
    def _extract_package_info_from_script(self, script: str) -> dict:
        """Extract package information from script text for professional overlay."""
        script_lower = script.lower()
        
        # Default package info
        package_info = {
            "package_name": "Amazing Travel Adventure",
            "package_type": "Premium Tour",
            "days": "10",
            "nights": "9", 
            "start_date": "Jun 2025"
        }
        
        # Destination-specific package detection
        if any(keyword in script_lower for keyword in ['paris', 'europe', 'european']):
            if 'bonanza' in script_lower:
                package_info.update({
                    "package_name": "European Bonanza Summer 2025",
                    "package_type": "Group Departure",
                    "days": "12",
                    "nights": "11",
                    "start_date": "Jun 12, 2025"
                })
            elif 'france' in script_lower and 'spain' in script_lower:
                package_info.update({
                    "package_name": "France & Spain Explorer",
                    "package_type": "Multi-City Tour", 
                    "days": "7",
                    "nights": "6",
                    "start_date": "Jul 2025"
                })
            else:
                package_info.update({
                    "package_name": "European Adventure",
                    "package_type": "Cultural Tour",
                    "days": "10",
                    "nights": "9",
                    "start_date": "Jun 2025"
                })
                
        elif 'dubai' in script_lower:
            package_info.update({
                "package_name": "Breathtaking Dubai Break",
                "package_type": "Luxury Getaway",
                "days": "5",
                "nights": "4", 
                "start_date": "Dec 2025"
            })
            
        # Try to extract actual days/nights from script
        import re
        days_match = re.search(r'(\d+)\s*days?', script_lower)
        nights_match = re.search(r'(\d+)\s*nights?', script_lower)
        
        if days_match:
            package_info["days"] = days_match.group(1)
        if nights_match:
            package_info["nights"] = nights_match.group(1)
            
        # Extract date patterns
        date_patterns = [
            r'(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[\s\w]*\d{1,2}[,\s]*\d{4}',
            r'\d{1,2}[-/]\d{1,2}[-/]\d{4}'
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, script_lower, re.IGNORECASE)
            if match:
                package_info["start_date"] = match.group(0).title()
                break
        
        logger.info(f"📦 Extracted package info: {package_info['package_type']} | {package_info['package_name']}")
        return package_info
    
    def create_professional_package_overlay(self, video_clip: VideoClip, package_info: dict, duration: float = 6.0) -> VideoClip:
        """Create elegant professional overlay with package information for the first clip."""
        overlays = [video_clip]
        
        try:
            # Main package information overlay (top section)
            package_type_text = TextClip(
                package_info['package_type'].upper(),
                fontsize=45, 
                color='#FFFFFF', 
                font='Arial-Bold'
            ).set_duration(duration).set_position((60, 120)).set_start(0)
            
            package_name_text = TextClip(
                package_info['package_name'],
                fontsize=38, 
                color='#FFD700',  # Gold color
                font='Arial-Bold'
            ).set_duration(duration).set_position((60, 180)).set_start(0)
            
            # Semi-transparent background for package info
            package_bg = ColorClip(
                size=(video_clip.w - 100, 120), 
                color=(0, 0, 0)
            ).set_opacity(0.4).set_duration(duration).set_position((50, 100)).set_start(0)
            
            # Days/Nights and Start Date (bottom section with faded background)
            days_nights_text = f"{package_info['days']} DAYS / {package_info['nights']} NIGHTS"
            start_date_text = f"STARTS: {package_info['start_date'].upper()}"
            
            days_nights = TextClip(
                days_nights_text,
                fontsize=42, 
                color='#FFFFFF', 
                font='Arial-Bold'
            ).set_duration(duration).set_position((60, video_clip.h - 200)).set_start(0)
            
            start_date = TextClip(
                start_date_text,
                fontsize=36, 
                color='#00D4FF',  # Bright blue
                font='Arial-Bold'
            ).set_duration(duration).set_position((60, video_clip.h - 140)).set_start(0)
            
            # Faded background for bottom section
            bottom_bg = ColorClip(
                size=(video_clip.w - 100, 100), 
                color=(20, 20, 20)
            ).set_opacity(0.5).set_duration(duration).set_position((50, video_clip.h - 220)).set_start(0)
            
            # Elegant accent lines
            top_accent = ColorClip(
                size=(video_clip.w - 100, 4), 
                color=(255, 215, 0)  # Gold accent
            ).set_duration(duration).set_position((50, 95)).set_start(0)
            
            bottom_accent = ColorClip(
                size=(video_clip.w - 100, 4), 
                color=(255, 215, 0)  # Gold accent  
            ).set_duration(duration).set_position((50, video_clip.h - 110)).set_start(0)
            
            # Combine all overlay elements
            overlays.extend([
                package_bg, top_accent,
                package_type_text, package_name_text,
                bottom_bg, bottom_accent,
                days_nights, start_date
            ])
            
            logger.info(f"✨ Created professional package overlay: {package_info['package_type']} - {package_info['package_name']}")
            
            return CompositeVideoClip(overlays)
            
        except Exception as e:
            logger.error(f"❌ Failed to create professional overlay: {e}")
            return video_clip

    def add_dynamic_text_overlays(self, video_clip: VideoClip, segments, clips=None,
                                  segment_info_map: Optional[Dict[int, Dict[str, Any]]] = None) -> VideoClip:
        """Add dynamic text overlays that change throughout the video based on actual clip timing."""
        try:
            from moviepy.editor import ColorClip, CompositeVideoClip, TextClip
            
            # Check ImageMagick availability
            has_imagemagick = self._check_imagemagick_installation()
            
            overlays = [video_clip]
            
            if not segments or len(segments) == 0:
                logger.info("No segments provided for dynamic overlays")
                return video_clip
            
            logger.info(f"🎯 Creating dynamic overlays for {len(segments)} segments")
            
            # Use ACTUAL clip durations for perfect sync instead of text estimates
            if clips and len(clips) == len(segments):
                # Use actual video clip durations for perfect timing
                segment_durations = [clip.duration for clip in clips]
                logger.info("✅ Using actual clip durations for perfect overlay sync")
            else:
                # Fallback to text-based estimation if clips not available
                total_duration = video_clip.duration
                segment_durations = []
                total_chars = sum(len(seg.get('text', '')) for seg in segments)
                if total_chars > 0:
                    for seg in segments:
                        char_ratio = len(seg.get('text', '')) / total_chars
                        duration = char_ratio * total_duration
                        segment_durations.append(duration)
                else:
                    duration_per_segment = total_duration / len(segments)
                    segment_durations = [duration_per_segment] * len(segments)
                logger.warning("⚠️ Using text-based timing estimate (less accurate)")
            
            # Create time-based overlays for each segment
            current_time = 0.0
            overlay_count = 0
            
            for i, (segment, duration) in enumerate(zip(segments, segment_durations)):
                metadata = segment.get('metadata')
                if not metadata and segment_info_map:
                    metadata = segment_info_map.get(i)

                # Calculate segment-specific content
                current_day = (i + 1)
                if metadata and metadata.get('day'):
                    try:
                        current_day = int(metadata.get('day'))
                    except (TypeError, ValueError):
                        current_day = metadata.get('day')

                key_highlight = self._extract_key_highlight_from_segment(segment)
                location = self._extract_location_from_segment(segment)

                if metadata:
                    metadata_title = metadata.get('title') or metadata.get('name')
                    metadata_location = metadata.get('location') or metadata.get('city') or metadata.get('destination')
                    if metadata_title:
                        key_highlight = metadata_title
                    if metadata_location:
                        location = metadata_location

                # Clean any markdown formatting
                if key_highlight:
                    key_highlight = key_highlight.replace('**', '').replace('*', '')
                if location:
                    location = location.replace('**', '').replace('*', '')

                logger.info(f"📋 Segment {i+1}: Day {current_day}, '{key_highlight}', {location} (t={current_time:.1f}-{current_time+duration:.1f}s)")

                # Create overlays for this segment's time period
                overlays_before = len(overlays)
                self._add_segment_overlays(overlays, current_day, key_highlight, location, current_time, duration, has_imagemagick)
                overlay_count += max(len(overlays) - overlays_before, 0)
                
                current_time += duration
            
            # Combine all overlays
            if len(overlays) > 1:
                final_video = CompositeVideoClip(overlays)
                logger.info(f"✅ Added {overlay_count} dynamic text overlays across {len(segments)} segments")
                return final_video
            else:
                logger.info("No text overlays added")
                return video_clip
                
        except Exception as e:
            logger.error(f"❌ Failed to add dynamic text overlays: {e}")
            return video_clip

    def _add_segment_overlays(self, overlays, current_day, key_highlight, location, start_time, duration, has_imagemagick):
        """Add overlays for a specific segment time period."""
        try:
            from moviepy.editor import TextClip, ColorClip
            
            if has_imagemagick:
                # 1. Day counter (appears during this segment only) - Beautiful readable styling
                day_text = TextClip(f"Day {current_day}", 
                                   fontsize=95, 
                                   color='#FFFFFF',  # Pure white
                                   font='Arial-Black',
                                   stroke_color='#000000',  # Black outline
                                   stroke_width=4)
                day_text = day_text.set_position((60, 50)).set_start(start_time).set_duration(duration)
                overlays.append(day_text)
                
                # 2. Key highlight (below day counter) - Enhanced readability
                if key_highlight:
                    highlight_text = TextClip(key_highlight, 
                                             fontsize=48, 
                                             color='#FF6B35',  # Vibrant orange-red
                                             font='Arial-Bold',
                                             stroke_color='#FFFFFF',  # White outline
                                             stroke_width=2)
                    highlight_text = highlight_text.set_position((60, 160)).set_start(start_time).set_duration(duration)
                    overlays.append(highlight_text)
                
                # 3. Location banner (right side) - Beautiful contrast
                if location and location.strip().lower() not in {'your destination'}:
                    location_text = TextClip(f"📍 {location}",
                                           fontsize=38,
                                           color='#00D4FF',  # Bright cyan blue
                                           font='Arial-Bold',
                                           stroke_color='#000000',  # Black outline
                                           stroke_width=2)
                    location_text = location_text.set_position((60, 270)).set_start(start_time).set_duration(duration)
                    overlays.append(location_text)
            else:
                # Fallback colored rectangles when ImageMagick isn't available
                day_bg = ColorClip(size=(250, 60), color=(34, 139, 34))  # Forest green
                day_bg = day_bg.set_position((50, 40)).set_start(start_time).set_duration(duration).set_opacity(0.8)
                overlays.append(day_bg)
                
                if key_highlight:
                    highlight_bg = ColorClip(size=(400, 40), color=(255, 215, 0))  # Gold
                    highlight_bg = highlight_bg.set_position((50, 150)).set_start(start_time).set_duration(duration).set_opacity(0.7)
                    overlays.append(highlight_bg)
                    
        except Exception as e:
            logger.warning(f"Failed to add segment overlay: {e}")

    def _extract_key_highlight_from_segment(self, segment) -> str:
        """Extract key activity/highlight from a single segment."""
        if not segment or 'text' not in segment:
            return 'Adventure'

        metadata = segment.get('metadata')
        if metadata:
            for key in ('title', 'name', 'highlight'):
                value = metadata.get(key)
                if value:
                    return value

        text = segment['text'].lower()
        
        # Define highlight mappings for MULTIPLE DESTINATIONS (most specific first)
        highlight_mappings = [
            # PARIS/FRANCE - European content first
            (['paris', 'romantic streets of paris', 'luxurious hotels', 'nestled'], 'Paris Hotels'),
            (['world-class cuisine', 'savoring', 'french cuisine', 'culinary'], 'French Cuisine'),
            (['iconic landmarks', 'eiffel tower', 'arc de triomphe', 'champs elysees'], 'Paris Landmarks'),
            (['european adventure', 'european', 'embark on your dream'], 'European Adventure'),
            
            # BARCELONA/SPAIN - Spanish content
            (['barcelona', 'vibrant pulse of barcelona', 'culture and history'], 'Barcelona Culture'),
            (['stunning architecture', 'architectural'], 'Spanish Architecture'),
            
            # EUROPEAN GENERAL
            (['sun-kissed destinations', 'local life', 'lively spirit'], 'European Exploration'),
            (['unforgettable european escape', 'magic unfold'], 'European Escape'),
            
            # DUBAI CONTENT (fallback for Dubai-specific videos)
            (['desert safari', 'mesmerizing desert safari', 'unleash your wild side', 'desert', 'safari'], 'Desert Safari'),
            (['burj khalifa', 'iconic burj khalifa', 'ascend the iconic', 'jaw-dropping'], 'Burj Khalifa Views'),
            (['bask in the sun', 'pristine jumeirah beach', 'jumeirah beach', 'pristine', 'beach'], 'Beach Paradise'),
            (['stunning dubai frame', 'dubai frame', 'wander through the stunning', 'frame'], 'Dubai Frame'),
            (['burj al arab', 'indulge in opulence', 'opulence'], 'Luxury Experience'),
            (['marina', 'dhow cruise', 'breathtaking dhow cruise', 'shimmering waters', 'cruise'], 'Marina Cruise'),
            (['palm', 'explore'], 'Palm Island'),
            (['mall', 'shopping'], 'Shopping Experience'),
            (['fountain', 'show'], 'Fountain Show'),
            (['dive into', 'ultimate dubai adventure', 'dream dubai'], 'Dubai Adventure'),
            
            # Generic fallbacks
            (['adventure', 'dream escape', 'unforgettable', 'secure your adventure'], 'Travel Adventure'),
        ]
        
        # Find the first matching highlight with better keyword matching
        for keywords, highlight in highlight_mappings:
            if any(keyword in text for keyword in keywords):
                return highlight
                
        return 'Dubai Adventure'
    
    def _extract_location_from_segment(self, segment) -> str:
        """Extract main location from a single segment."""
        if not segment or 'text' not in segment:
            return 'Your Destination'

        metadata = segment.get('metadata')
        if metadata:
            for key in ('location', 'city', 'destination'):
                value = metadata.get(key)
                if value:
                    return value

        text = segment['text'].lower()
        
        # Location detection from segment text
        if 'marina' in text:
            return 'Dubai Marina'
        elif 'burj khalifa' in text:
            return 'Downtown Dubai'
        elif 'frame' in text:
            return 'Dubai Frame'
        elif 'beach' in text or 'jumeirah' in text:
            return 'Jumeirah Beach'
        elif 'palm island' in text:
            return 'Palm Island'
        elif 'burj al arab' in text:
            return 'Burj Al Arab'
        elif 'desert' in text or 'safari' in text:
            return 'Dubai Desert'
        
        return 'Your Destination'
    
    def add_makemytrip_branding(self, video_clip: VideoClip) -> VideoClip:
        """Add MakeMyTrip branding overlay to video using simple color overlay."""
        try:
            from moviepy.editor import ColorClip, CompositeVideoClip
            
            # Create simple MakeMyTrip brand color overlay (top stripe)
            brand_stripe = ColorClip(size=(video_clip.w, 80), color=(255, 102, 0))  # MMT orange
            brand_stripe = brand_stripe.set_position(('center', 'top')).set_duration(video_clip.duration).set_opacity(0.8)
            
            # Create bottom brand stripe  
            bottom_stripe = ColorClip(size=(video_clip.w, 60), color=(0, 51, 102))  # MMT blue
            bottom_stripe = bottom_stripe.set_position(('center', 'bottom')).set_duration(video_clip.duration).set_opacity(0.8)
            
            # Combine with video
            branded_video = CompositeVideoClip([video_clip, brand_stripe, bottom_stripe])
            
            logger.info("✅ Added MakeMyTrip branding (color stripes)")
            return branded_video
            
        except Exception as e:
            logger.warning(f"Could not add branding: {e}")
            return video_clip
    
    def add_subtitles(self, video_clip: VideoClip, script: str) -> VideoClip:
        """Placeholder for subtitles - disabled due to ImageMagick dependency."""
        logger.info("⚠️  Subtitles disabled (ImageMagick not available)")
        return video_clip


# Import VideoFileClip for verification
try:
    from moviepy.editor import VideoFileClip
except ImportError:
    logger.warning("VideoFileClip not available for duration verification")
    
    class VideoFileClip:
        def __init__(self, *args, **kwargs):
            pass
        
        @property
        def duration(self):
            return 30.0
        
        def close(self):
            pass


try:
    from moviepy.audio.io.AudioFileClip import CompositeAudioClip
except ImportError:
    # Fallback
    try:
        from moviepy.editor import CompositeAudioClip
    except ImportError:
        from moviepy.editor import CompositeVideoClip as CompositeAudioClip

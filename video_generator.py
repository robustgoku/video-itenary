"""
Video Generator module for creating itinerary videos using MoviePy.
"""

from moviepy.editor import (
    VideoClip,
    ImageClip,
    TextClip,
    ColorClip,
    CompositeVideoClip,
    concatenate_videoclips,
    AudioFileClip,
    VideoFileClip,
)
from moviepy.video.fx.fadein import fadein
from moviepy.video.fx.fadeout import fadeout
import os
from pathlib import Path
from typing import List, Optional, Dict, Any, Tuple
import logging
from PIL import Image
import json

logger = logging.getLogger(__name__)


class VideoGenerator:
    """Generate video from images, text, and audio."""
    
    def __init__(self, output_dir: str = "output_videos"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Video settings
        self.video_settings = {
            'resolution': (1920, 1080),  # Full HD
            'fps': 24,
            'codec': 'libx264',
            'audio_codec': 'aac',
            'bitrate': '5000k'
        }
        
        # Timing settings (in seconds)
        self.timing_settings = {
            'title_duration': 3,
            'image_duration': 4,
            # Use hard cuts by default to prevent overlay text from
            # overlapping between segments. Adjust if fades are desired.
            'transition_duration': 0.0,
            'text_display_duration': 2
        }
    
    def prepare_image(self, image_path: str, target_size: Tuple[int, int] = None) -> str:
        """Prepare image for video (resize, format)."""
        if not target_size:
            target_size = self.video_settings['resolution']
        
        try:
            img = Image.open(image_path)
            
            # Convert to RGB if necessary
            if img.mode != 'RGB':
                img = img.convert('RGB')
            
            # Resize while maintaining aspect ratio
            img_width, img_height = img.size
            target_width, target_height = target_size
            
            # Calculate scaling to fit within target size
            scale = min(target_width / img_width, target_height / img_height)
            new_width = int(img_width * scale)
            new_height = int(img_height * scale)
            
            img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
            
            # Create a new image with target size and center the resized image
            new_img = Image.new('RGB', target_size, (0, 0, 0))  # Black background
            paste_x = (target_width - new_width) // 2
            paste_y = (target_height - new_height) // 2
            new_img.paste(img, (paste_x, paste_y))
            
            # Save processed image
            processed_path = str(Path(image_path).parent / f"processed_{Path(image_path).name}")
            new_img.save(processed_path)
            
            return processed_path
            
        except Exception as e:
            logger.error(f"Error processing image {image_path}: {e}")
            return image_path
    
    def create_text_clip(self, text: str, duration: float, 
                        font_size: int = 50, color: str = 'white',
                        position: str = 'center') -> Optional[TextClip]:
        """Create a text clip for overlay."""
        try:
            text_clip = TextClip(
                text,
                fontsize=font_size,
                color=color,
                font='Arial-Bold'  # Fallback to default if Arial not available
            ).set_duration(duration).set_position(position)
            
            return text_clip
            
        except Exception as e:
            logger.warning(f"Error creating text clip with Arial: {e}")
            try:
                # Fallback to default font
                text_clip = TextClip(
                    text,
                    fontsize=font_size,
                    color=color
                ).set_duration(duration).set_position(position)
                
                return text_clip
            except Exception as e2:
                logger.warning(f"Error creating text clip with default font: {e2}")
                # If text clips fail completely, return None
                # We'll handle this in the calling code
                return None
    
    def create_image_sequence(self, image_paths: List[str], 
                             durations: List[float] = None,
                             texts: List[str] = None) -> List[VideoClip]:
        """Create a sequence of image clips with optional text overlays."""
        clips = []
        
        if not durations:
            durations = [self.timing_settings['image_duration']] * len(image_paths)
        else:
            durations = list(durations)
            if durations:
                # Pad missing durations by repeating the last known value so
                # that each image has an explicit duration. This prevents the
                # ``zip`` truncation behaviour that previously caused overlay
                # text to drift out of sync with the visuals when callers
                # supplied fewer durations than images.
                last_duration = durations[-1]
                durations.extend([last_duration] * (len(image_paths) - len(durations)))
            else:
                durations = [self.timing_settings['image_duration']] * len(image_paths)

        if not texts:
            texts = [''] * len(image_paths)
        else:
            texts = list(texts)
            if len(texts) < len(image_paths):
                # Fill any missing overlay entries with blanks so images later
                # in the sequence never inherit text meant for other frames.
                texts.extend([''] * (len(image_paths) - len(texts)))

        for i, image_path in enumerate(image_paths):
            duration = durations[i] if i < len(durations) else self.timing_settings['image_duration']
            text = texts[i] if i < len(texts) else ''
            try:
                # Prepare image
                processed_image = self.prepare_image(image_path)

                # Create image clip
                img_clip = ImageClip(processed_image).set_duration(duration)
                
                # Add fade transitions
                if i > 0:  # Fade in for all but first clip
                    img_clip = fadein(img_clip, self.timing_settings['transition_duration'])
                if i < len(image_paths) - 1:  # Fade out for all but last clip
                    img_clip = fadeout(img_clip, self.timing_settings['transition_duration'])
                
                # Add text overlay if provided
                if text and text.strip():
                    text_clip = self.create_text_clip(
                        text, 
                        duration,
                        position=('center', 'bottom')
                    )
                    if text_clip:  # Only add text if clip creation succeeded
                        img_clip = CompositeVideoClip([img_clip, text_clip])
                
                clips.append(img_clip)
                
            except Exception as e:
                logger.error(f"Error creating clip from image {image_path}: {e}")
                continue
        
        return clips
    
    def create_title_sequence(self, title: str, subtitle: str = "", 
                             background_image: str = None) -> VideoClip:
        """Create title sequence for the video."""
        duration = self.timing_settings['title_duration']
        
        if background_image and os.path.exists(background_image):
            # Use provided background image
            processed_bg = self.prepare_image(background_image)
            bg_clip = ImageClip(processed_bg).set_duration(duration)
        else:
            # Create solid color background
            bg_clip = ColorClip(
                size=self.video_settings['resolution'], 
                color=(25, 25, 112),  # Midnight blue
                duration=duration
            )
        
        # Try to create title text, but don't fail if ImageMagick isn't available
        clips_to_composite = [bg_clip]
        
        try:
            title_clip = self.create_text_clip(
                title,
                duration,
                font_size=80,
                position=('center', 'center')
            )
            
            if title_clip:
                clips_to_composite.append(title_clip)
            
            # Add subtitle if provided
            if subtitle:
                subtitle_clip = self.create_text_clip(
                    subtitle,
                    duration,
                    font_size=40,
                    position=('center', 0.7)  # Relative position below title
                )
                if subtitle_clip:
                    clips_to_composite.append(subtitle_clip)
        except Exception as e:
            logger.warning(f"Could not create text overlay for title sequence: {e}")
            # Continue with just the background
        
        title_sequence = CompositeVideoClip(clips_to_composite)
        
        return title_sequence
    
    def sync_audio_with_video(self, video_clip: VideoClip, 
                             audio_path: str) -> VideoClip:
        """Synchronize audio with video clip."""
        try:
            if os.path.exists(audio_path):
                audio_clip = AudioFileClip(audio_path)
                
                # Adjust video duration to match audio if necessary
                if video_clip.duration != audio_clip.duration:
                    if video_clip.duration > audio_clip.duration:
                        # Video is longer, trim it
                        video_clip = video_clip.subclip(0, audio_clip.duration)
                    else:
                        # Audio is longer, extend video by looping the last frame
                        last_frame = video_clip.to_ImageClip(t=video_clip.duration-0.1)
                        extension = last_frame.set_duration(audio_clip.duration - video_clip.duration)
                        video_clip = concatenate_videoclips([video_clip, extension])
                
                # Set audio
                video_clip = video_clip.set_audio(audio_clip)
                
                return video_clip
            else:
                logger.warning(f"Audio file not found: {audio_path}")
                return video_clip
                
        except Exception as e:
            logger.error(f"Error syncing audio {audio_path}: {e}")
            return video_clip
    
    def create_itinerary_video(self, 
                              image_paths: List[str],
                              audio_path: str,
                              title: str = "Your Travel Itinerary",
                              subtitle: str = "",
                              output_filename: str = "itinerary_video.mp4",
                              segment_texts: List[str] = None) -> Optional[str]:
        """Create complete itinerary video."""
        
        try:
            clips = []
            
            # Create title sequence
            title_bg = image_paths[0] if image_paths else None
            title_seq = self.create_title_sequence(title, subtitle, title_bg)
            clips.append(title_seq)
            
            # Create main content clips
            if image_paths:
                remove_title_image = len(image_paths) > 1
                main_image_paths = image_paths[1:] if remove_title_image else image_paths

                main_texts = None
                if segment_texts:
                    segment_texts_list = list(segment_texts)
                    if remove_title_image and len(segment_texts_list) == len(image_paths):
                        # Drop the first overlay entry when the first image is
                        # reused as the title background so that text remains
                        # aligned with the subsequent visuals.
                        main_texts = segment_texts_list[1:]
                    else:
                        main_texts = segment_texts_list

                if main_image_paths:
                    if main_texts and len(main_texts) > len(main_image_paths):
                        main_texts = main_texts[:len(main_image_paths)]

                    main_clips = self.create_image_sequence(
                        main_image_paths,
                        texts=main_texts
                    )
                    clips.extend(main_clips)
            
            # Concatenate all clips
            if clips:
                final_video = concatenate_videoclips(clips)
                
                # Add audio if provided
                if audio_path and os.path.exists(audio_path):
                    final_video = self.sync_audio_with_video(final_video, audio_path)
                
                # Set video properties
                final_video = final_video.set_fps(self.video_settings['fps'])
                
                # Export video
                output_path = str(self.output_dir / output_filename)
                
                logger.info(f"Exporting video to {output_path}")
                final_video.write_videofile(
                    output_path,
                    codec=self.video_settings['codec'],
                    audio_codec=self.video_settings['audio_codec'],
                    bitrate=self.video_settings['bitrate'],
                    verbose=False,
                    logger=None  # Suppress moviepy logs
                )
                
                # Clean up
                final_video.close()
                
                logger.info(f"Video created successfully: {output_path}")
                return output_path
            
            else:
                logger.error("No clips created for video")
                return None
                
        except Exception as e:
            logger.error(f"Error creating video: {e}")
            return None
    
    def create_slideshow_video(self,
                              image_paths: List[str],
                              audio_paths: List[str] = None,
                              output_filename: str = "slideshow.mp4",
                              texts: List[str] = None) -> Optional[str]:
        """Create a slideshow-style video with synchronized audio segments.

        Optionally overlay text for each image when ``texts`` is provided.
        """
        
        try:
            if not image_paths:
                logger.error("No images provided for slideshow")
                return None
            
            clips = []
            current_time = 0
            
            if not texts:
                texts = [""] * len(image_paths)

            for i, (image_path, text) in enumerate(zip(image_paths, texts)):
                # Determine duration based on audio if available
                duration = self.timing_settings['image_duration']
                
                if audio_paths and i < len(audio_paths) and os.path.exists(audio_paths[i]):
                    try:
                        audio_clip = AudioFileClip(audio_paths[i])
                        duration = audio_clip.duration
                        audio_clip.close()
                    except:
                        pass
                
                # Create image clip
                processed_image = self.prepare_image(image_path)
                img_clip = ImageClip(processed_image).set_duration(duration)
                
                # Add transitions
                if i > 0:
                    img_clip = img_clip.fx(fadein, self.timing_settings['transition_duration'])
                if i < len(image_paths) - 1:
                    img_clip = img_clip.fx(fadeout, self.timing_settings['transition_duration'])
                
                # Add text overlay if provided
                if text and text.strip():
                    text_clip = self.create_text_clip(
                        text,
                        duration,
                        position=('center', 'bottom')
                    )
                    if text_clip:
                        img_clip = CompositeVideoClip([img_clip, text_clip])

                # Add audio if available
                if audio_paths and i < len(audio_paths) and os.path.exists(audio_paths[i]):
                    audio_clip = AudioFileClip(audio_paths[i])
                    img_clip = img_clip.set_audio(audio_clip)
                
                clips.append(img_clip)
            
            # Concatenate clips
            final_video = concatenate_videoclips(clips)
            final_video = final_video.set_fps(self.video_settings['fps'])
            
            # Export
            output_path = str(self.output_dir / output_filename)
            
            logger.info(f"Creating slideshow video: {output_path}")
            final_video.write_videofile(
                output_path,
                codec=self.video_settings['codec'],
                audio_codec=self.video_settings['audio_codec'],
                verbose=False,
                logger=None
            )
            
            final_video.close()
            
            logger.info(f"Slideshow created successfully: {output_path}")
            return output_path
            
        except Exception as e:
            logger.error(f"Error creating slideshow: {e}")
            return None

    def create_slideshow_from_segments(self,
                                       segments: List[dict],
                                       output_filename: str = "slideshow.mp4",
                                       fail_on_sync_mismatch: bool = True) -> Optional[str]:

        """Create a slideshow video from segment metadata.

        Supports both static images and pre-downloaded video clips. Each
        segment should contain ``image`` or ``video`` along with ``audio`` and
        optional ``overlay`` text.

        Args:
            segments: List of segment metadata dictionaries.
            output_filename: Name of the video file to create.
            fail_on_sync_mismatch: When ``True`` (default), any narration
                mismatches detected by :meth:`validate_narration_sync` will
                raise a ``ValueError``. Set to ``False`` to bypass this check
                during development runs.
        """

        silent_segs = [seg.get("type") for seg in segments if seg.get("missing_narration")]
        if silent_segs and not allow_silent:
            logger.error(
                "Silent audio detected for segments: %s", ", ".join(silent_segs)
            )
            return None

        try:
            clips: List[VideoClip] = []
            for i, seg in enumerate(segments):
                media_clip: Optional[VideoClip] = None
                overlay = seg.get("overlay", "")
                audio_path = seg.get("audio")

                if seg.get("video") and os.path.exists(seg["video"]):
                    media_clip = VideoFileClip(seg["video"])
                elif seg.get("image") and os.path.exists(seg["image"]):
                    duration = self.timing_settings['image_duration']
                    if audio_path and os.path.exists(audio_path):
                        try:
                            audio_clip = AudioFileClip(audio_path)
                            duration = audio_clip.duration
                            audio_clip.close()
                        except Exception:
                            pass
                    processed_image = self.prepare_image(seg["image"])
                    media_clip = ImageClip(processed_image).set_duration(duration)
                else:
                    continue

                td = self.timing_settings['transition_duration']
                if td > 0:
                    if i > 0:
                        media_clip = media_clip.fx(fadein, td)
                    if i < len(segments) - 1:
                        media_clip = media_clip.fx(fadeout, td)


                if overlay and overlay.strip():
                    text_clip = self.create_text_clip(
                        overlay,
                        media_clip.duration,
                        position=('center', 'bottom')
                    )
                    if text_clip:
                        media_clip = CompositeVideoClip([media_clip, text_clip])

                if audio_path and os.path.exists(audio_path):
                    media_clip = self.sync_audio_with_video(media_clip, audio_path)

                clips.append(media_clip)

            if not clips:
                logger.error("No clips created for video")
                return None

            final_video = concatenate_videoclips(clips)
            final_video = final_video.set_fps(self.video_settings['fps'])
            output_path = str(self.output_dir / output_filename)
            final_video.write_videofile(
                output_path,
                codec=self.video_settings['codec'],
                audio_codec=self.video_settings['audio_codec'],
                bitrate=self.video_settings['bitrate'],
                verbose=False,
                logger=None,
            )
            final_video.close()

            # Run narration sync validation and store results
            validation = self.validate_narration_sync(segments)
            mismatches = [v.get("destination") for v in validation if not v.get("match")]
            if validation:
                try:
                    report_path = self.output_dir / f"{Path(output_filename).stem}_validation.json"
                    report_data = {
                        "results": validation,
                        "mismatches": mismatches,
                        "all_matched": len(mismatches) == 0,
                    }
                    report_path.write_text(json.dumps(report_data, indent=2))
                except Exception:
                    pass

            if mismatches:
                summary = ", ".join(filter(None, mismatches))
                logger.error(f"Narration sync mismatches: {summary}")
                if fail_on_sync_mismatch:
                    raise ValueError(f"Narration sync mismatches: {summary}")

            return output_path
        except Exception as e:
            logger.error(f"Error creating slideshow from segments: {e}")
            return None

    def validate_narration_sync(self, segments: List[dict]) -> List[dict]:
        """Transcribe audio segments and verify destination names appear."""
        results = []
        try:
            import speech_recognition as sr
        except Exception:
            logger.warning("speech_recognition not available; skipping validation")
            return results

        recognizer = sr.Recognizer()
        for seg in segments:
            if seg.get("type") != "destination" or not seg.get("audio"):
                continue
            expected = str(seg.get("meta", "")).lower()
            try:
                with sr.AudioFile(seg["audio"]) as source:
                    audio = recognizer.record(source)
                transcript = recognizer.recognize_google(audio)
            except Exception:
                transcript = ""
            results.append({
                "destination": expected,
                "transcript": transcript,
                "match": expected in transcript.lower()
            })
        return results
    
    def cleanup_temp_files(self, temp_paths: List[str]):
        """Clean up temporary processed files."""
        for path in temp_paths:
            try:
                if os.path.exists(path) and "processed_" in os.path.basename(path):
                    os.remove(path)
            except Exception as e:
                logger.warning(f"Could not remove temp file {path}: {e}")

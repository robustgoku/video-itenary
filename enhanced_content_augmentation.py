"""
Enhanced Content Augmentation with real image APIs, music, and cinematic 3-minute video optimization.
"""

import requests
import json
import os
from typing import List, Optional, Dict, Any, Tuple
from pathlib import Path
import logging
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
import io
import tempfile
import time
from urllib.parse import quote_plus

from destination_utils import normalize_destination_names, normalize_destination_pairs
from video_downloader import create_video_downloader

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv()  # Load .env file from current directory
except ImportError:
    pass  # dotenv not installed, fallback to system env vars

logger = logging.getLogger(__name__)


class EnhancedContentAugmenter:
    """Enhanced content augmenter with real APIs and music support."""
    
    def __init__(self, output_dir: str = "enhanced_assets", 
                 unsplash_key: Optional[str] = None,
                 pexels_key: Optional[str] = None):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # API keys
        self.unsplash_key = unsplash_key
        self.pexels_key = pexels_key
        
        # API URLs
        self.unsplash_api_url = "https://api.unsplash.com/search/photos"
        self.pexels_api_url = "https://api.pexels.com/v1/search"
        
        # Cache for downloaded images
        self.image_cache = {}
        
        # Video downloader for real video content
        self.video_downloader = create_video_downloader()
        
        # Cache for downloaded videos
        self.video_cache = {}
        
        # Free music sources (for demo - replace with licensed music)
        self.free_music_urls = [
            "https://www.soundjay.com/misc/sounds/magic-chime.mp3",  # Example
            # Add more free music URLs or local files
        ]
        
        # Optimized 30-second complete itinerary settings
        self.cinematic_video_settings = {
            'max_duration': 30,   # Exactly 30 seconds
            'max_images': 10,     # Efficient image count for 30s
            'max_videos': 3,      # Real video clips for dynamic content
            'smooth_transitions': True,
            'fast_paced': True,   # Quick transitions to cover everything
            'min_images_per_destination': 1,  # One image per destination for efficiency
            'image_categories': ['landscape', 'architecture', 'culture', 'food', 'people', 'transport']
        }
        
        # Quick test settings (5-10 seconds)
        self.quick_test_settings = {
            'max_duration': 10,   # 5-10 seconds for quick testing
            'max_images': 3,      # Just 3 images for speed
            'max_videos': 1,      # One video clip
            'simple_mode': True,  # Skip complex effects
            'fast_generation': True
        }
    
    def download_image(self, url: str, filename: str) -> Optional[str]:
        """Download an image from URL and save it."""
        try:
            if url in self.image_cache:
                return self.image_cache[url]
            
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            
            response = requests.get(url, headers=headers, timeout=10)
            if response.status_code == 200:
                image_path = self.output_dir / filename
                with open(image_path, 'wb') as f:
                    f.write(response.content)
                
                self.image_cache[url] = str(image_path)
                logger.info(f"Downloaded image: {filename}")
                return str(image_path)
                
        except Exception as e:
            logger.error(f"Error downloading image from {url}: {e}")
        
        return None
    
    def search_unsplash_images(self, query: str, count: int = 1) -> List[str]:
        """Search for images on Unsplash."""
        if not self.unsplash_key:
            logger.warning("No Unsplash API key provided")
            return []
        
        try:
            headers = {"Authorization": f"Client-ID {self.unsplash_key}"}
            params = {
                "query": query,
                "per_page": count,
                "orientation": "landscape",
                "order_by": "popular"
            }
            
            response = requests.get(self.unsplash_api_url, headers=headers, params=params, timeout=10)
            if response.status_code == 200:
                data = response.json()
                image_paths = []
                
                for i, photo in enumerate(data.get("results", [])[:count]):
                    image_url = photo["urls"]["regular"]
                    filename = f"unsplash_{query.replace(' ', '_')}_{i}.jpg"
                    image_path = self.download_image(image_url, filename)
                    if image_path:
                        image_paths.append(image_path)
                
                return image_paths
            
        except Exception as e:
            logger.error(f"Error searching Unsplash for '{query}': {e}")
        
        return []
    
    def search_pexels_images(self, query: str, count: int = 1) -> List[str]:
        """Search for images on Pexels."""
        if not self.pexels_key:
            logger.warning("No Pexels API key provided")
            return []
        
        try:
            headers = {"Authorization": self.pexels_key}
            params = {
                "query": query,
                "per_page": count,
                "orientation": "landscape"
            }
            
            response = requests.get(self.pexels_api_url, headers=headers, params=params, timeout=10)
            if response.status_code == 200:
                data = response.json()
                image_paths = []
                
                for i, photo in enumerate(data.get("photos", [])[:count]):
                    image_url = photo["src"]["large"]
                    filename = f"pexels_{query.replace(' ', '_')}_{i}.jpg"
                    image_path = self.download_image(image_url, filename)
                    if image_path:
                        image_paths.append(image_path)
                
                return image_paths
            
        except Exception as e:
            logger.error(f"Error searching Pexels for '{query}': {e}")
        
        return []
    
    def get_destination_image(self, destination: str) -> Optional[str]:
        """Get real image for a destination."""
        # Clean up destination name
        clean_dest = destination.replace(',', '').strip()
        
        # Try multiple search terms
        search_terms = [
            f"{clean_dest} travel destination",
            f"{clean_dest} tourist attraction",
            f"{clean_dest} cityscape",
            clean_dest
        ]
        
        for term in search_terms:
            # Try Unsplash first
            images = self.search_unsplash_images(term, 1)
            if images:
                return self.enhance_image(images[0], f"📍 {destination}")
            
            # Try Pexels as fallback
            images = self.search_pexels_images(term, 1)
            if images:
                return self.enhance_image(images[0], f"📍 {destination}")
        
        # Fallback to enhanced placeholder
        return self.create_enhanced_placeholder("destination", f"📍 {destination}")
    
    def get_flight_image(self, flight_info) -> Optional[str]:
        """Get real image for flight/airplane."""
        search_terms = [
            "airplane flying clouds",
            "commercial aircraft sky",
            "plane sunset travel",
            "aviation aircraft"
        ]
        
        for term in search_terms:
            # Try APIs
            images = self.search_unsplash_images(term, 1)
            if not images:
                images = self.search_pexels_images(term, 1)
            
            if images:
                text = f"✈️ {flight_info.departure_city} → {flight_info.arrival_city}"
                return self.enhance_image(images[0], text)
        
        # Fallback
        return self.create_enhanced_placeholder("flight", f"✈️ Flight {flight_info.flight_number}")
    
    def get_hotel_image(self, hotel_name: str, location: str = "") -> Optional[str]:
        """Get real image for hotel."""
        # Try specific hotel first
        hotel_terms = [
            f"{hotel_name} hotel",
            f"luxury hotel {location}",
            f"hotel room {location}",
            "hotel exterior luxury",
            "hotel lobby elegant"
        ]
        
        for term in hotel_terms:
            images = self.search_unsplash_images(term, 1)
            if not images:
                images = self.search_pexels_images(term, 1)
            
            if images:
                return self.enhance_image(images[0], f"🏨 {hotel_name}")
        
        return self.create_enhanced_placeholder("hotel", f"🏨 {hotel_name}")
    
    def enhance_image(self, image_path: str, overlay_text: str) -> str:
        """Enhance image with fun effects and overlay text."""
        try:
            # Open and process image
            with Image.open(image_path) as img:
                # Convert to RGB
                img = img.convert('RGB')
                
                # Resize to video dimensions
                img = img.resize((1920, 1080), Image.Resampling.LANCZOS)
                
                # Add subtle enhancements
                enhancer = ImageEnhance.Brightness(img)
                img = enhancer.enhance(1.1)  # Slightly brighter
                
                enhancer = ImageEnhance.Color(img)
                img = enhancer.enhance(1.2)  # More vibrant
                
                # Add gradient overlay for text readability
                overlay = Image.new('RGBA', img.size, (0, 0, 0, 0))
                draw = ImageDraw.Draw(overlay)
                
                # Bottom gradient
                gradient_height = 200
                for y in range(gradient_height):
                    alpha = int(150 * (gradient_height - y) / gradient_height)
                    draw.rectangle([0, img.height - y - 1, img.width, img.height - y], 
                                 fill=(0, 0, 0, alpha))
                
                # Composite with gradient
                img = Image.alpha_composite(img.convert('RGBA'), overlay).convert('RGB')
                
                # Add text overlay
                draw = ImageDraw.Draw(img)
                
                try:
                    font = ImageFont.truetype("/System/Library/Fonts/Arial.ttf", 60)
                    shadow_font = ImageFont.truetype("/System/Library/Fonts/Arial.ttf", 60)
                except:
                    font = ImageFont.load_default()
                    shadow_font = font
                
                # Calculate text position
                text_bbox = draw.textbbox((0, 0), overlay_text, font=font)
                text_width = text_bbox[2] - text_bbox[0]
                text_height = text_bbox[3] - text_bbox[1]
                
                x = (img.width - text_width) // 2
                y = img.height - text_height - 30
                
                # Draw text shadow
                shadow_offset = 3
                draw.text((x + shadow_offset, y + shadow_offset), overlay_text, 
                         fill=(0, 0, 0, 128), font=shadow_font)
                
                # Draw main text
                draw.text((x, y), overlay_text, fill=(255, 255, 255), font=font)
                
                # Save enhanced image
                enhanced_path = str(Path(image_path).parent / f"enhanced_{Path(image_path).name}")
                img.save(enhanced_path, quality=95)
                
                return enhanced_path
                
        except Exception as e:
            logger.error(f"Error enhancing image {image_path}: {e}")
            return image_path
    
    def create_enhanced_placeholder(self, category: str, text: str) -> str:
        """Create enhanced placeholder with gradients and effects."""
        width, height = 1920, 1080
        
        # Color schemes for different categories
        color_schemes = {
            'destination': [(34, 139, 34), (50, 205, 50)],  # Green gradient
            'flight': [(25, 25, 112), (100, 149, 237)],     # Blue gradient
            'hotel': [(139, 69, 19), (205, 133, 63)],       # Brown gradient
            'default': [(70, 130, 180), (135, 206, 250)]    # Steel blue gradient
        }
        
        colors = color_schemes.get(category, color_schemes['default'])
        
        # Create gradient background
        img = Image.new('RGB', (width, height))
        draw = ImageDraw.Draw(img)
        
        for y in range(height):
            # Interpolate between colors
            ratio = y / height
            r = int(colors[0][0] * (1 - ratio) + colors[1][0] * ratio)
            g = int(colors[0][1] * (1 - ratio) + colors[1][1] * ratio)
            b = int(colors[0][2] * (1 - ratio) + colors[1][2] * ratio)
            
            draw.line([(0, y), (width, y)], fill=(r, g, b))
        
        # Add decorative elements
        self.add_decorative_elements(draw, width, height, category)
        
        # Add text with better styling
        self.add_styled_text(draw, text, width, height)
        
        # Save placeholder
        filename = f"enhanced_placeholder_{category}_{hash(text) % 10000}.png"
        image_path = self.output_dir / filename
        img.save(image_path, quality=95)
        
        return str(image_path)
    
    def add_decorative_elements(self, draw: ImageDraw.Draw, width: int, height: int, category: str):
        """Add decorative elements based on category."""
        # Add subtle geometric patterns
        if category == 'flight':
            # Add airplane trail effect
            for i in range(5):
                y = height // 3 + i * 20
                x_start = width // 4
                x_end = 3 * width // 4
                draw.line([(x_start, y), (x_end, y)], fill=(255, 255, 255, 50), width=2)
        
        elif category == 'hotel':
            # Add building silhouette effect
            for i in range(10):
                x = width // 10 + i * (width // 12)
                h = height // 6 + (i % 3) * 50
                draw.rectangle([x, height - h, x + 30, height], fill=(255, 255, 255, 30))
        
        elif category == 'destination':
            # Add location pins
            for i in range(3):
                x = width // 4 + i * (width // 4)
                y = height // 4 + i * 50
                draw.ellipse([x - 10, y - 10, x + 10, y + 10], fill=(255, 255, 255, 80))
    
    def add_styled_text(self, draw: ImageDraw.Draw, text: str, width: int, height: int):
        """Add styled text with shadow and effects."""
        try:
            font_size = 72
            font = ImageFont.truetype("/System/Library/Fonts/Arial.ttf", font_size)
        except:
            font = ImageFont.load_default()
        
        # Calculate text position
        text_bbox = draw.textbbox((0, 0), text, font=font)
        text_width = text_bbox[2] - text_bbox[0]
        text_height = text_bbox[3] - text_bbox[1]
        
        x = (width - text_width) // 2
        y = (height - text_height) // 2
        
        # Draw text shadow
        shadow_offset = 4
        draw.text((x + shadow_offset, y + shadow_offset), text, 
                 fill=(0, 0, 0, 180), font=font)
        
        # Draw main text
        draw.text((x, y), text, fill=(255, 255, 255), font=font)
        
        # Add text outline
        outline_width = 2
        for adj_x in range(-outline_width, outline_width + 1):
            for adj_y in range(-outline_width, outline_width + 1):
                if adj_x != 0 or adj_y != 0:
                    draw.text((x + adj_x, y + adj_y), text, 
                             fill=(0, 0, 0, 100), font=font)
    
    def get_background_music(self, duration: float = 30.0) -> Optional[str]:
        """Get or create background music for the video."""
        music_path = self.output_dir / "background_music.mp3"
        
        # For demo purposes, create a simple tone or use a local file
        # In production, you'd use licensed music or music generation APIs
        
        try:
            # Check if we have a local music file
            local_music_files = [
                "music/upbeat.mp3",
                "music/travel.mp3", 
                "assets/background.mp3"
            ]
            
            for music_file in local_music_files:
                if Path(music_file).exists():
                    logger.info(f"Using local music file: {music_file}")
                    return str(Path(music_file))
            
            # Try to generate a simple upbeat pattern (requires additional libraries)
            # This is a placeholder - in production use licensed music
            logger.warning("No background music found. Video will be created without music.")
            return None
            
        except Exception as e:
            logger.error(f"Error handling background music: {e}")
            return None
    
    def create_cinematic_timeline(self, itinerary_data) -> Dict[str, Any]:
        """Create optimized timeline for cinematic 3-minute video."""
        timeline = {
            'total_duration': 30,   # Exactly 30 seconds
            'segments': [],
            'music_duration': 30
        }
        
        # Quick intro (3 seconds) - Efficient opening
        timeline['segments'].append({
            'type': 'intro',
            'duration': 3,
            'content': 'Complete European Itinerary',
            'visuals': 'destination_montage'
        })
        
        # Rapid flight overview (8 seconds total) - Cover all flights efficiently
        flight_count = len(itinerary_data.flights)
        if flight_count > 0:
            flight_time_per = min(2, 8 / min(flight_count, 4))  # Max 2s per flight, 8s total
            for i, flight in enumerate(itinerary_data.flights[:4]):  # Top 4 flights
                timeline['segments'].append({
                    'type': 'flight',
                    'duration': flight_time_per,
                    'content': flight,
                    'transition': 0.5,
                    'visuals': 'quick_flight_view'
                })
        
        # Destination highlights (12 seconds total) - Cover all major destinations
        destination_pairs = normalize_destination_pairs(getattr(itinerary_data, 'destinations', []))
        if destination_pairs:
            dest_count = min(len(destination_pairs), 6)
            dest_time_per = 12 / dest_count if dest_count > 0 else 2

            for day, dest in destination_pairs[:6]:  # Top 6 destinations
                timeline['segments'].append({
                    'type': 'destination_showcase',
                    'duration': dest_time_per,
                    'content': dest,
                    'transition': 0.5,
                    'visuals': 'quick_destination_view'
                })
        
        # Hotel overview (5 seconds) - Cover accommodations
        hotel_count = len(itinerary_data.hotels)
        if hotel_count > 0:
            hotel_time_per = 5 / min(hotel_count, 3)  # 5s total for hotels
            for hotel in itinerary_data.hotels[:3]:  # Top 3 hotels
                timeline['segments'].append({
                    'type': 'hotel',
                    'duration': hotel_time_per,
                    'content': hotel,
                    'transition': 0.3,
                    'visuals': 'quick_hotel_view'
                })
        
        # Calculate remaining time for outro
        current_duration = sum(s['duration'] for s in timeline['segments'])
        remaining_time = 30 - current_duration
        
        logger.info(f"Timeline duration: {current_duration:.1f}s, Remaining: {remaining_time:.1f}s")
        
        # Quick outro with remaining time
        if remaining_time > 0.5:
            timeline['segments'].append({
                'type': 'outro',
                'duration': remaining_time,
                'content': 'Book Now!',
                'transition': 0.3,
                'visuals': 'call_to_action'
            })
        
        # Final verification - ensure exactly 30s
        final_duration = sum(s['duration'] for s in timeline['segments'])
        logger.info(f"Final 30s timeline duration: {final_duration:.1f}s")
        
        return timeline
    
    def generate_travel_videos(self, itinerary_data, quick_test: bool = False) -> List[str]:
        """Generate travel videos for the itinerary."""
        video_paths = []
        
        if quick_test:
            logger.info("🎬 Quick test mode: downloading 1 sample video")
            # Just get one quick video for testing
            videos = self.video_downloader.get_travel_videos(["travel adventure"])
            video_paths.extend(videos[:1])
        else:
            logger.info("🎬 Downloading travel videos...")
            
            # Get flight videos
            if itinerary_data.flights:
                flight_videos = self.video_downloader.get_flight_videos()
                video_paths.extend(flight_videos[:2])
            
            # Get destination videos
            if destination_pairs:
                dest_videos = self.video_downloader.get_destination_videos(
                    [d for _, d in destination_pairs])
                video_paths.extend(dest_videos[:3])
            
            # Get hotel videos
            if itinerary_data.hotels:
                hotel_videos = self.video_downloader.get_hotel_videos()
                video_paths.extend(hotel_videos[:1])
        
        if video_paths:
            logger.info(f"Downloaded {len(video_paths)} travel videos")
        else:
            logger.warning("No videos downloaded - will use images as fallback")
        
        return video_paths
    
    def create_quick_test_timeline(self, itinerary_data) -> Dict[str, Any]:
        """Create 5-10 second timeline for quick testing."""
        logger.info("Creating quick test timeline (5-10 seconds)")
        
        timeline = {
            'total_duration': 10,   # 10 seconds max
            'segments': [],
            'music_duration': 10
        }
        
        # Quick intro (2 seconds)
        timeline['segments'].append({
            'type': 'intro',
            'duration': 2,
            'content': 'Quick Sample',
            'visuals': 'destination_sample'
        })
        
        # Sample content (6 seconds) 
        timeline['segments'].append({
            'type': 'sample_content',
            'duration': 6,
            'content': 'Travel Preview',
            'visuals': 'travel_sample'
        })
        
        # Quick outro (2 seconds)
        timeline['segments'].append({
            'type': 'outro',
            'duration': 2,
            'content': 'Sample Complete',
            'visuals': 'call_to_action'
        })
        
        logger.info("Quick test timeline: 10 seconds total")
        return timeline
    
    def cleanup(self):
        """Clean up temporary files."""
        try:
            import shutil
            if self.output_dir.exists():
                # Keep cache for performance, but clean up temp files
                temp_files = list(self.output_dir.glob("temp_*"))
                for temp_file in temp_files:
                    temp_file.unlink()
                logger.info(f"Cleaned up {len(temp_files)} temporary files")
        except Exception as e:
            logger.error(f"Error cleaning up: {e}")


# Free API keys for demo (get your own for production)
class DemoContentAugmenter(EnhancedContentAugmenter):
    """Demo version with free APIs and fallbacks."""
    
    def __init__(self, output_dir: str = "enhanced_assets"):
        # Use environment variables if available
        unsplash_key = os.getenv('UNSPLASH_ACCESS_KEY')
        pexels_key = os.getenv('PEXELS_API_KEY')
        
        super().__init__(output_dir, unsplash_key, pexels_key)
        
        logger.info(f"Demo mode - Unsplash: {'✓' if unsplash_key else '✗'}, Pexels: {'✓' if pexels_key else '✗'}")
    
    def get_demo_instructions(self) -> str:
        """Return instructions for getting API keys."""
        return """
        🔑 To use real images, get free API keys:
        
        1. Unsplash: https://unsplash.com/developers
           - Set environment variable: export UNSPLASH_ACCESS_KEY=your_key
        
        2. Pexels: https://www.pexels.com/api/
           - Set environment variable: export PEXELS_API_KEY=your_key
        
        Without API keys, enhanced placeholders will be used.
        """

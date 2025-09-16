"""
Content Augmentation module for adding images, maps, and visual content.
"""

import requests
import json
from typing import List, Optional, Dict, Any, Tuple
from pathlib import Path
import logging
from PIL import Image, ImageDraw, ImageFont
import io
import base64
import tempfile
import os
import time
from video_downloader import VideoDownloader

logger = logging.getLogger(__name__)


class ContentAugmenter:
    """Add visual content like images and maps to enhance video."""
    
    def __init__(self, output_dir: str = "temp_assets", use_videos: bool = True):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

        # Free stock photo APIs (require API keys for production use)
        self.unsplash_api_url = "https://api.unsplash.com/search/photos"
        self.pexels_api_url = "https://api.pexels.com/v1/search"

        # For demonstration, we'll create placeholder images
        self.placeholder_images = {}

        # Simple curated landmark fallback list for popular destinations
        # Keys are stored in lowercase for case-insensitive matching
        self.curated_landmarks = {
            "paris": "Eiffel Tower",
            "new york": "Statue of Liberty",
            "rome": "Colosseum",
            "london": "Big Ben",
            "san francisco": "Golden Gate Bridge",
        }

        # Cache for dynamically looked-up landmarks so repeated destinations
        # don't trigger additional network requests. Entries include a timestamp
        # so they expire after a TTL and persist between runs.
        # don't trigger additional network requests. Cache entries include a
        # timestamp so they can expire after a TTL. The cache is persisted to
        # disk between runs.
        
        self.landmark_cache: Dict[str, Dict[str, Any]] = {}
        self.cache_ttl = 60 * 60 * 24 * 7  # one week
        self.cache_path = self.output_dir / "landmark_cache.json"
        if self.cache_path.exists():
            try:
                with open(self.cache_path, "r", encoding="utf-8") as f:
                    self.landmark_cache = json.load(f)
            except Exception as e:
                logger.warning(f"Failed to load landmark cache: {e}")


        # Optional video downloader for high-quality clips
        self.video_downloader = VideoDownloader(str(self.output_dir / "videos")) if use_videos else None
    
    def create_placeholder_image(self, text: str, width: int = 800, height: int = 600, 
                                color: tuple = (70, 130, 180)) -> str:
        """Create a placeholder image with text."""
        img = Image.new('RGB', (width, height), color=color)
        draw = ImageDraw.Draw(img)
        
        # Try to use a system font, fall back to default
        try:
            font = ImageFont.truetype("Arial.ttf", 40)
        except:
            try:
                font = ImageFont.truetype("/System/Library/Fonts/Arial.ttf", 40)
            except:
                font = ImageFont.load_default()
        
        # Calculate text position for centering
        text_bbox = draw.textbbox((0, 0), text, font=font)
        text_width = text_bbox[2] - text_bbox[0]
        text_height = text_bbox[3] - text_bbox[1]
        
        x = (width - text_width) / 2
        y = (height - text_height) / 2
        
        draw.text((x, y), text, fill=(255, 255, 255), font=font)
        
        # Save image
        image_path = self.output_dir / f"placeholder_{hash(text) % 10000}.png"
        img.save(image_path)

        return str(image_path)

    def lookup_landmark(self, destination: str) -> Optional[str]:
        """Attempt to find a notable landmark for the given destination.

        Uses Wikipedia's open search API to retrieve a landmark name so that
        visuals can be labeled more accurately. Results are cached to minimize
        repeated requests. Returns ``None`` if no landmark can be identified or
        if the request fails. Cached entries expire after ``cache_ttl`` seconds.
        """
        now = time.time()
        cached = self.landmark_cache.get(destination)
        if cached:
            ts = cached.get("timestamp", 0)
            if now - ts < self.cache_ttl:
                return cached.get("landmark")

        try:
            response = requests.get(
                "https://en.wikipedia.org/w/api.php",
                params={
                    "action": "opensearch",
                    "search": f"{destination} landmark",
                    "limit": 1,
                    "namespace": 0,
                    "format": "json",
                },
                timeout=5,
            )
            if response.status_code == 200:
                data = response.json()
                if isinstance(data, list) and len(data) > 1 and data[1]:
                    landmark = data[1][0]

                    # Validate landmark contains specific monument keywords
                    keywords = [
                        "tower",
                        "cathedral",
                        "museum",
                        "bridge",
                        "temple",
                        "monument",
                        "castle",
                        "palace",
                        "statue",
                        "park",
                        "square",
                    ]
                    if any(k in landmark.lower() for k in keywords):
                        self.landmark_cache[destination] = {
                            "landmark": landmark,
                            "timestamp": now,
                        }
                        return landmark
                    else:
                        logger.info(
                            f"Landmark '{landmark}' for {destination} seemed generic; checking curated list"
                        )
        except Exception as e:
            logger.warning(f"Landmark lookup failed for {destination}: {e}")

        # Fall back to curated list or require manual confirmation
        curated = self.curated_landmarks.get(destination.lower())
        if curated:
            self.landmark_cache[destination] = {"landmark": curated, "timestamp": now}
            return curated

        logger.info(
            f"No specific landmark found for {destination}; manual confirmation may be required"
        )
        self.landmark_cache[destination] = {"landmark": None, "timestamp": now}
        return None

    def save_cache(self) -> None:
        """Persist landmark cache to disk."""
        try:
            self.cache_path.write_text(json.dumps(self.landmark_cache))
        except Exception as e:
            logger.warning(f"Could not save landmark cache: {e}")
    
    def get_destination_image(self, destination: str) -> Tuple[Optional[str], Optional[str]]:
        """Get or create an image for a destination and return (path, label)."""
        if destination in self.placeholder_images:
            entry = self.landmark_cache.get(destination, {})
            landmark = entry.get('landmark') if isinstance(entry, dict) else entry
            label = f"{destination} - {landmark}" if landmark else destination
            return self.placeholder_images[destination], label

        # In a production environment, you would use a real API like:
        # - Unsplash API: https://unsplash.com/developers
        # - Pexels API: https://www.pexels.com/api/
        # - Google Custom Search: https://developers.google.com/custom-search/v1/overview

        # For now, create a placeholder. Try to augment the destination name
        # with a well-known landmark looked up dynamically so the overlay and
        # search query better match what a viewer expects.
        landmark = self.lookup_landmark(destination)
        label = f"{destination} - {landmark}" if landmark else destination

        image_path = self.create_placeholder_image(
            f"📍 {label}",

            color=(34, 139, 34)  # Forest green
        )
        self.placeholder_images[destination] = image_path
        return image_path, label

    def get_destination_video(self, destination: str) -> Optional[str]:
        """Download a short destination video if API keys are available."""
        if not self.video_downloader:
            return None
        if destination in self.video_downloader.video_cache:
            return self.video_downloader.video_cache[destination]
        # Prefer using a specific landmark in search terms for relevance
        landmark = self.lookup_landmark(destination)
        search_term = f"{destination} {landmark}" if landmark else f"{destination} travel"
        videos = self.video_downloader.search_pexels_videos(search_term)
        if not videos and landmark:
            # Fallback to generic destination search if landmark query returned nothing
            videos = self.video_downloader.search_pexels_videos(f"{destination} travel")
        for vid in videos:
            files = vid.get("video_files", [])
            if not files:
                continue
            # Prefer HD quality
            file_url = None
            for f in files:
                if f.get("quality") == "hd":
                    file_url = f.get("link")
                    break
            if not file_url:
                file_url = files[0].get("link")
            if file_url:
                path = self.video_downloader.download_video(file_url, f"{destination}_{vid['id']}.mp4")
                if path:
                    self.video_downloader.video_cache[destination] = path
                    return path
        return None
    
    def get_hotel_image(self, hotel_name: str) -> Optional[str]:
        """Get or create an image for a hotel."""
        if hotel_name in self.placeholder_images:
            return self.placeholder_images[hotel_name]
        
        # Create placeholder hotel image
        image_path = self.create_placeholder_image(
            f"🏨 {hotel_name}", 
            color=(139, 69, 19)  # Saddle brown
        )
        self.placeholder_images[hotel_name] = image_path
        return image_path
    
    def get_flight_image(self, flight_info: str) -> Optional[str]:
        """Get or create an image for flight information."""
        if flight_info in self.placeholder_images:
            return self.placeholder_images[flight_info]
        
        # Create placeholder flight image
        image_path = self.create_placeholder_image(
            f"✈️ {flight_info}", 
            color=(25, 25, 112)  # Midnight blue
        )
        self.placeholder_images[flight_info] = image_path
        return image_path

    def augment_segments_with_images(self, segments: List[dict]) -> List[dict]:
        """Attach appropriate images/videos and overlay text to segment metadata."""
        for seg in segments:
            seg_type = seg.get("type")

            if seg_type == "summary":

                # Render a dedicated title card so the intro text doesn't
                # bleed into subsequent overlays. The subtitle (if present)
                # is split from the main summary text using " - ".
                title_text = seg.get("text", "Trip")
                parts = title_text.split(" - ", 1)
                title = parts[0]
                subtitle = parts[1] if len(parts) > 1 else ""
                seg["image"] = self.create_title_card(title, subtitle)
                # Summary text is baked into the title card image, so avoid a
                # separate overlay that could overlap with later segments.
                seg["overlay"] = ""


            elif seg_type == "destination":
                destination = seg.get("meta") or seg.get("text", "")
                image_path, label = self.get_destination_image(destination)
                seg["image"] = image_path
                video_path = self.get_destination_video(destination)
                if video_path:
                    seg["video"] = video_path
                day = seg.get("day")
                overlay = label
                if day:
                    overlay = f"Day {day}: {label}"
                seg["overlay"] = overlay
            elif seg_type == "flight":
                flight = seg.get("meta")
                label = getattr(flight, "flight_number", seg.get("text", ""))
                seg["image"] = self.get_flight_image(label)
                seg["overlay"] = getattr(flight, "arrival_city", "")
            elif seg_type == "hotel":
                hotel = seg.get("meta")
                name = getattr(hotel, "name", seg.get("text", ""))
                seg["image"] = self.get_hotel_image(name)
                seg["overlay"] = getattr(hotel, "city", "")
            else:
                seg["image"] = self.create_placeholder_image("Travel")
                seg["overlay"] = ""

        self.save_cache()
        return segments
    
    def create_route_map(self, origin: str, destination: str) -> Optional[str]:
        """Create a simple route map visualization."""
        # This is a very basic implementation
        # In production, you'd use Google Maps API, Mapbox, or similar
        
        map_text = f"{origin} ✈️ {destination}"
        image_path = self.create_placeholder_image(
            map_text,
            width=1000,
            height=400,
            color=(70, 130, 180)  # Steel blue
        )
        
        return image_path
    
    def create_itinerary_timeline(self, dates: List[str], events: List[str]) -> Optional[str]:
        """Create a timeline visualization of the itinerary."""
        if not dates or not events:
            return None
        
        # Create a timeline image
        width, height = 1200, 800
        img = Image.new('RGB', (width, height), color=(240, 248, 255))  # Alice blue
        draw = ImageDraw.Draw(img)
        
        try:
            title_font = ImageFont.truetype("/System/Library/Fonts/Arial.ttf", 36)
            event_font = ImageFont.truetype("/System/Library/Fonts/Arial.ttf", 24)
        except:
            title_font = ImageFont.load_default()
            event_font = ImageFont.load_default()
        
        # Draw title
        title = "Your Itinerary Timeline"
        draw.text((50, 30), title, fill=(25, 25, 112), font=title_font)
        
        # Draw timeline
        y_start = 100
        y_spacing = 80
        
        for i, (date, event) in enumerate(zip(dates[:8], events[:8])):  # Limit to 8 items
            y_pos = y_start + (i * y_spacing)
            
            # Draw date circle
            draw.ellipse([30, y_pos, 70, y_pos + 40], fill=(70, 130, 180))
            draw.text((40, y_pos + 10), str(i + 1), fill=(255, 255, 255), font=event_font)
            
            # Draw date and event
            draw.text((100, y_pos), date, fill=(25, 25, 112), font=event_font)
            draw.text((100, y_pos + 30), event[:50], fill=(60, 60, 60), font=event_font)
            
            # Draw connecting line (except for last item)
            if i < len(dates) - 1:
                draw.line([50, y_pos + 40, 50, y_pos + y_spacing], fill=(70, 130, 180), width=3)
        
        # Save timeline
        timeline_path = self.output_dir / "itinerary_timeline.png"
        img.save(timeline_path)
        
        return str(timeline_path)
    
    def create_title_card(self, title: str, subtitle: str = "") -> str:
        """Create a title card for the video."""
        width, height = 1920, 1080  # Full HD
        
        # Create gradient background
        img = Image.new('RGB', (width, height))
        draw = ImageDraw.Draw(img)
        
        # Simple gradient effect
        for y in range(height):
            color_value = int(255 * (1 - y / height))
            color = (color_value // 3, color_value // 2, color_value)  # Blue gradient
            draw.line([(0, y), (width, y)], fill=color)
        
        # Load fonts
        try:
            title_font = ImageFont.truetype("/System/Library/Fonts/Arial.ttf", 72)
            subtitle_font = ImageFont.truetype("/System/Library/Fonts/Arial.ttf", 36)
        except:
            title_font = ImageFont.load_default()
            subtitle_font = ImageFont.load_default()
        
        # Calculate text positions
        title_bbox = draw.textbbox((0, 0), title, font=title_font)
        title_width = title_bbox[2] - title_bbox[0]
        title_x = (width - title_width) / 2
        title_y = height / 2 - 100
        
        # Draw title
        draw.text((title_x, title_y), title, fill=(255, 255, 255), font=title_font)
        
        # Draw subtitle if provided
        if subtitle:
            subtitle_bbox = draw.textbbox((0, 0), subtitle, font=subtitle_font)
            subtitle_width = subtitle_bbox[2] - subtitle_bbox[0]
            subtitle_x = (width - subtitle_width) / 2
            subtitle_y = title_y + 100
            
            draw.text((subtitle_x, subtitle_y), subtitle, fill=(255, 255, 255), font=subtitle_font)
        
        # Save title card
        title_path = self.output_dir / "title_card.png"
        img.save(title_path)
        
        return str(title_path)
    
    def cleanup(self):
        """Clean up temporary files."""
        try:
            import shutil
            if self.output_dir.exists():
                shutil.rmtree(self.output_dir)
                logger.info(f"Cleaned up temporary directory: {self.output_dir}")
        except Exception as e:
            logger.error(f"Error cleaning up temporary files: {e}")


# Example implementation for production use with real APIs
class ProductionContentAugmenter(ContentAugmenter):
    """Production version with real API integrations."""
    
    def __init__(self, output_dir: str = "temp_assets", 
                 unsplash_key: Optional[str] = None,
                 pexels_key: Optional[str] = None,
                 google_maps_key: Optional[str] = None):
        super().__init__(output_dir)
        self.unsplash_key = unsplash_key
        self.pexels_key = pexels_key
        self.google_maps_key = google_maps_key
    
    def search_unsplash_images(self, query: str, count: int = 1) -> List[str]:
        """Search for images on Unsplash (requires API key)."""
        if not self.unsplash_key:
            return []
        
        headers = {"Authorization": f"Client-ID {self.unsplash_key}"}
        params = {
            "query": query,
            "per_page": count,
            "orientation": "landscape"
        }
        
        try:
            response = requests.get(self.unsplash_api_url, headers=headers, params=params)
            if response.status_code == 200:
                data = response.json()
                image_urls = []
                
                for photo in data.get("results", []):
                    image_url = photo["urls"]["regular"]
                    # Download and save image
                    img_response = requests.get(image_url)
                    if img_response.status_code == 200:
                        image_path = self.output_dir / f"unsplash_{hash(query)}_{len(image_urls)}.jpg"
                        with open(image_path, 'wb') as f:
                            f.write(img_response.content)
                        image_urls.append(str(image_path))
                
                return image_urls
            
        except Exception as e:
            logger.error(f"Error fetching Unsplash images: {e}")
        
        return []
    
    def create_google_map(self, origin: str, destination: str) -> Optional[str]:
        """Create a map using Google Maps Static API (requires API key)."""
        if not self.google_maps_key:
            return self.create_route_map(origin, destination)
        
        # Google Maps Static API implementation would go here
        # For demonstration, fall back to placeholder
        return self.create_route_map(origin, destination)

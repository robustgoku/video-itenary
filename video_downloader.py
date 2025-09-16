"""
Video Downloader for real travel videos from free sources.
Downloads short video clips instead of static images for dynamic content.
"""

import requests
import os
import logging
from pathlib import Path
from typing import List, Optional, Dict, Any
import json
import time

logger = logging.getLogger(__name__)

class VideoDownloader:
    """Download free travel videos from Pexels and other sources."""
    
    def __init__(self, output_dir: str = "videos"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # API keys from environment
        self.pexels_api_key = os.getenv('PEXELS_API_KEY')
        self.pixabay_api_key = os.getenv('PIXABAY_API_KEY')
        
        # Video cache to avoid re-downloading
        self.video_cache = {}
        
        # Pexels API endpoints
        self.pexels_base_url = "https://api.pexels.com/videos"
        
        # Rate limit tracking (based on Pexels documentation)
        self.rate_limit = {
            'limit': 20000,        # Default limit
            'remaining': 20000,    # Remaining requests  
            'reset_time': 0,       # When limit resets (unix timestamp)
            'recent_429s': 0,      # Track recent 429 errors
            'last_429_time': 0     # When we last got a 429
        }
        
        # Video settings
        self.video_settings = {
            'duration_min': 5,   # Minimum 5 seconds
            'duration_max': 30,  # Maximum 30 seconds  
            'quality': 'hd',     # HD quality
            'max_downloads': 3   # Max 3 videos per search term
        }
        
    def _check_rate_limit(self) -> bool:
        """Check if we can make API requests without hitting rate limit."""
        current_time = time.time()
        
        # Check if we've had too many 429 errors recently
        if (self.rate_limit['recent_429s'] >= 3 and 
            current_time - self.rate_limit['last_429_time'] < 300):  # 5 minutes
            logger.warning(f"🚫 Too many recent 429 errors ({self.rate_limit['recent_429s']}), waiting...")
            return False
        
        # Reset 429 counter if enough time has passed
        if current_time - self.rate_limit['last_429_time'] > 300:  # 5 minutes
            self.rate_limit['recent_429s'] = 0
        
        # If rate limit has reset, refresh our remaining count (but be conservative)
        if current_time >= self.rate_limit['reset_time']:
            self.rate_limit['remaining'] = self.rate_limit['limit']
            logger.info("🔄 Rate limit may have reset - proceeding cautiously")
        
        # Check if we have enough remaining requests (very conservative)
        if self.rate_limit['remaining'] < 50:  # Much more conservative buffer
            wait_time = max(0, self.rate_limit['reset_time'] - current_time)
            if wait_time > 0:
                logger.warning(f"⏳ Rate limit low ({self.rate_limit['remaining']} remaining), waiting {wait_time:.0f}s for reset...")
                time.sleep(wait_time + 5)  # Add 5 second buffer
                self.rate_limit['remaining'] = self.rate_limit['limit']  # Reset after waiting
                return True
            else:
                logger.warning(f"⚠️ Rate limit very low ({self.rate_limit['remaining']} remaining), skipping request")
                return False
        
        return True
    
    def _update_rate_limit(self, response_headers: dict):
        """Update rate limit tracking from response headers."""
        try:
            # Log all rate limit headers for debugging
            rate_headers = {k: v for k, v in response_headers.items() if 'ratelimit' in k.lower()}
            if rate_headers:
                logger.debug(f"🔍 Rate limit headers received: {rate_headers}")
            
            if 'X-Ratelimit-Limit' in response_headers:
                self.rate_limit['limit'] = int(response_headers['X-Ratelimit-Limit'])
            
            if 'X-Ratelimit-Remaining' in response_headers:
                self.rate_limit['remaining'] = int(response_headers['X-Ratelimit-Remaining'])
                
            if 'X-Ratelimit-Reset' in response_headers:
                reset_value = response_headers['X-Ratelimit-Reset']
                # Handle both timestamp and seconds-until-reset formats
                try:
                    reset_time = int(reset_value)
                    # If it's a small number, it's probably seconds until reset
                    if reset_time < 86400:  # Less than 24 hours
                        reset_time = time.time() + reset_time
                    self.rate_limit['reset_time'] = reset_time
                    logger.debug(f"🕐 Reset time set to: {reset_time} (raw: {reset_value})")
                except ValueError:
                    logger.warning(f"⚠️ Could not parse reset time: {reset_value}")
            
            logger.info(f"📊 Rate limit: {self.rate_limit['remaining']}/{self.rate_limit['limit']} remaining")
            
        except (ValueError, KeyError) as e:
            logger.debug(f"Could not parse rate limit headers: {e}")

    def search_pexels_videos(self, query: str, per_page: int = 10) -> List[Dict]:
        """Search for videos on Pexels with proactive rate limiting."""
        if not self.pexels_api_key:
            logger.warning("Pexels API key not available")
            return []
        
        # PROACTIVE rate limit check
        if not self._check_rate_limit():
            logger.warning(f"Skipping search for '{query}' due to rate limits")
            return []
            
        try:
            headers = {
                'Authorization': self.pexels_api_key
            }
            
            params = {
                'query': query,
                'per_page': min(per_page, 5),  # Conservative limit
                'orientation': 'landscape',
                'min_duration': self.video_settings['duration_min'],
                'max_duration': self.video_settings['duration_max']
            }
            
            response = requests.get(
                f"{self.pexels_base_url}/search",
                headers=headers,
                params=params,
                timeout=10
            )
            
            if response.status_code == 200:
                # UPDATE rate limit tracking from successful response
                self._update_rate_limit(response.headers)
                data = response.json()
                return data.get('videos', [])
                
            elif response.status_code == 429:
                logger.error(f"❌ 429 Rate Limit Hit for '{query}' - API quota exhausted")
                logger.error(f"   Current tracking: {self.rate_limit['remaining']}/{self.rate_limit['limit']} remaining")
                logger.error(f"   Reset time: {self.rate_limit['reset_time']} (current: {time.time()})")
                
                # Update our tracking to reflect reality
                self.rate_limit['remaining'] = 0
                self.rate_limit['recent_429s'] += 1
                self.rate_limit['last_429_time'] = time.time()
                
                # Try to get actual reset time from headers  
                if 'X-Ratelimit-Reset' in response.headers:
                    actual_reset = int(response.headers['X-Ratelimit-Reset'])
                    self.rate_limit['reset_time'] = actual_reset
                    logger.error(f"   Updated reset time from headers: {actual_reset}")
                
                # Emergency wait - be very conservative
                logger.warning("⏳ Emergency wait: 120 seconds before next attempt")
                time.sleep(120)
                return []
                
            else:
                logger.error(f"Pexels API error {response.status_code} for query: {query}")
                return []
                
        except Exception as e:
            logger.error(f"Error searching Pexels videos for '{query}': {e}")
            return []
    
    def download_video(self, video_url: str, filename: str) -> Optional[str]:
        """Download video from URL."""
        try:
            video_path = self.output_dir / filename
            
            # Skip if already downloaded
            if video_path.exists():
                logger.info(f"Video already exists: {filename}")
                return str(video_path)
            
            # Download video
            response = requests.get(video_url, stream=True, timeout=30)
            response.raise_for_status()
            
            # Save video
            with open(video_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            logger.info(f"Downloaded video: {filename}")
            return str(video_path)
            
        except Exception as e:
            logger.error(f"Error downloading video {filename}: {e}")
            return None
    
    def get_travel_videos(self, search_terms: List[str], force_new: bool = False) -> List[str]:
        """Get travel videos with intelligent fallback to existing content."""
        downloaded_videos = []
        
        # FIRST: Use existing videos that match our search terms (unless force_new)
        if not force_new:
            existing_videos = self._get_existing_matching_videos(search_terms)
            if existing_videos:
                logger.info(f"🎬 Using {len(existing_videos)} existing videos for search terms")
                downloaded_videos.extend(existing_videos)
        else:
            logger.info("🔄 Force new videos enabled - skipping existing video cache")
            
        # SECOND: Only make API calls for priority terms (to avoid 429 errors)
        priority_terms = search_terms[:2]  # Limit to top 2 terms to reduce API calls
        
        for term in priority_terms:
            logger.info(f"🎬 Searching videos for: {term}")
            
            # Search Pexels with improved rate limiting
            videos = self.search_pexels_videos(term)
            
            # Download best videos (reduced count)
            downloaded_count = 0
            for video in videos:
                if downloaded_count >= 2:  # Reduced from 3 to 2
                    break
                    
                try:
                    # Get the best quality video file
                    video_files = video.get('video_files', [])
                    if not video_files:
                        continue
                    
                    # Find HD quality video
                    best_video = None
                    for vf in video_files:
                        if vf.get('quality') == 'hd' and vf.get('width', 0) >= 1280:
                            best_video = vf
                            break
                    
                    # Fallback to any available video
                    if not best_video and video_files:
                        best_video = video_files[0]
                    
                    if best_video:
                        video_url = best_video.get('link')
                        filename = f"travel_{term.replace(' ', '_')}_{video['id']}.mp4"
                        
                        downloaded_path = self.download_video(video_url, filename)
                        if downloaded_path:
                            downloaded_videos.append(downloaded_path)
                            downloaded_count += 1
                
                except Exception as e:
                    logger.error(f"Error processing video: {e}")
                    continue
        
        # THIRD: Fallback to any existing travel videos if we still have too few
        if len(downloaded_videos) < 3:
            all_existing = list(self.output_dir.glob("travel_*.mp4")) if self.output_dir.exists() else []
            for video_path in all_existing:
                if str(video_path) not in downloaded_videos:
                    downloaded_videos.append(str(video_path))
                    if len(downloaded_videos) >= 6:  # Sufficient fallback
                        break
        
        if not downloaded_videos:
            logger.warning("No videos available, will use images as fallback")
        else:
            logger.info(f"✅ Total videos available: {len(downloaded_videos)}")
            
        return downloaded_videos
    
    def _get_existing_matching_videos(self, search_terms: List[str]) -> List[str]:
        """Get existing videos that match the search terms."""
        existing_videos = []
        
        if not self.output_dir.exists():
            return existing_videos
        
        # Get all existing video files
        for video_file in self.output_dir.glob("travel_*.mp4"):
            video_name = video_file.stem.lower()
            
            # Check if any search term matches the existing video name
            for term in search_terms:
                term_words = term.lower().split()
                # More intelligent matching
                if any(word in video_name for word in term_words if len(word) > 2):
                    existing_videos.append(str(video_file))
                    logger.info(f"🎯 Found matching existing video: {video_file.name} for '{term}'")
                    break
        
        return existing_videos
    
    def get_flight_videos(self) -> List[str]:
        """Get flight-related videos."""
        search_terms = [
            "airplane flying clouds",
            "airport terminal", 
            "airplane takeoff",
            "airplane window view",
            "flight travel"
        ]
        return self.get_travel_videos(search_terms)
    
    def get_destination_videos(self, destinations: List[str]) -> List[str]:
        """Get destination-specific videos.

        Accepts either a list of destination names or (day, name) pairs.
        """
        search_terms = []

        # Normalise to destination names
        dest_names = []
        for d in destinations:
            if isinstance(d, (list, tuple)) and len(d) >= 2:
                dest_names.append(d[1])
            else:
                dest_names.append(str(d))

        # Add destination-specific terms
        for dest in dest_names[:3]:  # Limit destinations
            dest_clean = dest.strip().lower()
            if len(dest_clean) > 2:  # Valid destination
                search_terms.extend([
                    f"{dest_clean} travel",
                    f"{dest_clean} city",
                    f"{dest_clean} tourism"
                ])
        
        # Add generic European travel terms
        search_terms.extend([
            "european city",
            "european architecture", 
            "european street",
            "travel europe",
            "city walk"
        ])
        
        return self.get_travel_videos(search_terms)
    
    def get_hotel_videos(self) -> List[str]:
        """Get hotel and accommodation videos."""
        search_terms = [
            "luxury hotel",
            "hotel room",
            "hotel lobby",
            "accommodation travel",
            "hotel check in"
        ]
        return self.get_travel_videos(search_terms)
    
    def cleanup(self):
        """Clean up temporary files."""
        try:
            # Could implement cleanup logic here
            pass
        except Exception as e:
            logger.error(f"Error during cleanup: {e}")

def create_video_downloader() -> VideoDownloader:
    """Create and return a video downloader instance."""
    return VideoDownloader()

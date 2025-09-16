"""
JSON Itinerary Parser for MakeMyTrip Video Generation
Parses structured JSON itinerary data instead of PDF documents
"""

import json
import logging
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime
import requests
from urllib.parse import urlparse
import os

logger = logging.getLogger(__name__)

@dataclass
class JsonImageInfo:
    """Image information from JSON highlight"""
    image_id: str
    image_url: str
    status: str
    caption: str
    persuasion_text: Optional[str] = None
    current_desc: Optional[str] = None
    local_path: Optional[str] = None  # Downloaded image path

@dataclass 
class JsonHighlight:
    """Highlight/attraction information from JSON"""
    highlight_id: str
    day: int
    seq_no: int
    title: str
    status: str
    images: List[JsonImageInfo] = field(default_factory=list)
    
    def __post_init__(self):
        """Convert dict images to JsonImageInfo objects"""
        if self.images and isinstance(self.images[0], dict):
            self.images = [JsonImageInfo(**img) for img in self.images]

@dataclass
class JsonItineraryData:
    """Complete JSON itinerary data structure"""
    task_id: str = None
    itinerary_id: str = None
    attempt_no: int = 1
    status: str = "PENDING"
    error_message: Optional[str] = None
    created_at: str = None
    started_at: str = None
    finished_at: Optional[str] = None
    video_url: Optional[str] = None
    highlights: List[JsonHighlight] = field(default_factory=list)
    
    # Support for complex JSON format
    raw_json: Optional[Dict[str, Any]] = None
    
    # Extracted/processed data
    destinations: List[str] = field(default_factory=list)
    hotels: List[str] = field(default_factory=list)
    total_days: int = 0
    
    def __post_init__(self):
        """Process highlights and extract key information"""
        # Handle complex JSON format first
        if self.raw_json:
            self._parse_complex_json_format()
        
        if self.highlights and isinstance(self.highlights[0], dict):
            self.highlights = [JsonHighlight(**highlight) for highlight in self.highlights]
        
        # Set defaults if not provided
        if not self.task_id:
            import uuid
            self.task_id = str(uuid.uuid4())
            self.itinerary_id = str(uuid.uuid4())
            self.created_at = datetime.now().isoformat()
            self.started_at = self.created_at
        
        # Extract destinations and hotels, preferring values provided in JSON
        provided_hotels = self.hotels if isinstance(self.hotels, list) else []
        provided_destinations = self.destinations if isinstance(self.destinations, list) else []

        self.hotels = self._normalize_provided_hotels(provided_hotels)
        self.destinations = self._normalize_provided_destinations(provided_destinations)

        max_day = 0

        for highlight in self.highlights:
            highlight_day = getattr(highlight, 'day', 0) or 0
            max_day = max(max_day, highlight_day)

            # Only use highlight titles as hotels when none provided
            if not self.hotels and self._looks_like_hotel(highlight.title):
                self._append_unique(self.hotels, self._clean_text(highlight.title))

            city = self._extract_city_from_hotel_name(highlight.title)
            if city:
                self._append_unique(self.destinations, city)

        # Derive destinations from provided hotel list
        for hotel_name in self.hotels:
            city = self._extract_city_from_hotel_name(hotel_name)
            if city:
                self._append_unique(self.destinations, city)

        # Also extract destinations from complex JSON if available
        if self.raw_json:
            for city in self._extract_destinations_from_complex_json():
                self._append_unique(self.destinations, city)

        if max_day and self.total_days:
            self.total_days = max(self.total_days, max_day)
        else:
            self.total_days = max_day or self.total_days

        logger.info(f"📋 Parsed JSON itinerary: {len(self.highlights)} highlights, {self.total_days} days")
        logger.info(f"🏨 Hotels: {self.hotels}")
        logger.info(f"🏛️ Destinations: {self.destinations}")

    @staticmethod
    def _append_unique(collection: List[str], value: str):
        if value and value not in collection:
            collection.append(value)

    def _clean_text(self, value: Any) -> str:
        if not isinstance(value, str):
            return ""

        return " ".join(value.split()).strip()

    def _normalize_provided_hotels(self, hotels: List[Any]) -> List[str]:
        normalized: List[str] = []

        for hotel in hotels:
            if isinstance(hotel, dict):
                name = hotel.get('name') or hotel.get('title')
            else:
                name = hotel

            if not isinstance(name, str):
                continue

            cleaned = self._clean_text(name)
            if cleaned:
                self._append_unique(normalized, cleaned)

        return normalized

    def _normalize_provided_destinations(self, destinations: List[Any]) -> List[str]:
        normalized: List[str] = []

        for destination in destinations:
            if isinstance(destination, (list, tuple)) and destination:
                candidate = destination[-1]
            else:
                candidate = destination

            if not isinstance(candidate, str):
                continue

            cleaned = self._clean_text(candidate)
            if cleaned:
                self._append_unique(normalized, cleaned)

        return normalized

    def _looks_like_hotel(self, title: str) -> bool:
        if not title:
            return False

        text = title.lower()
        accommodation_keywords = [
            'hotel', 'resort', 'inn', 'suite', 'suites', 'villa', 'lodg', 'palace',
            'guest house', 'guesthouse', 'house', 'riad', 'ryokan', 'camp', 'bnb',
            'chalet', 'apart'
        ]
        exclusion_keywords = [
            'tour', 'visit', 'experience', 'sightseeing', 'cruise', 'safari',
            'excursion', 'adventure', 'pass', 'ticket', 'transfer'
        ]

        if any(exclusion in text for exclusion in exclusion_keywords):
            return False

        return any(keyword in text for keyword in accommodation_keywords)

    def _parse_complex_json_format(self):
        """Parse the complex trip_planner_response_list JSON format"""
        try:
            trip_data = self.raw_json.get('trip_planner_response_list', [])
            if not trip_data:
                return
            
            itinerary = trip_data[0].get('itinerary', [])
            highlight_id_counter = 1
            
            for day_data in itinerary:
                city = day_data.get('city', '')
                day = day_data.get('day', 0)
                
                for unit in day_data.get('itineraryUnits', []):
                    if unit.get('is_highlight', False) and unit.get('type') == 'accommodation':
                        # Extract highlight information
                        details = unit.get('details', {})
                        highlight_details = unit.get('highlight_details', {})
                        
                        # Create JsonHighlight
                        highlight = JsonHighlight(
                            highlight_id=f"highlight_{highlight_id_counter}",
                            day=day,
                            seq_no=1,
                            title=details.get('name', details.get('description', f'Hotel in {city}')),
                            status="PENDING",
                            images=[]
                        )
                        
                        # Add image if available
                        if highlight_details and highlight_details.get('image_url'):
                            image = JsonImageInfo(
                                image_id=f"img_{highlight_id_counter}",
                                image_url=highlight_details['image_url'],
                                status="PENDING",
                                caption=highlight.title,
                                persuasion_text=highlight_details.get('persuasion')
                            )
                            highlight.images.append(image)
                        
                        self.highlights.append(highlight)
                        highlight_id_counter += 1
                        
            logger.info(f"✅ Parsed complex JSON: {len(self.highlights)} highlights extracted")
            
        except Exception as e:
            logger.error(f"❌ Failed to parse complex JSON format: {e}")
    
    def _extract_destinations_from_complex_json(self) -> List[str]:
        """Extract destination cities from complex JSON structure"""
        destinations: List[str] = []

        try:
            trip_data = self.raw_json.get('trip_planner_response_list', [])
            if not trip_data:
                return destinations

            itinerary = trip_data[0].get('itinerary', [])

            for day_data in itinerary:
                city = day_data.get('city', '')
                if city and city not in ['Bengaluru']:
                    cleaned = self._clean_text(city)
                    if cleaned:
                        destinations.append(cleaned)

        except Exception as e:
            logger.error(f"❌ Failed to extract destinations from complex JSON: {e}")

        return destinations

    def _extract_city_from_hotel_name(self, hotel_name: str) -> Optional[str]:
        """Extract city names from hotel names using common patterns"""
        hotel_lower = hotel_name.lower()
        
        # European cities mapping
        city_keywords = {
            'paris': ['gare de l\'est', 'paris', 'francais', 'french'],
            'rome': ['rome', 'roma', 'italian'],
            'venice': ['venice', 'venezia', 'veneto'],
            'amsterdam': ['amsterdam', 'netherlands', 'dutch'],
            'brussels': ['brussels', 'belgium', 'belgian'],
            'florence': ['florence', 'firenze', 'tuscany'],
            'zurich': ['zurich', 'swiss', 'switzerland'],
            'vienna': ['vienna', 'wien', 'austria', 'austrian'],
            'milan': ['milan', 'milano', 'lombardy'],
            'barcelona': ['barcelona', 'catalonia', 'spanish'],
            'prague': ['prague', 'praha', 'czech'],
            'berlin': ['berlin', 'german', 'germany'],
            'london': ['london', 'british', 'england'],
        }
        
        for city, keywords in city_keywords.items():
            if any(keyword in hotel_lower for keyword in keywords):
                return city.title()
        
        return None

class JsonItineraryParser:
    """Parser for JSON itinerary data"""
    
    def __init__(self):
        self.download_dir = "downloaded_images"
        os.makedirs(self.download_dir, exist_ok=True)
    
    def parse_json_file(self, json_path: str) -> JsonItineraryData:
        """Parse JSON file into structured itinerary data"""
        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return self.parse_json_data(data)
        except Exception as e:
            logger.error(f"❌ Failed to parse JSON file {json_path}: {e}")
            raise
    
    def parse_json_data(self, data: Dict[str, Any]) -> JsonItineraryData:
        """Parse JSON dictionary into structured itinerary data"""
        try:
            itinerary = JsonItineraryData(**data)
            logger.info(f"✅ Successfully parsed JSON itinerary: {itinerary.itinerary_id}")
            return itinerary
        except Exception as e:
            logger.error(f"❌ Failed to parse JSON data: {e}")
            raise
    
    def download_images(self, itinerary: JsonItineraryData) -> JsonItineraryData:
        """Download images from URLs to local storage"""
        logger.info("📥 Downloading images from JSON URLs...")
        
        for highlight in itinerary.highlights:
            for image in highlight.images:
                if image.image_url:
                    try:
                        local_path = self._download_single_image(
                            image.image_url, 
                            f"{highlight.highlight_id}_{image.image_id}"
                        )
                        image.local_path = local_path
                        logger.info(f"📷 Downloaded: {image.caption}")
                    except Exception as e:
                        logger.warning(f"⚠️ Failed to download image {image.image_url}: {e}")
        
        return itinerary
    
    def _download_single_image(self, url: str, filename_prefix: str) -> str:
        """Download a single image from URL"""
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        
        # Get file extension from URL or content type
        parsed_url = urlparse(url)
        ext = os.path.splitext(parsed_url.path)[1] or '.jpg'
        
        filename = f"{filename_prefix}{ext}"
        local_path = os.path.join(self.download_dir, filename)
        
        with open(local_path, 'wb') as f:
            f.write(response.content)
        
        return local_path
    
    def generate_script_from_json(self, itinerary: JsonItineraryData) -> str:
        """Generate video script from JSON itinerary data"""
        
        # Build script based on highlights and hotels
        hotels_text = ", ".join(itinerary.hotels[:3])  # First 3 hotels
        destinations_text = ", ".join(itinerary.destinations)
        
        if len(itinerary.destinations) > 1:
            location_desc = f"across {destinations_text}"
        else:
            location_desc = f"in {destinations_text}"
        
        script_parts = [
            f"Experience your perfect {itinerary.total_days}-day European adventure!",
            f"Stay in premium hotels {location_desc}.",
        ]
        
        # Add hotel highlights by day
        for highlight in sorted(itinerary.highlights, key=lambda x: x.day):
            day_text = f"Day {highlight.day}"
            hotel_name = highlight.title.replace("Hotel ", "").replace("by Maier Privathotels", "").strip()
            script_parts.append(f"{day_text}: Relax at the luxurious {hotel_name}.")
        
        script_parts.append("Your dream European holiday awaits! Book today!")
        
        script = " ".join(script_parts)
        logger.info(f"📝 Generated script from JSON: {len(script)} characters")
        
        return script

def create_sample_json():
    """Create a sample JSON file for testing"""
    sample_data = {
        "task_id": "56a5c1a3-9cb3-4994-a982-bc07252e87fb",
        "itinerary_id": "71941b35-ed4b-40b1-845a-07a47012d8bf", 
        "attempt_no": 1,
        "status": "IN_PROGRESS",
        "error_message": None,
        "created_at": "2025-08-26T16:19:13",
        "started_at": "2025-08-26T10:49:13",
        "finished_at": None,
        "highlights": [
            {
                "highlight_id": "8db93f4f-6356-4750-91ac-ccb8273a89d0",
                "day": 1,
                "seq_no": 1,
                "title": "Hotel Libertel Gare de l'Est Francais",
                "status": "PENDING",
                "images": [
                    {
                        "image_id": "dc9688d4-82b6-4b48-858d-1c5689765757",
                        "image_url": "https://r1imghtlak.mmtcdn.com/1139bbef-e3c6-493a-94cc-1fc926221e2e.jpg?&downsize=900:675&crop=900:675;0,137&output-format=jpg",
                        "status": "PENDING",
                        "persuasion_text": None,
                        "caption": "Hotel Libertel Gare de l'Est Francais",
                        "current_desc": None
                    }
                ]
            },
            {
                "highlight_id": "527aa68a-eabf-43ee-a1f1-cd9c936a3fb4",
                "day": 3,
                "seq_no": 1,
                "title": "Casp Green House",
                "status": "PENDING",
                "images": [
                    {
                        "image_id": "7bf92fe6-d353-4f9b-ba91-450669abda59",
                        "image_url": "https://i.travelapi.com/lodging/31000000/30230000/30229200/30229194/16fb1322_z.jpg",
                        "status": "PENDING",
                        "persuasion_text": None,
                        "caption": "Casp Green House",
                        "current_desc": None
                    }
                ]
            },
            {
                "highlight_id": "371387de-c559-4e08-b831-13efe6abe24f",
                "day": 5,
                "seq_no": 1,
                "title": "Hotel Metropol by Maier Privathotels",
                "status": "PENDING",
                "images": [
                    {
                        "image_id": "4a08049a-7f78-4dff-bdf4-b30d584072da",
                        "image_url": "https://q-xx.bstatic.com/xdata/images/hotel/max500/182485671.jpg?k=7996370aca9f4365b2c83ddb11c9e7e230cb2d1bd1765f87ab0c2bccd2f25703&o=&s=312x",
                        "status": "PENDING",
                        "persuasion_text": None,
                        "caption": "Hotel Metropol by Maier Privathotels",
                        "current_desc": None
                    }
                ]
            }
        ],
        "video_url": None
    }
    
    with open('sample_itinerary.json', 'w') as f:
        json.dump(sample_data, f, indent=2)
    
    logger.info("📄 Created sample_itinerary.json for testing")
    return 'sample_itinerary.json'

if __name__ == "__main__":
    # Test the JSON parser
    logging.basicConfig(level=logging.INFO)
    
    # Create and test sample
    json_file = create_sample_json()
    parser = JsonItineraryParser()
    
    # Parse the JSON
    itinerary = parser.parse_json_file(json_file)
    print(f"\n📋 Parsed Itinerary:")
    print(f"   📅 Days: {itinerary.total_days}")
    print(f"   🏨 Hotels: {itinerary.hotels}")
    print(f"   🏛️ Destinations: {itinerary.destinations}")
    
    # Generate script
    script = parser.generate_script_from_json(itinerary)
    print(f"\n📝 Generated Script:")
    print(f"   {script}")

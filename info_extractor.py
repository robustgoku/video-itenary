"""
Information Extractor for parsing booking details from PDF text.
"""

import re
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from dateutil.parser import parse as parse_date
import logging

logger = logging.getLogger(__name__)


@dataclass
class FlightInfo:
    flight_number: Optional[str] = None
    airline: Optional[str] = None
    departure_airport: Optional[str] = None
    arrival_airport: Optional[str] = None
    departure_time: Optional[str] = None
    arrival_time: Optional[str] = None
    departure_date: Optional[str] = None
    arrival_date: Optional[str] = None
    departure_city: Optional[str] = None
    arrival_city: Optional[str] = None


@dataclass
class HotelInfo:
    name: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None
    check_in_date: Optional[str] = None
    check_out_date: Optional[str] = None
    confirmation_number: Optional[str] = None


@dataclass
class CarRentalInfo:
    company: Optional[str] = None
    pickup_location: Optional[str] = None
    dropoff_location: Optional[str] = None
    pickup_date: Optional[str] = None
    dropoff_date: Optional[str] = None
    car_type: Optional[str] = None
    confirmation_number: Optional[str] = None


@dataclass
class ItineraryData:
    flights: List[FlightInfo] = field(default_factory=list)
    hotels: List[HotelInfo] = field(default_factory=list)
    car_rentals: List[CarRentalInfo] = field(default_factory=list)
    destinations: List[str] = field(default_factory=list)
    dates: List[str] = field(default_factory=list)
    confirmation_numbers: List[str] = field(default_factory=list)
    package_name: Optional[str] = None
    total_days: Optional[int] = None
    total_nights: Optional[int] = None


class InfoExtractor:
    """Extract structured information from booking PDF text."""
    
    def __init__(self):
        self.setup_patterns()
    
    def setup_patterns(self):
        """Initialize regex patterns for different booking elements."""
        
        # Flight patterns
        self.flight_patterns = {
            'flight_number': [
                r'\b([A-Z]{2,3})\s*(\d{1,4})\b',  # AA123, delta 456
                r'\bFlight[:\s]*([A-Z]{2,3}\s*\d{1,4})\b',
                r'\b([A-Z]{2,3}\d{1,4})\b',
                r'Flight\s*(?:Number|#|No\.?)[:\s]*([A-Z0-9]+)',  # More flexible flight number
                r'(?:Flight|Flt)[:\s]+([A-Z]{2,3}\s*\d{1,4})',  # Flight: AA123
            ],
            'airports': [
                r'\b([A-Z]{3})\s*[-→\-]\s*([A-Z]{3})\b',  # JFK-LAX, JFK → LAX
                r'\b([A-Z]{3})\s+to\s+([A-Z]{3})\b',
                r'From[:\s]*([A-Z]{3}).*?To[:\s]*([A-Z]{3})',
                r'Departure[:\s]*([A-Z]{3}).*?Arrival[:\s]*([A-Z]{3})',
                r'Depart[:\s]*([A-Z]{3}).*?Arrive[:\s]*([A-Z]{3})',
                r'Origin[:\s]*([A-Z]{3}).*?Destination[:\s]*([A-Z]{3})',
            ],
            'times': [
                r'\b(\d{1,2}):(\d{2})\s*(AM|PM)\b',
                r'\b(\d{1,2})(\d{2})\s*(hrs?)\b',
                r'Depart[:\s]*(\d{1,2}:\d{2}\s*[AP]M)',
                r'Arrive[:\s]*(\d{1,2}:\d{2}\s*[AP]M)',
                r'(?:Departure|Depart)[:\s]*(\d{1,2}:\d{2}\s*[AP]M)',
                r'(?:Arrival|Arrive)[:\s]*(\d{1,2}:\d{2}\s*[AP]M)'
            ]
        }
        
        # Hotel patterns
        self.hotel_patterns = {
            'hotel_name': [
                r'Hotel[:\s]*([A-Za-z\s&\-\.]+?)(?:\n|,|\d|Address)',
                r'(?:Marriott|Hilton|Hyatt|Sheraton|Radisson|Holiday Inn|Best Western|Courtyard|Resort|Inn|Lodge)[\s\w&\-\.]*',
                r'Accommodation[:\s]*([A-Za-z\s&\-\.]+?)(?:\n|,)',
                r'(?:Stay|Staying)\s+at[:\s]*([A-Za-z\s&\-\.]+)',
                r'Hotel\s+Name[:\s]*([A-Za-z\s&\-\.]+)',
                r'Property[:\s]*([A-Za-z\s&\-\.]+?)(?:\n|,|Address)',
            ],
            'check_in_out': [
                r'Check[- ]in[:\s]*(\d{1,2}/\d{1,2}/\d{2,4})',
                r'Check[- ]out[:\s]*(\d{1,2}/\d{1,2}/\d{2,4})',
                r'Arrival[:\s]*(\d{1,2}/\d{1,2}/\d{2,4})',
                r'Departure[:\s]*(\d{1,2}/\d{1,2}/\d{2,4})',
                r'Check[- ]in[:\s]*(\d{1,2}-\d{1,2}-\d{2,4})',
                r'Check[- ]out[:\s]*(\d{1,2}-\d{1,2}-\d{2,4})',
            ]
        }
        
        # Date patterns
        self.date_patterns = [
            r'\b(\d{1,2}/\d{1,2}/\d{2,4})\b',
            r'\b(\d{1,2}-\d{1,2}-\d{2,4})\b',
            r'\b(\d{4}-\d{1,2}-\d{1,2})\b',
            r'\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{1,2}),?\s+(\d{4})\b',
            r'\b(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{4})\b'
        ]
        
        # Location patterns
        self.location_patterns = [
            r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*),\s*([A-Z]{2})\b',  # City, State
            r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*),\s*([A-Z][a-z]+)\b',  # City, Country
        ]
        
        # Confirmation patterns
        self.confirmation_patterns = [
            r'Confirmation[:\s]*([A-Z0-9]{6,})\b',
            r'Reference[:\s]*([A-Z0-9]{6,})\b',
            r'Booking[:\s]*([A-Z0-9]{6,})\b',
            r'\b([A-Z0-9]{6,})\b'  # Generic alphanumeric codes
        ]
        
        # Airlines mapping
        self.airlines = {
            'AA': 'American Airlines', 'DL': 'Delta', 'UA': 'United',
            'SW': 'Southwest', 'AS': 'Alaska', 'B6': 'JetBlue',
            'NK': 'Spirit', 'F9': 'Frontier', 'G4': 'Allegiant',
            'WN': 'Southwest', 'VX': 'Virgin America'
        }
        
        # Airport codes to cities (sample - would need comprehensive list)
        self.airports_to_cities = {
            'JFK': 'New York', 'LAX': 'Los Angeles', 'ORD': 'Chicago',
            'DFW': 'Dallas', 'DEN': 'Denver', 'ATL': 'Atlanta',
            'BOS': 'Boston', 'SEA': 'Seattle', 'MIA': 'Miami',
            'LAS': 'Las Vegas', 'PHX': 'Phoenix', 'IAH': 'Houston',
            'DEL': 'Delhi', 'GOI': 'Goa', 'BOM': 'Mumbai', 'BLR': 'Bangalore',
            'MAA': 'Chennai', 'CCU': 'Kolkata', 'HYD': 'Hyderabad', 'PNQ': 'Pune',
            'COK': 'Kochi', 'TRV': 'Thiruvananthapuram'
        }
    
    def extract_flights(self, text: str) -> List[FlightInfo]:
        """Extract flight information from text."""
        flights = []
        
        # Special handling for MakeMyTrip format
        if "Flight Details" in text:
            flights.extend(self.extract_makemytrip_flights(text))
        
        # Look for flight numbers (general patterns)
        flight_numbers = []
        for pattern in self.flight_patterns['flight_number']:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                if len(match.groups()) == 2:
                    flight_numbers.append(f"{match.group(1)}{match.group(2)}")
                else:
                    flight_numbers.append(match.group(1))
        
        # Look for airport codes
        airport_pairs = []
        for pattern in self.flight_patterns['airports']:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                if len(match.groups()) >= 2:
                    airport_pairs.append((match.group(1), match.group(2)))
        
        # Combine flight numbers with airport pairs
        for i, (flight_num, (dep_airport, arr_airport)) in enumerate(zip(flight_numbers, airport_pairs)):
            flight = FlightInfo()
            flight.flight_number = flight_num
            flight.departure_airport = dep_airport
            flight.arrival_airport = arr_airport
            
            # Extract airline from flight number
            airline_code = re.match(r'([A-Z]{2,3})', flight_num)
            if airline_code:
                code = airline_code.group(1)
                flight.airline = self.airlines.get(code, code)
            
            # Map airports to cities
            flight.departure_city = self.airports_to_cities.get(dep_airport, dep_airport)
            flight.arrival_city = self.airports_to_cities.get(arr_airport, arr_airport)
            
            flights.append(flight)
        
        return flights
    
    def extract_makemytrip_flights(self, text: str) -> List[FlightInfo]:
        """Extract flights from MakeMyTrip format specifically."""
        flights = []
        
        # Find the flight details section
        flight_section_start = text.find("Flight Details")
        if flight_section_start == -1:
            return flights
        
        # Get the section until "Passengers"
        passengers_start = text.find("Passengers", flight_section_start)
        if passengers_start == -1:
            flight_section = text[flight_section_start:]
        else:
            flight_section = text[flight_section_start:passengers_start]
        
        # Split into lines and parse
        lines = [line.strip() for line in flight_section.split('\n') if line.strip()]
        
        # Parse flights - pattern: airline_code, flight_number, departure_airport, date_time, arrival_airport, date_time
        i = 1  # Skip "Flight Details" line
        while i < len(lines):
            try:
                # Look for airline code (UK, I5, etc.) - can contain letters and numbers
                if i < len(lines) and len(lines[i]) <= 3 and lines[i].isalnum():
                    airline_code = lines[i]
                    
                    # Next line should be flight number
                    if i + 1 < len(lines) and '-' in lines[i + 1]:
                        flight_num_line = lines[i + 1]  # e.g., "UK - 855"
                        flight_number = flight_num_line.replace(' - ', '')  # e.g., "UK855"
                        
                        # Next lines: departure airport, departure time, arrival airport, arrival time
                        if i + 5 < len(lines):
                            dep_airport = lines[i + 2]
                            dep_time = lines[i + 3]
                            arr_airport = lines[i + 4]
                            arr_time = lines[i + 5]
                            
                            # Create flight info
                            flight = FlightInfo()
                            flight.airline = self.airlines.get(airline_code, airline_code)
                            flight.flight_number = flight_number
                            flight.departure_airport = dep_airport
                            flight.arrival_airport = arr_airport
                            
                            # Extract dates and times
                            dep_date_match = re.search(r'(\d{2}-\d{2}-\d{4})', dep_time)
                            dep_time_match = re.search(r'(\d{2}:\d{2}:\d{2}\s*[AP]M)', dep_time)
                            
                            if dep_date_match:
                                flight.departure_date = dep_date_match.group(1)
                            if dep_time_match:
                                flight.departure_time = dep_time_match.group(1)
                            
                            arr_date_match = re.search(r'(\d{2}-\d{2}-\d{4})', arr_time)
                            arr_time_match = re.search(r'(\d{2}:\d{2}:\d{2}\s*[AP]M)', arr_time)
                            
                            if arr_date_match:
                                flight.arrival_date = arr_date_match.group(1)
                            if arr_time_match:
                                flight.arrival_time = arr_time_match.group(1)
                            
                            # Map airports to cities
                            flight.departure_city = self.airports_to_cities.get(dep_airport, dep_airport)
                            flight.arrival_city = self.airports_to_cities.get(arr_airport, arr_airport)
                            
                            flights.append(flight)
                            
                            logger.info(f"Parsed flight: {flight_number} from {dep_airport} to {arr_airport}")
                            
                            i += 6  # Move to next potential flight
                            continue
                
                i += 1
                
            except (IndexError, AttributeError) as e:
                logger.warning(f"Error parsing MakeMyTrip flight at line {i}: {e}")
                i += 1
                continue
        
        return flights
    
    def extract_hotels(self, text: str) -> List[HotelInfo]:
        """Extract intelligent hotel information - real hotel names and proper accommodations."""
        hotels = []
        found_hotels = set()  # Use set to avoid duplicates
        
        # PRIORITY 1: Real hotel brand names and specific hotels
        specific_hotel_patterns = [
            # Full hotel names with brands
            r'((?:Radisson|Sheraton|Best Western|Marriott|Hilton|Holiday Inn|InterContinental|Hyatt|Westin|Renaissance|Four Seasons|Ritz Carlton|Courtyard|DoubleTree|Embassy Suites|Hampton Inn|Novotel|Ibis|Mercure|Le Meridien|W Hotel|JW Marriott|Fairfield Inn|Residence Inn|SpringHill Suites|Aloft|Element|AC Hotel|Moxy)[^.\n]{0,50})',
            
            # Hotel + proper name patterns (more specific)
            r'(Hotel\s+[A-Z][a-zA-Z\s&\'-]{3,40}?)(?:\s*[\n,.]|$)',  # "Hotel Libertel Gare" 
            r'([A-Z][a-zA-Z\s&\'-]{3,40}?\s+Hotel)(?:\s*[\n,.]|$)',   # "Casp Green House"
            
            # Accommodation/property names
            r'Accommodation[:\s]*([A-Z][a-zA-Z\s&\'-]{5,40}?)(?:\s*[\n,.]|$)',
            r'Property[:\s]*([A-Z][a-zA-Z\s&\'-]{5,40}?)(?:\s*[\n,.]|$)',
            r'(?:Stay|Staying)\s+at[:\s]*([A-Z][a-zA-Z\s&\'-]{5,40}?)(?:\s*[\n,.]|$)',
        ]
        
        for pattern in specific_hotel_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE | re.MULTILINE)
            for match in matches:
                hotel_text = match.group(1).strip() if match.groups() else match.group(0).strip()
                
                # Clean up the hotel name
                hotel_text = re.sub(r'\s*\n\s*', ' ', hotel_text)  # Replace newlines with spaces
                hotel_text = re.sub(r'\s+', ' ', hotel_text)       # Normalize spaces
                hotel_text = hotel_text.strip('.,;-()[]')
                hotel_text = hotel_text.title()  # Proper case
                
                # Quality filter - must be a real hotel name
                if (self._is_valid_hotel_name(hotel_text)):
                    found_hotels.add(hotel_text)
        
        # PRIORITY 2: Parse accommodation sections (MakeMyTrip format)
        accommodation_patterns = [
            r'address[:\s]+"([^"]+)"[^.]*description[:\s]+"([^"]+)"',  # JSON-like format
            r'name[:\s]+"([^"]+)"[^}]*type[:\s]+"hotel"',             # JSON hotel objects
            r'hotel_id[:\s]+"[^"]+"\s*[^}]*name[:\s]+"([^"]+)"',      # Hotel with ID
        ]
        
        for pattern in accommodation_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE | re.DOTALL)
            for match in matches:
                hotel_name = match.group(1).strip() if match.groups() else match.group(2).strip()
                hotel_name = self._clean_hotel_name(hotel_name)
                if hotel_name and self._is_valid_hotel_name(hotel_name):
                    found_hotels.add(hotel_name)
        
        # PRIORITY 3: Destination-based accommodation (fallback)
        # Get known destinations to create generic hotel references
        destinations = self.extract_locations(text)
        for destination in destinations:
            # Look for accommodation references for this destination
            city_patterns = [
                rf'(\d+N)\s+{re.escape(destination)}',  # "2N Paris"
                rf'{re.escape(destination)}\s*-\s*\d+\s*Night',  # "Paris - 2 Night"
                rf'hotel.*?{re.escape(destination)}',    # "hotel in Paris"
                rf'{re.escape(destination)}.*?hotel',    # "Paris hotel"
            ]
            
            has_accommodation = any(re.search(pattern, text, re.IGNORECASE) 
                                  for pattern in city_patterns)
            
            if has_accommodation:
                generic_name = f"Hotel in {destination}"
                if generic_name not in [h for h in found_hotels]:
                    found_hotels.add(generic_name)
        
        # Convert to HotelInfo objects
        global_cities = ['Dubai', 'Singapore', 'Bangkok', 'Tokyo', 'Hong Kong', 'Istanbul', 
                        'Paris', 'Rome', 'Venice', 'Amsterdam', 'Barcelona', 'Munich', 
                        'Vienna', 'Zurich', 'London', 'New York', 'Miami']
        
        for hotel_name in found_hotels:
            hotel = HotelInfo()
            hotel.name = hotel_name
            
            # Extract city from hotel name
            for city in global_cities:
                if city.lower() in hotel_name.lower():
                    hotel.city = city
                    break
                    
            hotels.append(hotel)
            logger.info(f"Found hotel: {hotel_name}")
        
        logger.info(f"Extracted {len(hotels)} hotels total")
        return hotels
    
    def _clean_hotel_name(self, name: str) -> Optional[str]:
        """Clean hotel name from parsing artifacts."""
        if not name:
            return None
            
        # Remove common parsing artifacts
        name = re.sub(r'[{}"\[\]]', '', name)  # Remove JSON artifacts
        name = re.sub(r'\s+', ' ', name)       # Normalize spaces
        name = name.strip('.,;-()[]')
        
        return name.title() if name else None
    
    def _is_valid_hotel_name(self, name: str) -> bool:
        """Validate if this looks like a real hotel name."""
        if not name or len(name) < 5 or len(name) > 60:
            return False
            
        # Known hotel brands (strict matching)
        hotel_brands = [
            'radisson', 'sheraton', 'hilton', 'marriott', 'hyatt', 'holiday inn',
            'best western', 'intercontinental', 'westin', 'renaissance', 'four seasons',
            'ritz carlton', 'courtyard', 'doubletree', 'hampton', 'novotel', 'ibis',
            'mercure', 'le meridien', 'w hotel', 'jw marriott', 'fairfield', 'aloft',
            'atlantis'  # Famous resort brand
        ]
        
        has_brand = any(brand in name.lower() for brand in hotel_brands)
        
        # OR must be a clean generic format
        clean_generic_patterns = [
            r'^Hotel in [A-Z][a-z]+$',           # "Hotel in Dubai"
            r'^[A-Z][a-z\s]+ Hotel$',            # "Casp Green House Hotel" 
            r'^Hotel [A-Z][a-z\s]+$',            # "Hotel Libertel"
        ]
        
        has_clean_format = any(re.match(pattern, name) for pattern in clean_generic_patterns)
        
        if not (has_brand or has_clean_format):
            return False
            
        # STRICT garbage exclusion - exclude descriptive text
        garbage_phrases = [
            # Service/operation words
            'pick-up', 'drop-off', 'transfer', 'sightseeing', 'cruise', 'activity', 'service',
            'booking', 'package', 'travel', 'tour', 'experience', 'journey', 'visit',
            # Descriptive words  
            'based on', 'discretion', 'category', 'similar', 'luxurious', 'comfortable',
            'amenities', 'rating', 'standard', 'available', 'provided', 'facilities',
            # Time/schedule words
            'breakfast', 'dinner', 'check in', 'check out', 'departure', 'arrival',
            'morning', 'evening', 'night', 'day', 'time', 'schedule',
            # Location descriptors (not actual names)
            'where bus', 'back to your', 'from where', 'drive back', 'most luxurious',
            # Generic words that indicate it's not a proper name
            'with a', 'of a', 'at dubai', 'in dubai', 'category booked', 'solely based'
        ]
        
        if any(garbage in name.lower() for garbage in garbage_phrases):
            return False
            
        # Additional format checks
        word_count = len(name.split())
        if word_count > 6:  # Too many words for a hotel name
            return False
            
        # Must start with capital letter (proper name format)
        if not name[0].isupper():
            return False
            
        return True
    
    def extract_dates(self, text: str) -> List[str]:
        """Extract all dates from text."""
        dates = []
        
        for pattern in self.date_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                date_str = match.group(0)
                try:
                    # Try to parse and normalize the date
                    parsed_date = parse_date(date_str)
                    normalized_date = parsed_date.strftime("%m/%d/%Y")
                    if normalized_date not in dates:
                        dates.append(normalized_date)
                except:
                    # If parsing fails, keep original
                    if date_str not in dates:
                        dates.append(date_str)
        
        return sorted(dates)

    def compute_duration_from_dates(self, dates: List[str]) -> Optional[Dict[str, int]]:
        """Compute trip duration (days and nights) from a list of dates."""
        if not dates or len(dates) < 2:
            return None

        try:
            start = parse_date(dates[0])
            end = parse_date(dates[-1])
            delta = (end - start).days
            if delta < 0:
                return None

            nights = delta
            days = nights + 1
            return {"total_days": days, "total_nights": nights}
        except Exception as e:
            logger.warning(f"Failed to compute duration from dates: {e}")
            return None

    def extract_duration_counts(self, text: str) -> Dict[str, Optional[int]]:
        """Extract explicit day/night counts from text if available."""
        patterns = [
            r'(\d+)\s*(?:days?|d)\s*/\s*(\d+)\s*(?:nights?|n)',
            r'(\d+)\s*(?:days?|d)\s*(\d+)\s*(?:nights?|n)',
        ]

        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return {
                    'total_days': int(match.group(1)),
                    'total_nights': int(match.group(2))
                }

        days_match = re.search(r'(\d+)\s*days?', text, re.IGNORECASE)
        nights_match = re.search(r'(\d+)\s*nights?', text, re.IGNORECASE)

        days = int(days_match.group(1)) if days_match else None
        nights = int(nights_match.group(1)) if nights_match else None

        if days is not None and nights is None:
            nights = max(days - 1, 0)
        if nights is not None and days is None:
            days = nights + 1

        return {'total_days': days, 'total_nights': nights}
    
    def compute_duration_from_dates(self, dates: List[str]) -> Optional[Dict[str, int]]:
        """Compute trip duration (days and nights) from a list of dates."""
        if not dates or len(dates) < 2:
            return None
        try:
            start = parse_date(dates[0])
            end = parse_date(dates[-1])
            delta = (end - start).days
            if delta < 0:
                return None
            nights = delta
            days = nights + 1
            return {"total_days": days, "total_nights": nights}
        except Exception as e:
            logger.warning(f"Failed to compute duration from dates: {e}")
            return None

    def extract_duration_counts(self, text: str) -> Dict[str, Optional[int]]:
        """Extract explicit day/night counts from text if available."""
        patterns = [
            r'(\d+)\s*(?:days?|d)\s*/\s*(\d+)\s*(?:nights?|n)',
            r'(\d+)\s*(?:days?|d)\s*(\d+)\s*(?:nights?|n)',
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return {
                    'total_days': int(match.group(1)),
                    'total_nights': int(match.group(2))
                }
        days_match = re.search(r'(\d+)\s*days?', text, re.IGNORECASE)
        nights_match = re.search(r'(\d+)\s*nights?', text, re.IGNORECASE)
        days = int(days_match.group(1)) if days_match else None
        nights = int(nights_match.group(1)) if nights_match else None
        if days is not None and nights is None:
            nights = max(days - 1, 0)
        if nights is not None and days is None:
            days = nights + 1
        return {'total_days': days, 'total_nights': nights}

    def extract_locations(self, text: str) -> List[str]:
        """Extract INTELLIGENT destinations - parse itinerary structure and global destinations."""
        locations = []
        
        # PRIORITY 1: Parse MakeMyTrip itinerary format (most reliable)
        itinerary_patterns = [
            r'(\d+N)\s+([A-Za-z\s]+?)(?:\s*[•·]\s*|\s*$)',  # "5N Dubai" or "2N Paris •"
            r'(\d+)\s*[Nn]ights?\s+([A-Za-z\s]+?)(?:\s*[•·,]\s*|$)',  # "2 nights Paris"
            r'([A-Za-z\s]+)\s*-\s*(\d+)\s*[Nn]ights?\s*Stay',  # "Dubai - 5 Nights Stay"
        ]
        
        for pattern in itinerary_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                if pattern.startswith(r'(\d+N)'):
                    # Format: "5N Dubai" 
                    nights = match.group(1)
                    destination = match.group(2).strip()
                else:
                    # Format: "Dubai - 5 Nights Stay" or "2 nights Paris"
                    destination = match.group(2).strip() if '(\d+N)' in pattern else match.group(1).strip()
                    
                destination = self._clean_destination_name(destination)
                if destination and destination not in locations:
                    locations.append(destination)
                    logger.info(f"Found itinerary destination: {destination} (pattern match)")
        
        # PRIORITY 2: Trip titles and headers  
        trip_patterns = [
            r'trip to\s+([A-Za-z\s]+)',
            r'([A-Za-z\s]+)\s+Break',  # "Dubai Break"
            r'([A-Za-z\s]+)\s+Holiday',
            r'([A-Za-z\s]+)\s+Package',
            r'days in\s+([A-Za-z\s,&]+)',  # "7 days in France, Spain"
        ]
        
        for pattern in trip_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                destination_text = match.group(1).strip()
                
                # Handle comma-separated destinations
                if ',' in destination_text:
                    for dest in destination_text.split(','):
                        dest = self._clean_destination_name(dest.strip())
                        if dest and dest not in locations:
                            locations.append(dest)
                            logger.info(f"Found trip destination: {dest}")
                else:
                    destination_text = self._clean_destination_name(destination_text)
                    if destination_text and destination_text not in locations:
                        locations.append(destination_text)
                        logger.info(f"Found trip destination: {destination_text}")
        
        # PRIORITY 3: Global cities database (not just European!)
        global_cities = {
            # Middle East & Asia
            'Dubai': ['Dubai', 'dubai'],
            'Singapore': ['Singapore', 'singapore'],
            'Bangkok': ['Bangkok', 'bangkok'],
            'Tokyo': ['Tokyo', 'tokyo'],
            'Hong Kong': ['Hong Kong', 'hong kong'],
            'Istanbul': ['Istanbul', 'istanbul'],
            'Doha': ['Doha', 'doha'],
            # Europe
            'Paris': ['Paris', 'paris'],
            'Rome': ['Rome', 'rome', 'Roma'], 
            'Venice': ['Venice', 'venice', 'Venezia'],
            'Amsterdam': ['Amsterdam', 'amsterdam'],
            'Brussels': ['Brussels', 'brussels'],
            'Florence': ['Florence', 'florence', 'Firenze'],
            'Milan': ['Milan', 'milan', 'Milano'],
            'Barcelona': ['Barcelona', 'barcelona'],
            'Madrid': ['Madrid', 'madrid'],
            'Munich': ['Munich', 'munich', 'München'],
            'Vienna': ['Vienna', 'vienna', 'Wien'],
            'Zurich': ['Zurich', 'zurich'],
            'Prague': ['Prague', 'prague', 'Praha'],
            'Berlin': ['Berlin', 'berlin'],
            'London': ['London', 'london'],
            # Americas
            'New York': ['New York', 'new york'],
            'Los Angeles': ['Los Angeles', 'los angeles'],
            'Miami': ['Miami', 'miami'],
            'Toronto': ['Toronto', 'toronto'],
        }
        
        # Search for global cities in text
        text_lower = text.lower()
        for standard_city, variants in global_cities.items():
            for variant in variants:
                # Use word boundaries to avoid partial matches
                pattern = r'\b' + re.escape(variant) + r'\b'
                if re.search(pattern, text_lower) and standard_city not in locations:
                    locations.append(standard_city)
                    logger.info(f"Found global destination: {standard_city}")
                    break
        
        # PRIORITY 4: Only use airport codes for arrival destinations (not departures)
        destination_airport_patterns = [
            r'to\s+([A-Z]{3})\b',  # "to DXB"
            r'arrive.*?([A-Z]{3})\b',  # "arrive DXB"
            r'destination.*?([A-Z]{3})\b',  # "destination DXB"
        ]
        
        # Enhanced airport mapping
        airport_to_city = {
            # Popular destinations
            'DXB': 'Dubai', 'SIN': 'Singapore', 'NRT': 'Tokyo', 'HKG': 'Hong Kong',
            'DOH': 'Doha', 'IST': 'Istanbul', 'BKK': 'Bangkok',
            # European destinations
            'CDG': 'Paris', 'ORY': 'Paris', 'FCO': 'Rome', 'CIA': 'Rome',
            'VCE': 'Venice', 'AMS': 'Amsterdam', 'BRU': 'Brussels',
            'FLR': 'Florence', 'MXP': 'Milan', 'LIN': 'Milan',
            'BCN': 'Barcelona', 'MAD': 'Madrid', 'MUC': 'Munich',
            'VIE': 'Vienna', 'ZUR': 'Zurich', 'PRG': 'Prague',
            # Avoid Indian departure airports unless clearly destinations
        }
        
        for pattern in destination_airport_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                airport_code = match.group(1)
                if airport_code in airport_to_city:
                    city = airport_to_city[airport_code]
                    if city not in locations:
                        locations.append(city)
                        logger.info(f"Found destination from airport: {city} ({airport_code})")
        
        # Remove duplicates while preserving order
        unique_locations = []
        for loc in locations:
            if loc not in unique_locations:
                unique_locations.append(loc)
        
        logger.info(f"Final cleaned destinations: {unique_locations}")
        return unique_locations
    
    def _clean_destination_name(self, name: str) -> Optional[str]:
        """Clean and validate destination names."""
        if not name:
            return None
            
        # Clean up the name
        name = re.sub(r'[^\w\s]', ' ', name)  # Remove special chars
        name = re.sub(r'\s+', ' ', name)      # Normalize spaces
        name = name.strip().title()
        
        # Comprehensive garbage filter
        garbage_phrases = [
            'more', 'and', 'the', 'with', 'from', 'to', 'in', 'at', 'on', 'day', 'days',
            'meal', 'meals', 'plan', 'tips', 'visa', 'this', 'case', 'your', 'holiday',
            'package', 'break', 'trip', 'travel', 'tour', 'booking', 'flight', 'hotel',
            'transfer', 'pick', 'drop', 'service', 'activity', 'sightseeing', 'cruise',
            'experience', 'adventure', 'journey', 'visit', 'explore', 'discover', 'enjoy',
            'attraction', 'landmark', 'destination', 'location', 'place', 'city', 'country',
            # Countries (not cities)
            'france', 'spain', 'italy', 'germany', 'switzerland', 'austria', 'india', 'uae',
            # Common phrase fragments  
            'price of', 'cost of', 'part of', 'out of', 'kind of', 'type of', 'sort of',
            'one of', 'some of', 'all of', 'most of', 'rest of', 'best of', 'end of'
        ]
        
        # Must be proper city/destination format
        if (len(name) < 3 or len(name) > 20 or
            any(garbage in name.lower() for garbage in garbage_phrases) or
            name.lower().startswith(('m ', 'n ', 'in ', 'at ', 'the ')) or  
            len(name.split()) > 3):  # Too many words
            return None
            
        return name
    
    def extract_confirmation_numbers(self, text: str) -> List[str]:
        """Extract confirmation/reference numbers from text."""
        confirmations = []
        
        for pattern in self.confirmation_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                conf_num = match.group(1) if len(match.groups()) >= 1 else match.group(0)
                if conf_num and len(conf_num) >= 6 and conf_num not in confirmations:
                    confirmations.append(conf_num)
        
        return confirmations

    def extract_trip_summary(self, text: str) -> Tuple[Optional[str], Optional[int], Optional[int]]:
        """Extract itinerary package name and duration if present.

        Looks for patterns like ``"Paris Getaway - 5 Days / 4 Nights"``.
        Returns a tuple of ``(package_name, total_days, total_nights)``.
        """
        package_name = None
        total_days = None
        total_nights = None

        # Pattern: "Package - X Days / Y Nights"
        summary_match = re.search(
            r"(?P<name>[A-Za-z\s]+?)\s*[-\u2013]\s*(?P<days>\d+)\s*Days?\s*/\s*(?P<nights>\d+)\s*Nights?",
            text,
            re.IGNORECASE,
        )
        if summary_match:
            package_name = summary_match.group("name").strip()
            try:
                total_days = int(summary_match.group("days"))
                total_nights = int(summary_match.group("nights"))
            except ValueError:
                pass

        # Fallback: standalone counts
        if total_days is None:
            days_match = re.search(r"(\d+)\s*Days?", text, re.IGNORECASE)
            if days_match:
                try:
                    total_days = int(days_match.group(1))
                except ValueError:
                    pass
        if total_nights is None:
            nights_match = re.search(r"(\d+)\s*Nights?", text, re.IGNORECASE)
            if nights_match:
                try:
                    total_nights = int(nights_match.group(1))
                except ValueError:
                    pass

        if package_name is None:
            # Use first non-empty line as package name
            lines = [line.strip() for line in text.splitlines() if line.strip()]
            if lines:
                package_name = lines[0]

        return package_name, total_days, total_nights
    
    def extract_all(self, text: str) -> ItineraryData:
        """Extract all information from PDF text."""
        logger.info("Extracting itinerary information from text")

        itinerary = ItineraryData()
        itinerary.flights = self.extract_flights(text)
        itinerary.hotels = self.extract_hotels(text)
        itinerary.dates = self.extract_dates(text)
        itinerary.destinations = self.extract_locations(text)
        itinerary.confirmation_numbers = self.extract_confirmation_numbers(text)
        pkg_name, days, nights = self.extract_trip_summary(text)
        itinerary.package_name = pkg_name

        if days is None or nights is None:
            duration = self.extract_duration_counts(text)
            if duration['total_days'] is None or duration['total_nights'] is None:
                computed = self.compute_duration_from_dates(itinerary.dates)
                if computed:
                    duration = {
                        'total_days': duration['total_days'] or computed['total_days'],
                        'total_nights': duration['total_nights'] or computed['total_nights'],
                    }
            days = days or duration['total_days']
            nights = nights or duration['total_nights']

        itinerary.total_days = days
        itinerary.total_nights = nights
        
        if itinerary.total_days or itinerary.total_nights:
            logger.info(
                f"Trip duration: {itinerary.total_days or '?'} days / {itinerary.total_nights or '?'} nights"
            )
        logger.info(f"Extracted {len(itinerary.flights)} flights, {len(itinerary.hotels)} hotels")

        return itinerary

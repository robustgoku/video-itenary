"""
LLM-powered script enhancement for video generation.
Uses local Ollama models for improved narration quality.
"""

import requests
import json
import logging
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

from destination_utils import normalize_destination_names

logger = logging.getLogger(__name__)

@dataclass
class ItineraryData:
    """Structured itinerary data for LLM processing."""
    flights: List[Dict[str, Any]]
    hotels: List[Dict[str, Any]]
    dates: List[str]
    destinations: List[str]
    raw_text: str = ""

class OllamaLLMEnhancer:
    """Local LLM enhancer using Ollama for script generation."""
    
    def __init__(self, model_name: str = "llama3.2:3b", base_url: str = "http://localhost:11434"):
        self.model_name = model_name
        self.base_url = base_url
        self.available = self._check_availability()
        
    def _check_availability(self) -> bool:
        """Check if Ollama service is running and model is available."""
        try:
            # Check if Ollama is running
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            if response.status_code != 200:
                logger.warning("Ollama service not available")
                return False
            
            # Check if our model is available
            models = response.json().get('models', [])
            model_names = [model['name'] for model in models]
            
            if self.model_name not in model_names:
                logger.warning(f"Model {self.model_name} not found. Available: {model_names}")
                # Try to use any available model as fallback
                if model_names:
                    self.model_name = model_names[0]
                    logger.info(f"Using fallback model: {self.model_name}")
                    return True
                return False
            
            return True
            
        except Exception as e:
            logger.warning(f"Failed to check Ollama availability: {e}")
            return False
    
    def _call_ollama(self, prompt: str, system_prompt: str = "") -> Optional[str]:
        """Make a call to Ollama API."""
        if not self.available:
            return None
            
        try:
            payload = {
                "model": self.model_name,
                "prompt": prompt,
                "system": system_prompt,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "top_p": 0.9,
                    "max_tokens": 1000
                }
            }
            
            response = requests.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                return result.get('response', '').strip()
            else:
                logger.error(f"Ollama API error: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Error calling Ollama: {e}")
            return None
    
    def enhance_video_script(self, itinerary_data: ItineraryData) -> str:
        """Generate an enhanced, engaging video script."""
        
        # For demo purposes, show what LLM enhancement would produce
        if not self.available:
            logger.info("LLM not available, showing demo enhanced script")
            return self._generate_demo_enhanced_script(itinerary_data)
        
        system_prompt = """You are a professional travel video script writer. Create engaging, enthusiastic scripts for 30-second travel videos. Focus on:
- Exciting, conversational tone
- Highlight key destinations and experiences
- Use vivid, descriptive language
- Keep it concise but engaging
- Make viewers excited about the trip"""

        # Build context from itinerary data
        context_parts = []
        
        if itinerary_data.flights:
            flight_info = []
            for flight in itinerary_data.flights:
                flight_info.append(f"Flight from {flight.get('from', 'Unknown')} to {flight.get('to', 'Unknown')}")
            context_parts.append("Flights: " + ", ".join(flight_info))
        
        if itinerary_data.hotels:
            hotel_info = []
            for hotel in itinerary_data.hotels:
                hotel_info.append(f"{hotel.get('name', 'Hotel')} in {hotel.get('location', 'destination')}")
            context_parts.append("Hotels: " + ", ".join(hotel_info))
        
        destinations = normalize_destination_names(getattr(itinerary_data, 'destinations', []))
        if destinations:
            context_parts.append("Destinations: " + ", ".join(destinations))
        
        if itinerary_data.dates:
            context_parts.append("Travel dates: " + ", ".join(itinerary_data.dates))
        
        context = "\n".join(context_parts) if context_parts else itinerary_data.raw_text[:500]
        
        prompt = f"""Create an exciting 30-second video script for this travel itinerary:

{context}

Requirements:
- 30 seconds when spoken (approximately 75-90 words)
- Enthusiastic, engaging tone
- Highlight the most exciting aspects
- Use vivid descriptions
- End with excitement about the journey

Script:"""

        enhanced_script = self._call_ollama(prompt, system_prompt)
        
        if enhanced_script:
            logger.info("Successfully generated enhanced script with LLM")
            return enhanced_script
        else:
            logger.warning("LLM enhancement failed, using fallback")
            return self._generate_fallback_script(itinerary_data)
    
    def _generate_demo_enhanced_script(self, itinerary_data: ItineraryData) -> str:
        """Generate a demo of what LLM enhancement would produce."""
        
        # Analyze the destinations to create contextual content
        destinations = normalize_destination_names(getattr(itinerary_data, 'destinations', []))
        
        # European tour demo script
        if any(dest in ["Europe", "Paris", "Rome", "London", "Barcelona", "Amsterdam"] for dest in destinations):
            return """🌟 Ready for the ultimate European adventure? Picture yourself wandering through Paris's charming cobblestone streets, savoring authentic gelato in Rome's ancient piazzas, and capturing breathtaking sunset views from Barcelona's stunning rooftops! From world-class museums to hidden local gems, incredible cuisine to unforgettable nightlife – this isn't just a trip, it's your gateway to living like a European! Pack your dreams because we're about to make them reality! ✈️"""

        # Asian destinations
        elif any(dest in ["Asia", "Tokyo", "Bangkok", "Singapore", "Delhi", "Mumbai"] for dest in destinations):
            return """🏯 Get ready to dive into the incredible tapestry of Asia! Experience the neon-lit energy of Tokyo's bustling streets, taste mind-blowing street food in Bangkok's vibrant markets, and witness breathtaking temples that have stood for centuries! From cutting-edge technology to ancient traditions, luxury shopping to spiritual journeys – this adventure will awaken all your senses and create memories that'll last forever! The East is calling! 🌸"""
        
        # General destinations
        else:
            dest_str = ", ".join(destinations[:2]) if destinations else "amazing destinations"
            return f"""🌍 Adventure awaits in {dest_str}! Imagine yourself exploring incredible landscapes, tasting exotic cuisines, and immersing yourself in rich local cultures that will completely transform your perspective! From sunrise photography sessions to sunset celebrations, luxury accommodations to authentic local experiences – this journey promises to be absolutely unforgettable! Your passport to extraordinary memories starts now! ✨"""
    
    def _generate_fallback_script(self, itinerary_data: ItineraryData) -> str:
        """Generate a basic script when LLM is not available."""
        script_parts = ["Get ready for an amazing journey!"]
        
        destinations = normalize_destination_names(getattr(itinerary_data, 'destinations', []))

        if destinations:
            destinations = ", ".join(destinations[:3])  # Limit to 3
            script_parts.append(f"We're exploring the incredible destinations of {destinations}.")
        
        if itinerary_data.flights:
            script_parts.append(f"With {len(itinerary_data.flights)} exciting flights planned,")
        
        if itinerary_data.hotels:
            script_parts.append(f"staying at {len(itinerary_data.hotels)} amazing accommodations,")
        
        script_parts.append("this trip promises unforgettable memories and incredible experiences.")
        script_parts.append("Pack your bags - adventure awaits!")
        
        return " ".join(script_parts)
    
    def suggest_video_enhancements(self, itinerary_data: ItineraryData) -> Dict[str, List[str]]:
        """Suggest visual enhancements for the video."""
        
        system_prompt = """You are a video production expert. Suggest specific visual elements for travel videos. Return suggestions as a JSON object with keys: 'image_keywords', 'visual_effects', 'color_themes'."""
        
        destination_names = normalize_destination_names(getattr(itinerary_data, 'destinations', []))

        prompt = f"""Suggest visual enhancements for a travel video about:
Destinations: {', '.join(destination_names)}
Hotels: {len(itinerary_data.hotels)} accommodations
Flights: {len(itinerary_data.flights)} flights

Provide specific suggestions for:
1. Image search keywords (for finding relevant photos)
2. Visual effects that would enhance the video
3. Color themes that match the destinations

Return as JSON format."""

        response = self._call_ollama(prompt, system_prompt)
        
        if response:
            try:
                # Try to parse JSON response
                suggestions = json.loads(response)
                return suggestions
            except json.JSONDecodeError:
                logger.warning("Failed to parse LLM suggestions as JSON")
        
        # Fallback suggestions
        return {
            "image_keywords": [dest.lower() for dest in destination_names] + ["travel", "vacation", "adventure"],
            "visual_effects": ["fade_transition", "ken_burns", "color_enhancement"],
            "color_themes": ["warm_sunset", "travel_blue", "vibrant_colors"]
        }

def create_llm_enhancer(model_preference: str = "llama3.2:3b") -> OllamaLLMEnhancer:
    """Factory function to create LLM enhancer."""
    return OllamaLLMEnhancer(model_preference)

# Example usage and testing
if __name__ == "__main__":
    # Test the LLM enhancer
    enhancer = create_llm_enhancer()
    
    # Sample data
    test_data = ItineraryData(
        flights=[{"from": "Delhi", "to": "Paris"}, {"from": "Paris", "to": "Rome"}],
        hotels=[{"name": "Hotel Luxe", "location": "Paris"}, {"name": "Roma Palace", "location": "Rome"}],
        destinations=["Paris", "Rome", "Florence"],
        dates=["2024-03-15", "2024-03-22"]
    )
    
    print("🧠 Testing LLM Enhancement...")
    print(f"Service available: {enhancer.available}")
    
    if enhancer.available:
        script = enhancer.enhance_video_script(test_data)
        print(f"\n📝 Enhanced Script:\n{script}")
        
        suggestions = enhancer.suggest_video_enhancements(test_data)
        print(f"\n🎨 Visual Suggestions:\n{json.dumps(suggestions, indent=2)}")
    else:
        print("❌ LLM service not available")

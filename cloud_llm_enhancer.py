"""
Cloud-based LLM enhancer for IMMEDIATE high-quality results.
Uses OpenAI, Anthropic, or other cloud APIs for professional scripts.
"""

import requests
import json
import logging
import os
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class ItineraryData:
    """Structured itinerary data for LLM processing."""
    flights: List[Dict[str, Any]]
    hotels: List[Dict[str, Any]]
    dates: List[str]
    destinations: List[str]
    raw_text: str = ""

class CloudLLMEnhancer:
    """High-quality cloud LLM enhancer for professional scripts."""
    
    def __init__(self):
        self.openai_key = os.getenv('OPENAI_API_KEY')
        self.anthropic_key = os.getenv('ANTHROPIC_API_KEY')
        self.available_service = self._check_available_service()
        
    def _check_available_service(self) -> Optional[str]:
        """Check which cloud LLM service is available."""
        if self.openai_key:
            logger.info("✅ OpenAI API key found")
            return "openai"
        elif self.anthropic_key:
            logger.info("✅ Anthropic API key found") 
            return "anthropic"
        else:
            logger.warning("❌ No cloud LLM API keys found")
            return None
    
    def _call_openai(self, prompt: str, system_prompt: str = "") -> Optional[str]:
        """Call OpenAI GPT-4 for high-quality script generation."""
        try:
            headers = {
                "Authorization": f"Bearer {self.openai_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": "gpt-4o-mini",  # Fast and affordable
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ],
                "max_tokens": 800,
                "temperature": 0.8
            }
            
            response = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers=headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                
                # Extract token usage for cost tracking
                usage = result.get('usage', {})
                input_tokens = usage.get('prompt_tokens', 0)
                output_tokens = usage.get('completion_tokens', 0)
                
                # Track the cost if cost_tracker is available
                if hasattr(self, 'cost_tracker') and self.cost_tracker:
                    self.cost_tracker.add_openai_cost(input_tokens, output_tokens)
                    logger.info(f"💰 OpenAI cost tracked: {input_tokens} input + {output_tokens} output tokens")
                
                return result['choices'][0]['message']['content'].strip()
            else:
                logger.error(f"OpenAI API error: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            logger.error(f"Error calling OpenAI: {e}")
            return None
    
    def _call_anthropic(self, prompt: str, system_prompt: str = "") -> Optional[str]:
        """Call Anthropic Claude for high-quality script generation."""
        try:
            headers = {
                "x-api-key": self.anthropic_key,
                "Content-Type": "application/json",
                "anthropic-version": "2023-06-01"
            }
            
            payload = {
                "model": "claude-3-haiku-20240307",  # Fast and affordable
                "max_tokens": 800,
                "system": system_prompt,
                "messages": [
                    {"role": "user", "content": prompt}
                ]
            }
            
            response = requests.post(
                "https://api.anthropic.com/v1/messages",
                headers=headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                return result['content'][0]['text'].strip()
            else:
                logger.error(f"Anthropic API error: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            logger.error(f"Error calling Anthropic: {e}")
            return None
    
    def enhance_video_script(self, itinerary_data: ItineraryData) -> str:
        """Generate professional, exciting video script using cloud LLMs."""
        
        if not self.available_service:
            logger.warning("No cloud LLM service available, using fallback")
            return self._generate_fallback_script(itinerary_data)
        
        # Clean and structure the data better
        clean_destinations = self._extract_real_destinations(itinerary_data)
        clean_hotels = self._extract_real_hotels(itinerary_data)
        clean_flights = self._extract_real_flights(itinerary_data)
        
        system_prompt = """You are a world-class travel video script writer. Create EXCITING, COMPREHENSIVE 30-second video scripts that cover the COMPLETE itinerary and make viewers want to book immediately. 

CRITICAL REQUIREMENTS:
- High energy, rapid-fire delivery style
- Cover ALL destinations, flights, and hotels mentioned
- Use dynamic, exciting language that builds urgency
- Include specific details from the itinerary (cities, hotels, experiences)
- Professional travel brand voice with enthusiasm
- Fast-paced but clear delivery
- End with strong call-to-action
- NEVER use day references (Day 1, Day 2, etc.) - keep it GENERIC and activity-focused
- Focus on experiences and activities rather than chronological order

LENGTH: Exactly 75-85 words (30 seconds when spoken quickly but clearly)
STRUCTURE: Hook (5s) → Complete Journey Overview (20s) → Strong CTA (5s)
TONE: Exciting travel commercial meets comprehensive itinerary summary
SPEED: Fast-paced to cover complete itinerary in 30 seconds"""

        # Build rich context
        context_parts = []
        
        if clean_destinations:
            context_parts.append(f"DESTINATIONS: {', '.join(clean_destinations[:5])}")
        
        if clean_hotels:
            context_parts.append(f"ACCOMMODATIONS: {', '.join(clean_hotels[:3])}")
            
        if clean_flights:
            context_parts.append(f"JOURNEY: {', '.join(clean_flights[:3])}")
        
        if itinerary_data.dates:
            context_parts.append(f"TRAVEL PERIOD: {itinerary_data.dates[0]} onwards")
        
        context = "\n".join(context_parts) if context_parts else "European luxury travel experience"
        
        prompt = f"""Create a 30-second MakeMyTrip video script following their EXACT template structure:

{context}

**MAKEMYTRIP TEMPLATE (USE EXACTLY):**
1. FIRST FRAME (3s): "Experience your [package name]! [Brief exciting intro]"
2. DAY 1 (8s): "Arrive in [City adjective], [City Name], and check in to your [star] accommodation. After some rest, explore [specific attractions] and soak in the [city] vibe."
3. DAY 2-3 (12s): "You have the days to yourself! We recommend [3 specific activities/places]"
4. LAST DAY (4s): "Today is the final day of your trip, soak in all you can."
5. LAST FRAME (3s): "Your dream [Country] Holiday awaits! Talk to your holiday expert to book today!"

REQUIREMENTS:
- Follow template structure EXACTLY
- Use specific city names from destinations above
- Mention luxury accommodations 
- 75-85 words total for 30 seconds
- Professional MakeMyTrip tone
- NO emojis, use plain text only

SCRIPT:"""

        # Try cloud LLM services
        enhanced_script = None
        
        if self.available_service == "openai":
            logger.info("🤖 Generating script with OpenAI GPT-4...")
            enhanced_script = self._call_openai(prompt, system_prompt)
        elif self.available_service == "anthropic":
            logger.info("🤖 Generating script with Claude...")
            enhanced_script = self._call_anthropic(prompt, system_prompt)
        
        if enhanced_script:
            logger.info("✅ Cloud LLM generated professional script!")
            return enhanced_script
        else:
            logger.warning("❌ Cloud LLM failed, using enhanced fallback")
            return self._generate_professional_fallback(clean_destinations, clean_hotels)
    
    def enhance_video_script_direct(self, script_text: str) -> Optional[str]:
        """Directly enhance a given script text with cloud LLM."""
        if not self.available_service:
            logger.warning("No cloud LLM service available for script enhancement")
            return script_text
        
        prompt = f"""Enhance this travel video script to be more engaging and cinematic while keeping it exactly 30 seconds when spoken:

Original Script:
{script_text}

Requirements:
- Keep it exactly 75-85 words (30 seconds when spoken quickly but clearly)
- Make it more exciting and engaging
- Use dynamic travel language
- Keep all the original destinations and hotels mentioned
- End with a strong call-to-action
- NEVER use day references (Day 1, Day 2, etc.) - keep it GENERIC and activity-focused
- Focus on experiences and activities rather than chronological order

Script:"""
        
        if self.available_service == "openai":
            enhanced = self._call_openai(prompt)
        elif self.available_service == "anthropic":
            enhanced = self._call_anthropic(prompt)
        else:
            return script_text
        
        # Clean up the enhanced script by removing markdown formatting and prompt leakage
        if enhanced:
            # Remove common prompt text that might leak through
            enhanced = enhanced.replace('**Enhanced Script:**', '').replace('**Script:**', '')
            enhanced = enhanced.replace('Enhanced Script:', '').replace('Script:', '')
            enhanced = enhanced.replace('**', '').replace('*', '')
            
            # Remove any text before the actual script content
            lines = enhanced.split('\n')
            cleaned_lines = []
            found_script = False
            
            for line in lines:
                line = line.strip()
                # Skip empty lines and prompt remnants
                if not line or 'enhance this' in line.lower() or 'original script' in line.lower():
                    continue
                # Skip requirement lines
                if line.startswith('-') or 'requirements:' in line.lower() or 'words (' in line.lower():
                    continue
                # Start capturing from first real content
                cleaned_lines.append(line)
                found_script = True
            
            if cleaned_lines:
                enhanced = ' '.join(cleaned_lines).strip()
            else:
                enhanced = enhanced.strip()
        
        return enhanced if enhanced else script_text
    
    def _extract_real_destinations(self, data: ItineraryData) -> List[str]:
        """Extract real destination names from messy data."""
        real_destinations = []
        
        # Common European destinations to look for
        european_cities = [
            'Paris', 'Rome', 'London', 'Barcelona', 'Amsterdam', 'Berlin',
            'Vienna', 'Prague', 'Budapest', 'Florence', 'Venice', 'Milan',
            'Madrid', 'Lisbon', 'Athens', 'Dublin', 'Edinburgh', 'Stockholm',
            'Copenhagen', 'Brussels', 'Zurich', 'Geneva', 'Munich', 'Frankfurt',
            'Hamburg', 'Cologne', 'Naples', 'Bologna', 'Turin', 'Innsbruck',
            'Salzburg', 'Padua', 'Pisa', 'Engelberg', 'Mannheim'
        ]
        
        # Check raw text for city names
        text_lower = data.raw_text.lower()
        for city in european_cities:
            if city.lower() in text_lower:
                real_destinations.append(city)
        
        # Also check extracted destinations for real names
        for dest in data.destinations:
            for city in european_cities:
                if city.lower() in dest.lower():
                    real_destinations.append(city)
        
        return list(set(real_destinations))  # Remove duplicates
    
    def _extract_real_hotels(self, data: ItineraryData) -> List[str]:
        """Extract real hotel names."""
        real_hotels = []
        
        for hotel in data.hotels:
            name = hotel.get('name', '')
            if name and len(name) > 3 and 'inner' not in name.lower():
                # Clean up hotel names
                clean_name = name.replace(' in None', '').strip()
                if clean_name and len(clean_name) > 5:
                    real_hotels.append(clean_name)
        
        return real_hotels[:5]  # Top 5 hotels
    
    def _extract_real_flights(self, data: ItineraryData) -> List[str]:
        """Extract meaningful flight information."""
        real_flights = []
        
        for flight in data.flights:
            from_city = flight.get('from', '')
            to_city = flight.get('to', '')
            
            if from_city and to_city and len(from_city) > 2 and len(to_city) > 2:
                if 'mid' not in from_city.lower() and 'mid' not in to_city.lower():
                    real_flights.append(f"{from_city} to {to_city}")
        
        return real_flights
    
    def _generate_professional_fallback(self, destinations: List[str], hotels: List[str]) -> str:
        """Generate a professional fallback script with real data."""
        
        dest_text = ", ".join(destinations[:3]) if destinations else "incredible European destinations"
        
        if "Paris" in destinations and "Rome" in destinations:
            return f"""✨ Ready for the ultimate European adventure? Picture yourself strolling through Paris's iconic Champs-Élysées at golden hour, then savoring authentic pasta in Rome's charming piazzas! From world-class museums to hidden local gems, luxury accommodations to unforgettable cuisine – this {dest_text} journey combines Instagram-worthy moments with authentic cultural immersion. Every detail is crafted for extraordinary memories. Your European dream starts now! 🌍"""
        
        elif destinations:
            return f"""🌟 Escape to {dest_text} for the adventure of a lifetime! Imagine waking up in luxury accommodations, exploring breathtaking landmarks, and indulging in world-renowned cuisine that'll awaken every sense. From stunning architecture to vibrant local culture, every moment promises to be absolutely unforgettable. This isn't just a trip – it's your gateway to extraordinary experiences and Instagram-worthy memories! ✈️"""
        
        else:
            return """🎭 Get ready for an extraordinary European escape! Picture yourself wandering through ancient cobblestone streets, savoring exquisite local delicacies, and capturing breathtaking sunset views from iconic landmarks! From luxury accommodations to authentic cultural experiences, world-class museums to vibrant nightlife – this journey promises to transform your perspective and create memories that'll last forever! Pack your dreams because adventure awaits! 🌅"""
    
    def _generate_fallback_script(self, data: ItineraryData) -> str:
        """Basic fallback when no cloud services available."""
        return self._generate_professional_fallback(
            self._extract_real_destinations(data),
            self._extract_real_hotels(data)
        )

def create_cloud_llm_enhancer(cost_tracker=None) -> CloudLLMEnhancer:
    """Factory function to create cloud LLM enhancer."""
    enhancer = CloudLLMEnhancer()
    enhancer.cost_tracker = cost_tracker
    return enhancer

# Quick test
if __name__ == "__main__":
    enhancer = create_cloud_llm_enhancer()
    print(f"🤖 Cloud LLM Service: {enhancer.available_service or 'None available'}")
    
    # Test with sample data
    test_data = ItineraryData(
        flights=[{"from": "Paris", "to": "Rome"}],
        hotels=[{"name": "Hotel Luxe Paris"}], 
        destinations=["Paris", "Rome"],
        dates=["2024-03-15"],
        raw_text="Travel from Paris to Rome with luxury accommodations"
    )
    
    if enhancer.available_service:
        script = enhancer.enhance_video_script(test_data)
        print(f"\n📝 Generated Script:\n{script}")

"""
Sample Learning System for Video Generation
Analyzes successful PDF + Video pairs to extract patterns and improve future video generation
"""

import json
import logging
import os
import re
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime

from destination_utils import normalize_destination_names

logger = logging.getLogger(__name__)

@dataclass
class VideoAnalysis:
    """Analysis of a reference video"""
    video_path: str
    duration_seconds: float = 0.0
    file_size_mb: float = 0.0
    estimated_segments: int = 0
    pacing_style: str = "medium"  # slow, medium, fast
    
@dataclass
class NarrativePattern:
    """Extracted narrative patterns from successful examples"""
    opening_style: str = ""
    transition_words: List[str] = field(default_factory=list)
    closing_style: str = ""
    emotional_tone: str = "exciting"  # exciting, luxurious, adventurous, romantic
    pacing_rhythm: str = "build-up"  # linear, build-up, peak-middle
    
@dataclass
class ContentPattern:
    """Content structure patterns from successful examples"""
    destinations_per_video: int = 3
    hotels_mentioned: bool = True
    landmarks_mentioned: bool = True
    activities_mentioned: bool = True
    cultural_elements: bool = True
    food_mentions: bool = True
    
@dataclass
class SampleAnalysis:
    """Complete analysis of a reference sample (PDF + Video)"""
    sample_id: str
    pdf_path: str
    video_path: str
    
    # PDF Analysis
    destinations: List[str] = field(default_factory=list)
    hotels: List[str] = field(default_factory=list)
    landmarks: List[str] = field(default_factory=list)
    activities: List[str] = field(default_factory=list)
    duration_days: int = 0
    
    # Inferred Video Patterns
    video_analysis: Optional[VideoAnalysis] = None
    narrative_pattern: Optional[NarrativePattern] = None
    content_pattern: Optional[ContentPattern] = None
    
    # Success Metrics (inferred)
    engagement_score: float = 8.5  # Assumed high since they're reference examples
    
class SampleLearningSystem:
    """
    Analyzes reference samples to extract successful video generation patterns
    """
    
    def __init__(self, sample_set_dir: str = "Sample-Set"):
        self.sample_set_dir = Path(sample_set_dir)
        self.samples: List[SampleAnalysis] = []
        self.learned_patterns: Dict[str, Any] = {}
        
        # Known successful patterns from reference videos
        self.success_indicators = {
            "narrative_hooks": [
                "Picture yourself",
                "Imagine waking up to",
                "Step into a world where",
                "Your adventure begins",
                "Discover the magic of"
            ],
            "transition_phrases": [
                "Then journey to",
                "Next, immerse yourself in",
                "From there, explore",
                "Your next stop reveals",
                "As you continue to"
            ],
            "emotional_triggers": [
                "breathtaking", "magical", "unforgettable", "enchanting",
                "stunning", "captivating", "mesmerizing", "spectacular"
            ],
            "sensory_words": [
                "scent", "taste", "sound", "feel", "touch", "see", "hear"
            ]
        }
    
    def analyze_all_samples(self) -> Dict[str, Any]:
        """Analyze all samples in the Sample-Set directory"""
        logger.info("🎓 Starting Sample Learning System analysis...")
        
        for sample_dir in self.sample_set_dir.iterdir():
            if sample_dir.is_dir() and sample_dir.name.isdigit():
                sample_analysis = self._analyze_single_sample(sample_dir)
                if sample_analysis:
                    self.samples.append(sample_analysis)
        
        # Extract patterns from all samples
        self._extract_global_patterns()
        
        logger.info(f"✅ Analyzed {len(self.samples)} reference samples")
        return self.learned_patterns
    
    def _analyze_single_sample(self, sample_dir: Path) -> Optional[SampleAnalysis]:
        """Analyze a single PDF + Video pair"""
        try:
            # Find PDF and video files
            pdf_files = list(sample_dir.glob("*.pdf"))
            video_files = list(sample_dir.glob("*.mp4"))
            
            if not pdf_files or not video_files:
                logger.warning(f"⚠️ Incomplete sample in {sample_dir}: PDF={len(pdf_files)}, Video={len(video_files)}")
                return None
            
            pdf_path = pdf_files[0]
            video_path = video_files[0]
            
            logger.info(f"📚 Analyzing sample: {sample_dir.name}")
            logger.info(f"   PDF: {pdf_path.name}")
            logger.info(f"   Video: {video_path.name}")
            
            # Create sample analysis
            analysis = SampleAnalysis(
                sample_id=sample_dir.name,
                pdf_path=str(pdf_path),
                video_path=str(video_path)
            )
            
            # Analyze PDF content
            self._analyze_pdf_content(analysis)
            
            # Analyze video characteristics
            self._analyze_video_characteristics(analysis)
            
            # Infer successful patterns
            self._infer_narrative_patterns(analysis)
            
            return analysis
            
        except Exception as e:
            logger.error(f"❌ Failed to analyze sample {sample_dir}: {e}")
            return None
    
    def _analyze_pdf_content(self, analysis: SampleAnalysis):
        """Extract content patterns from PDF"""
        try:
            # Use existing PDF parser
            try:
                from .pdf_parser import PDFParser
                from .info_extractor import InfoExtractor
            except ImportError:
                from pdf_parser import PDFParser
                from info_extractor import InfoExtractor

            pdf_parser = PDFParser(analysis.pdf_path)
            text = pdf_parser.extract_text_pdfplumber() or pdf_parser.extract_text_pymupdf()

            if text:
                info_extractor = InfoExtractor()
                itinerary_data = info_extractor.extract_all(text)

                # Extract key information
                analysis.destinations = normalize_destination_names(
                    getattr(itinerary_data, 'destinations', [])
                )
                analysis.hotels = [
                    hotel.name
                    for hotel in getattr(itinerary_data, 'hotels', [])
                    if getattr(hotel, 'name', None)
                ]
                analysis.duration_days = len(set(analysis.destinations))
                
                # Extract landmarks from text
                analysis.landmarks = self._extract_landmarks_from_text(text)
                analysis.activities = self._extract_activities_from_text(text)
                
                logger.info(f"   📍 Destinations: {analysis.destinations}")
                logger.info(f"   🏨 Hotels: {len(analysis.hotels)}")
                logger.info(f"   🗼 Landmarks: {analysis.landmarks}")
                
        except Exception as e:
            logger.error(f"❌ PDF analysis failed: {e}")
    
    def _analyze_video_characteristics(self, analysis: SampleAnalysis):
        """Analyze video file characteristics"""
        try:
            video_path = Path(analysis.video_path)
            if video_path.exists():
                # Get file size
                file_size_mb = video_path.stat().st_size / (1024 * 1024)
                
                # Estimate duration and characteristics from file size and naming
                estimated_duration = self._estimate_video_duration(video_path, file_size_mb)
                estimated_segments = max(3, len(analysis.destinations))
                
                # Determine pacing style from content
                pacing_style = self._infer_pacing_style(analysis)
                
                analysis.video_analysis = VideoAnalysis(
                    video_path=str(video_path),
                    duration_seconds=estimated_duration,
                    file_size_mb=file_size_mb,
                    estimated_segments=estimated_segments,
                    pacing_style=pacing_style
                )
                
                logger.info(f"   🎬 Duration: ~{estimated_duration:.0f}s, Size: {file_size_mb:.1f}MB")
                
        except Exception as e:
            logger.error(f"❌ Video analysis failed: {e}")
    
    def _infer_narrative_patterns(self, analysis: SampleAnalysis):
        """Infer successful narrative patterns from the sample"""
        try:
            # Determine narrative style based on destinations and content
            opening_style = self._determine_opening_style(analysis)
            closing_style = self._determine_closing_style(analysis)
            emotional_tone = self._determine_emotional_tone(analysis)
            
            analysis.narrative_pattern = NarrativePattern(
                opening_style=opening_style,
                transition_words=["Then journey to", "Next, explore", "Finally, discover"],
                closing_style=closing_style,
                emotional_tone=emotional_tone,
                pacing_rhythm="build-up"
            )
            
            # Content pattern
            analysis.content_pattern = ContentPattern(
                destinations_per_video=len(analysis.destinations),
                hotels_mentioned=len(analysis.hotels) > 0,
                landmarks_mentioned=len(analysis.landmarks) > 0,
                activities_mentioned=len(analysis.activities) > 0,
                cultural_elements=True,
                food_mentions=True
            )
            
        except Exception as e:
            logger.error(f"❌ Pattern inference failed: {e}")
    
    def _extract_global_patterns(self):
        """Extract global patterns from all analyzed samples"""
        if not self.samples:
            return
        
        # Aggregate patterns
        total_destinations = sum(len(s.destinations) for s in self.samples)
        avg_destinations = total_destinations / len(self.samples)
        
        common_emotional_tones = [s.narrative_pattern.emotional_tone for s in self.samples if s.narrative_pattern]
        most_common_tone = max(set(common_emotional_tones), key=common_emotional_tones.count) if common_emotional_tones else "exciting"
        
        # Get valid video analyses
        valid_video_analyses = [s.video_analysis for s in self.samples if s.video_analysis]
        pacing_styles = [va.pacing_style for va in valid_video_analyses]
        most_common_pacing = max(set(pacing_styles), key=pacing_styles.count) if pacing_styles else "medium"
        
        # Create learned patterns
        self.learned_patterns = {
            "optimal_destinations_count": int(avg_destinations),
            "preferred_emotional_tone": most_common_tone,
            "successful_opening_styles": [s.narrative_pattern.opening_style for s in self.samples if s.narrative_pattern],
            "successful_closing_styles": [s.narrative_pattern.closing_style for s in self.samples if s.narrative_pattern],
            "content_requirements": {
                "include_landmarks": all([s.content_pattern.landmarks_mentioned for s in self.samples if s.content_pattern]) if any(s.content_pattern for s in self.samples) else True,
                "include_activities": all([s.content_pattern.activities_mentioned for s in self.samples if s.content_pattern]) if any(s.content_pattern for s in self.samples) else True,
                "include_cultural_elements": all([s.content_pattern.cultural_elements for s in self.samples if s.content_pattern]) if any(s.content_pattern for s in self.samples) else True,
                "include_food_mentions": all([s.content_pattern.food_mentions for s in self.samples if s.content_pattern]) if any(s.content_pattern for s in self.samples) else True
            },
            "pacing_preferences": {
                "estimated_duration": sum(va.duration_seconds for va in valid_video_analyses) / len(valid_video_analyses) if valid_video_analyses else 30,
                "preferred_pacing": most_common_pacing
            }
        }
        
        logger.info("🎯 Extracted global patterns:")
        logger.info(f"   📊 Optimal destinations: {self.learned_patterns['optimal_destinations_count']}")
        logger.info(f"   🎭 Preferred tone: {self.learned_patterns['preferred_emotional_tone']}")
        logger.info(f"   ⏱️ Target duration: {self.learned_patterns['pacing_preferences']['estimated_duration']:.0f}s")
    
    def generate_improved_script(self, itinerary_data, base_script: str = None, traveler_name: str = None) -> str:
        """Generate improved script using learned patterns with personalization"""
        if not self.learned_patterns:
            self.analyze_all_samples()
        
        # Get the best patterns
        emotional_tone = self.learned_patterns.get("preferred_emotional_tone", "exciting")
        opening_styles = self.learned_patterns.get("successful_opening_styles", [])
        
        # Select best opening style
        opening_style = opening_styles[0] if opening_styles else "Picture yourself"
        
        # Generate improved script based on learned patterns
        destinations = normalize_destination_names(getattr(itinerary_data, 'destinations', []))
        hotels = getattr(itinerary_data, 'hotels', [])
        highlights = getattr(itinerary_data, 'highlights', [])

        # Debug logging to see what we're working with
        logger.info(f"🔍 Script generation - Destinations: {destinations}")
        logger.info(f"🔍 Script generation - Hotels: {[getattr(h, 'name', str(h)) for h in hotels]}")
        logger.info(f"🔍 Script generation - Highlights: {[h.title if hasattr(h, 'title') else str(h) for h in highlights[:3]]}")
        
        # Build script using learned patterns
        script_parts = []
        
        # Opening (learned from successful examples) - DESTINATION-AWARE
        destinations_str = " ".join(destinations).lower()
        highlights_str = " ".join([h.title if hasattr(h, 'title') else str(h) for h in highlights]).lower()
        
        # Check destinations first, then fall back to highlights for context
        is_dubai = "dubai" in destinations_str or "dubai" in highlights_str
        is_european = any(city in destinations_str for city in ["paris", "france", "barcelona", "spain", "rome", "italy", "munich", "germany"]) or any(city in highlights_str for city in ["paris", "france", "barcelona", "spain", "rome", "italy", "eiffel", "colosseum"])
        is_indian = any(city in destinations_str for city in ["goa", "mumbai", "delhi", "india"]) or any(city in highlights_str for city in ["goa", "mumbai", "delhi", "taj", "fort"])
        
        logger.info(f"🔍 Detection - Dubai: {is_dubai}, European: {is_european}, Indian: {is_indian}")
        
        # Personalized opening
        greeting = f"{traveler_name}, " if traveler_name else ""
        
        if is_dubai:
            script_parts.append(f"{greeting}embark on the ultimate {len(highlights)} day Dubai adventure, where luxury meets excitement!")
        elif is_european:
            script_parts.append(f"{greeting}embark on your dream {len(highlights)} day European adventure, where every moment bursts with magic!")
        elif is_indian:
            script_parts.append(f"{greeting}embark on your spectacular {len(highlights)} day Indian adventure, where tradition meets modern luxury!")
        else:
            script_parts.append(f"{greeting}embark on your extraordinary {len(highlights)} day adventure, where luxury meets excitement!")
        
        # Middle sections (destination-specific activities/attractions)
        for i, highlight in enumerate(highlights[:6]):  # Limit based on learned patterns
            title = highlight.title if hasattr(highlight, 'title') else str(highlight)
            
            if i == 0:
                if is_dubai:
                    script_parts.append(f"Glide across the shimmering waters of Dubai Marina on a breathtaking Dhow Cruise, then unleash your adventurous spirit in the mesmerizing Desert Safari.")
                else:
                    script_parts.append(f"Indulge in opulence as you unwind in premium hotels in the romantic streets of {destinations[0] if destinations else 'stunning destinations'}, savoring world-class cuisine and iconic sights.")
            elif i == 1:
                if is_dubai:
                    script_parts.append(f"Ascend the iconic Burj Khalifa for panoramic views that will leave you speechless.")
                else:
                    script_parts.append(f"Discover the vibrant energy of {destinations[1] if len(destinations) > 1 else 'historic cities'}, where culture and history await at every turn.")
            elif i == 2:
                if is_dubai:
                    script_parts.append(f"Stroll through the stunning Dubai Frame and bask in the sun at the pristine Jumeirah Beach and Palm Island.")
                else:
                    script_parts.append(f"Then, bask in the sun-soaked charm of {destinations[2] if len(destinations) > 2 else 'beautiful destinations'}, where breathtaking architecture and lively culture invite you to explore.")
            else:
                script_parts.append(f"Indulge in opulence at {title}, where every detail speaks of luxury and comfort.")
        
        # Closing (destination-appropriate)
        if is_dubai:
            script_parts.append("Your dream Dubai getaway is just a click away—book now!")
        elif is_european:
            script_parts.append("Your unforgettable European escape is just a booking away. Don't wait—secure your adventure today!")
        else:
            script_parts.append("Your extraordinary adventure starts now - book your dream escape today!")
        
        return " ".join(script_parts)
    
    def get_video_generation_config(self) -> Dict[str, Any]:
        """Get optimized video generation configuration based on learned patterns"""
        if not self.learned_patterns:
            self.analyze_all_samples()
        
        return {
            "target_duration": self.learned_patterns.get("pacing_preferences", {}).get("estimated_duration", 30),
            "emotional_tone": self.learned_patterns.get("preferred_emotional_tone", "exciting"),
            "max_destinations": self.learned_patterns.get("optimal_destinations_count", 3),
            "content_requirements": self.learned_patterns.get("content_requirements", {}),
            "narrative_style": "cinematic_storytelling",
            "pacing": self.learned_patterns.get("pacing_preferences", {}).get("preferred_pacing", "medium")
        }
    
    def save_analysis_report(self, output_path: str):
        """Save detailed analysis report"""
        report = {
            "analysis_date": datetime.now().isoformat(),
            "samples_analyzed": len(self.samples),
            "learned_patterns": self.learned_patterns,
            "sample_details": [
                {
                    "id": s.sample_id,
                    "destinations": s.destinations,
                    "hotels_count": len(s.hotels),
                    "landmarks_count": len(s.landmarks),
                    "video_duration": s.video_analysis.duration_seconds if s.video_analysis else 0,
                    "emotional_tone": s.narrative_pattern.emotional_tone if s.narrative_pattern else "unknown"
                }
                for s in self.samples
            ]
        }
        
        with open(output_path, 'w') as f:
            json.dump(report, f, indent=2)
        
        logger.info(f"💾 Saved learning analysis report: {output_path}")
    
    # Helper methods
    def _extract_landmarks_from_text(self, text: str) -> List[str]:
        """Extract landmark mentions from PDF text"""
        landmarks = []
        landmark_patterns = [
            r'\b(Eiffel Tower|Louvre|Notre Dame|Arc de Triomphe)\b',
            r'\b(Sagrada Familia|Park Güell|Las Ramblas)\b',
            r'\b(Burj Khalifa|Dubai Mall|Palm Jumeirah|Burj Al Arab)\b',
            r'\b(Colosseum|Vatican|Trevi Fountain|Spanish Steps)\b',
            r'\b(Big Ben|Tower Bridge|London Eye|Westminster)\b'
        ]
        
        for pattern in landmark_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            landmarks.extend(matches)
        
        return list(set(landmarks))
    
    def _extract_activities_from_text(self, text: str) -> List[str]:
        """Extract activity mentions from PDF text"""
        activities = []
        activity_patterns = [
            r'\b(sightseeing|shopping|dining|cruising|walking tour|city tour)\b',
            r'\b(museum visit|cultural experience|food tasting|photography)\b',
            r'\b(desert safari|beach activities|water sports|adventure)\b'
        ]
        
        for pattern in activity_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            activities.extend(matches)
        
        return list(set(activities))
    
    def _estimate_video_duration(self, video_path: Path, file_size_mb: float) -> float:
        """Estimate video duration from file size and name patterns"""
        # Basic estimation: assume 1MB per second for compressed travel videos
        estimated_duration = max(20, min(60, file_size_mb * 0.8))
        
        # Adjust based on filename patterns
        filename_lower = video_path.name.lower()
        if "short" in filename_lower or "quick" in filename_lower:
            estimated_duration *= 0.7
        elif "full" in filename_lower or "complete" in filename_lower:
            estimated_duration *= 1.3
        
        return estimated_duration
    
    def _infer_pacing_style(self, analysis: SampleAnalysis) -> str:
        """Infer video pacing style from content"""
        dest_count = len(analysis.destinations)
        hotel_count = len(analysis.hotels)
        
        if dest_count >= 4 or hotel_count >= 4:
            return "fast"  # Lots of content, needs faster pacing
        elif dest_count <= 2:
            return "slow"   # Fewer destinations, can be more leisurely
        else:
            return "medium" # Balanced content
    
    def _determine_opening_style(self, analysis: SampleAnalysis) -> str:
        """Determine best opening style for content type"""
        destinations = [dest.lower() for dest in analysis.destinations]

        if any("dubai" in dest for dest in destinations):
            return "Picture yourself stepping into a world of luxury and adventure"
        elif any(keyword in " ".join(destinations) for keyword in ("europe", "france")):
            return "Imagine wandering through centuries of history and romance"
        else:
            return "Embark on an unforgettable journey to discover"
    
    def _determine_closing_style(self, analysis: SampleAnalysis) -> str:
        """Determine best closing style"""
        return "Your dream adventure awaits - book now and create memories that last a lifetime!"
    
    def _determine_emotional_tone(self, analysis: SampleAnalysis) -> str:
        """Determine emotional tone based on destinations"""
        destinations_str = " ".join(analysis.destinations).lower()
        
        if "dubai" in destinations_str:
            return "luxurious"
        elif any(word in destinations_str for word in ["europe", "france", "paris", "italy"]):
            return "romantic"
        elif any(word in destinations_str for word in ["adventure", "mountain", "safari"]):
            return "adventurous"
        else:
            return "exciting"

#!/usr/bin/env python3
"""
Enhanced PDF Itinerary Video Generator - Main Script

Creates cinematic, engaging 3-minute travel videos with real images and music.
"""

import click
import logging
import sys
import os
import re
from pathlib import Path
from typing import Optional, List, Dict, Any
import tempfile
import shutil
import json
import uuid
from datetime import datetime

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv()  # Load .env file from current directory
except ImportError:
    pass  # dotenv not installed, fallback to system env vars

class CostTracker:
    """Track API costs for video generation."""
    
    def __init__(self):
        self.costs = {
            'elevenlabs': {'calls': 0, 'characters': 0, 'cost': 0.0},
            'openai': {'calls': 0, 'tokens_input': 0, 'tokens_output': 0, 'cost': 0.0},
            'pexels': {'calls': 0, 'downloads': 0, 'cost': 0.0},  # Free but track usage
            'unsplash': {'calls': 0, 'downloads': 0, 'cost': 0.0},  # Free but track usage
            'local_processing': {'cost': 0.0},
            'total': 0.0
        }
        
        # Cost rates (approximate)
        self.rates = {
            'elevenlabs_per_1k_chars': 0.22,  # $0.22 per 1000 characters
            'openai_gpt4_input_per_1k_tokens': 0.03,  # $0.03 per 1000 input tokens
            'openai_gpt4_output_per_1k_tokens': 0.06,  # $0.06 per 1000 output tokens
        }
    
    def add_elevenlabs_cost(self, character_count: int):
        """Add ElevenLabs API cost."""
        self.costs['elevenlabs']['calls'] += 1
        self.costs['elevenlabs']['characters'] += character_count
        cost = (character_count / 1000) * self.rates['elevenlabs_per_1k_chars']
        self.costs['elevenlabs']['cost'] += cost
        self._update_total()
    
    def add_openai_cost(self, input_tokens: int, output_tokens: int):
        """Add OpenAI API cost."""
        self.costs['openai']['calls'] += 1
        self.costs['openai']['tokens_input'] += input_tokens
        self.costs['openai']['tokens_output'] += output_tokens
        
        input_cost = (input_tokens / 1000) * self.rates['openai_gpt4_input_per_1k_tokens']
        output_cost = (output_tokens / 1000) * self.rates['openai_gpt4_output_per_1k_tokens']
        cost = input_cost + output_cost
        self.costs['openai']['cost'] += cost
        self._update_total()
    
    def add_pexels_usage(self, api_calls: int, downloads: int):
        """Track Pexels API usage (free but rate limited)."""
        self.costs['pexels']['calls'] += api_calls
        self.costs['pexels']['downloads'] += downloads
        # Pexels is free, but we track usage for rate limit awareness
    
    def add_unsplash_usage(self, api_calls: int, downloads: int):
        """Track Unsplash API usage (free but rate limited)."""
        self.costs['unsplash']['calls'] += api_calls
        self.costs['unsplash']['downloads'] += downloads
        # Unsplash is free, but we track usage
    
    def _update_total(self):
        """Update total cost."""
        self.costs['total'] = (
            self.costs['elevenlabs']['cost'] +
            self.costs['openai']['cost'] +
            self.costs['local_processing']['cost']
        )
    
    def calculate_scale_infrastructure_costs(self, videos_per_day: int = 10000, video_duration: int = 30) -> dict:
        """Calculate AWS infrastructure costs for large-scale video processing"""
        
        # Assumptions based on current video generation
        processing_time_per_video_minutes = 3  # Based on observed performance
        avg_video_size_mb = 27  # Based on current output
        
        # Calculate total processing requirements
        total_processing_hours = (videos_per_day * processing_time_per_video_minutes) / 60
        
        # EC2 Instance Strategy: Multiple c5.2xlarge instances for parallel processing
        # c5.2xlarge: 8 vCPUs, 16 GB RAM, optimized for compute-intensive tasks
        instance_type = "c5.2xlarge"
        vcpus_per_instance = 8
        cost_per_hour = 0.34  # On-demand pricing (us-east-1, varies by region)
        
        # Calculate parallel processing capability
        # Conservative: 1 video per vCPU (video processing is CPU intensive)
        videos_per_instance_parallel = vcpus_per_instance
        
        # Process over 8 hours to avoid peak costs and allow for API rate limits
        processing_window_hours = 8
        videos_per_hour = videos_per_day / processing_window_hours
        instances_needed = max(1, int(videos_per_hour / videos_per_instance_parallel) + 1)
        
        # Calculate EC2 costs
        ec2_daily_cost = instances_needed * cost_per_hour * processing_window_hours
        
        # Additional AWS services
        storage_costs = {
            's3_storage_input': videos_per_day * 0.000023 * 2,  # Input PDFs ~2MB each
            's3_storage_output': videos_per_day * 0.000023 * avg_video_size_mb,  # Output videos
            's3_requests': videos_per_day * 0.0000004 * 15,  # Upload/download requests
            'cloudwatch_logs': 8.0,  # Monitoring, logs, dashboards
        }
        
        orchestration_costs = {
            'lambda_invocations': videos_per_day * 0.0000002 * 5,  # Multiple Lambda functions
            'sqs_messages': videos_per_day * 0.0000004 * 3,  # Queue management
            'step_functions': videos_per_day * 0.000025,  # Workflow orchestration
            'api_gateway': videos_per_day * 0.0000035,  # If using API Gateway
        }
        
        # Spot instance savings (60-70% discount)
        ec2_spot_cost = ec2_daily_cost * 0.35  # ~65% savings
        
        # Reserved instance savings for 1-year term (40-50% discount)
        ec2_reserved_cost = ec2_daily_cost * 0.55  # ~45% savings
        
        # Calculate monthly costs
        monthly_multiplier = 30
        
        return {
            'daily_summary': {
                'videos_processed': videos_per_day,
                'processing_hours_required': total_processing_hours,
                'instances_recommended': instances_needed,
                'instance_type': instance_type,
                'processing_window_hours': processing_window_hours,
                'ec2_cost_ondemand': ec2_daily_cost,
                'ec2_cost_spot': ec2_spot_cost,
                'ec2_cost_reserved': ec2_reserved_cost,
                'storage_cost_daily': sum(storage_costs.values()),
                'orchestration_cost_daily': sum(orchestration_costs.values()),
                'total_infrastructure_daily_ondemand': ec2_daily_cost + sum(storage_costs.values()) + sum(orchestration_costs.values()),
                'total_infrastructure_daily_spot': ec2_spot_cost + sum(storage_costs.values()) + sum(orchestration_costs.values()),
            },
            'monthly_projection': {
                'ec2_cost_monthly_ondemand': ec2_daily_cost * monthly_multiplier,
                'ec2_cost_monthly_spot': ec2_spot_cost * monthly_multiplier,
                'ec2_cost_monthly_reserved': ec2_reserved_cost * monthly_multiplier,
                'total_infrastructure_monthly_ondemand': (ec2_daily_cost + sum(storage_costs.values()) + sum(orchestration_costs.values())) * monthly_multiplier,
                'total_infrastructure_monthly_spot': (ec2_spot_cost + sum(storage_costs.values()) + sum(orchestration_costs.values())) * monthly_multiplier,
            },
            'per_video_costs': {
                'infrastructure_cost_per_video_ondemand': (ec2_daily_cost + sum(storage_costs.values()) + sum(orchestration_costs.values())) / videos_per_day,
                'infrastructure_cost_per_video_spot': (ec2_spot_cost + sum(storage_costs.values()) + sum(orchestration_costs.values())) / videos_per_day,
                'api_costs_per_video': self.costs['elevenlabs']['cost'] + self.costs['openai']['cost'],  # Current video's API costs
                'total_cost_per_video_spot': ((ec2_spot_cost + sum(storage_costs.values()) + sum(orchestration_costs.values())) / videos_per_day) + self.costs['elevenlabs']['cost'] + self.costs['openai']['cost']
            },
            'breakdown': {
                'ec2_details': {
                    'instance_type': instance_type,
                    'instances_count': instances_needed,
                    'hours_per_day': processing_window_hours,
                    'cost_per_hour_per_instance': cost_per_hour,
                    'daily_cost_ondemand': ec2_daily_cost,
                    'daily_cost_spot': ec2_spot_cost,
                    'daily_cost_reserved': ec2_reserved_cost
                },
                'storage_breakdown': storage_costs,
                'orchestration_breakdown': orchestration_costs,
                'optimization_notes': [
                    'Use Spot Instances for 60-65% EC2 savings',
                    'Reserved Instances for 40-45% savings on predictable workloads',
                    'Process during off-peak hours (lower network costs)',
                    'Cache API responses to reduce ElevenLabs/OpenAI costs',
                    'Optimize video compression to reduce S3 storage costs'
                ]
            }
        }
    
    def get_cost_breakdown(self) -> str:
        """Get formatted cost breakdown."""
        breakdown = []
        breakdown.append("=" * 60)
        breakdown.append("VIDEO GENERATION COST BREAKDOWN")
        breakdown.append("=" * 60)
        breakdown.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        breakdown.append("=" * 60)
        breakdown.append("")
        
        # ElevenLabs costs
        eleven = self.costs['elevenlabs']
        if eleven['calls'] > 0:
            breakdown.append("🎙️  ELEVENLABS (Premium Voice)")
            breakdown.append(f"   API Calls: {eleven['calls']}")
            breakdown.append(f"   Characters: {eleven['characters']:,}")
            breakdown.append(f"   Cost: ${eleven['cost']:.4f}")
            breakdown.append("")
        
        # OpenAI costs
        openai = self.costs['openai']
        if openai['calls'] > 0:
            breakdown.append("🤖 OPENAI (Script Generation)")
            breakdown.append(f"   API Calls: {openai['calls']}")
            breakdown.append(f"   Input Tokens: {openai['tokens_input']:,}")
            breakdown.append(f"   Output Tokens: {openai['tokens_output']:,}")
            breakdown.append(f"   Cost: ${openai['cost']:.4f}")
            breakdown.append("")
        
        # Pexels usage (free)
        pexels = self.costs['pexels']
        if pexels['calls'] > 0:
            breakdown.append("📹 PEXELS (Videos - FREE)")
            breakdown.append(f"   API Calls: {pexels['calls']}")
            breakdown.append(f"   Downloads: {pexels['downloads']}")
            breakdown.append(f"   Cost: $0.00 (FREE)")
            breakdown.append("")
        
        # Unsplash usage (free)
        unsplash = self.costs['unsplash']
        if unsplash['calls'] > 0:
            breakdown.append("🖼️  UNSPLASH (Images - FREE)")
            breakdown.append(f"   API Calls: {unsplash['calls']}")
            breakdown.append(f"   Downloads: {unsplash['downloads']}")
            breakdown.append(f"   Cost: $0.00 (FREE)")
            breakdown.append("")
        
        # Local processing
        breakdown.append("💻 LOCAL PROCESSING")
        breakdown.append("   Video editing, image processing, file operations")
        breakdown.append("   Cost: $0.00 (LOCAL)")
        breakdown.append("")
        
        # Add scale infrastructure analysis
        scale_costs = self.calculate_scale_infrastructure_costs()
        breakdown.append("=" * 60)
        breakdown.append("🏭 SCALE INFRASTRUCTURE ANALYSIS (10K videos/day)")
        breakdown.append("=" * 60)
        breakdown.append("")
        
        breakdown.append("☁️  AWS EC2 COMPUTE:")
        breakdown.append(f"   Instance Type: {scale_costs['breakdown']['ec2_details']['instance_type']}")
        breakdown.append(f"   Instances Needed: {scale_costs['breakdown']['ec2_details']['instances_count']}")
        breakdown.append(f"   Processing Window: {scale_costs['breakdown']['ec2_details']['hours_per_day']} hours/day")
        breakdown.append(f"   On-Demand Cost: ${scale_costs['daily_summary']['ec2_cost_ondemand']:.2f}/day")
        breakdown.append(f"   Spot Instances: ${scale_costs['daily_summary']['ec2_cost_spot']:.2f}/day (65% savings)")
        breakdown.append("")
        
        breakdown.append("💾 AWS STORAGE & SERVICES:")
        breakdown.append(f"   S3 Input Storage: ${scale_costs['breakdown']['storage_breakdown']['s3_storage_input']:.3f}/day")
        breakdown.append(f"   S3 Output Storage: ${scale_costs['breakdown']['storage_breakdown']['s3_storage_output']:.2f}/day")
        breakdown.append(f"   S3 API Requests: ${scale_costs['breakdown']['storage_breakdown']['s3_requests']:.3f}/day")
        breakdown.append(f"   CloudWatch Monitoring: ${scale_costs['breakdown']['storage_breakdown']['cloudwatch_logs']:.2f}/day")
        breakdown.append("")
        
        breakdown.append("🔧 ORCHESTRATION SERVICES:")
        breakdown.append(f"   Lambda Functions: ${scale_costs['breakdown']['orchestration_breakdown']['lambda_invocations']:.3f}/day")
        breakdown.append(f"   SQS Queues: ${scale_costs['breakdown']['orchestration_breakdown']['sqs_messages']:.3f}/day")
        breakdown.append(f"   Step Functions: ${scale_costs['breakdown']['orchestration_breakdown']['step_functions']:.2f}/day")
        breakdown.append(f"   API Gateway: ${scale_costs['breakdown']['orchestration_breakdown']['api_gateway']:.3f}/day")
        breakdown.append("")
        
        breakdown.append("📊 SCALE COST SUMMARY:")
        breakdown.append(f"   Daily Infrastructure (On-Demand): ${scale_costs['daily_summary']['total_infrastructure_daily_ondemand']:.2f}")
        breakdown.append(f"   Daily Infrastructure (Spot): ${scale_costs['daily_summary']['total_infrastructure_daily_spot']:.2f}")
        breakdown.append(f"   Monthly Infrastructure (Spot): ${scale_costs['monthly_projection']['total_infrastructure_monthly_spot']:.2f}")
        breakdown.append(f"   Cost per Video (Infrastructure): ${scale_costs['per_video_costs']['infrastructure_cost_per_video_spot']:.4f}")
        breakdown.append(f"   Cost per Video (Total w/ APIs): ${scale_costs['per_video_costs']['total_cost_per_video_spot']:.4f}")
        breakdown.append("")
        
        # Total for single video
        breakdown.append("=" * 60)
        breakdown.append(f"💰 SINGLE VIDEO COST: ${self.costs['total']:.4f}")
        breakdown.append("=" * 60)
        breakdown.append("")
        
        # Cost optimization strategies
        breakdown.append("💡 COST OPTIMIZATION STRATEGIES:")
        for note in scale_costs['breakdown']['optimization_notes']:
            breakdown.append(f"   • {note}")
        if eleven['cost'] > 0:
            breakdown.append("   • Batch ElevenLabs requests to reduce API overhead")
        if openai['cost'] > 0:
            breakdown.append("   • Cache common script patterns")
        breakdown.append("   • Use content CDN for faster video delivery")
        breakdown.append("   • Implement auto-scaling based on demand")
        breakdown.append("")
        
        return "\n".join(breakdown)

# Import enhanced modules
from pdf_parser import PDFParser
from info_extractor import InfoExtractor
from enhanced_content_augmentation import DemoContentAugmenter
from enhanced_narration import EnhancedNarrationGenerator, create_demo_music_file
from enhanced_video_generator import EnhancedVideoGenerator
from llm_enhancer import create_llm_enhancer, ItineraryData
from cloud_llm_enhancer import create_cloud_llm_enhancer
from json_itinerary_parser import JsonItineraryParser, JsonItineraryData

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('enhanced_itinerary_generator.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class EnhancedItineraryVideoGenerator:
    """Enhanced video generator for cinematic 3-minute travel videos."""
    
    def _calculate_dynamic_duration(self, itinerary_data=None, json_itinerary=None) -> int:
        """Calculate video duration based on itinerary content (30s-60s)."""
        try:
            # Base duration
            duration = 30  # seconds
            
            if json_itinerary:
                # For JSON: base on number of highlights and destinations
                highlight_count = len(getattr(json_itinerary, 'highlights', []))
                destination_count = len(getattr(json_itinerary, 'destinations', []))
                
                # Add 3s per highlight, 5s per destination
                duration += min(highlight_count * 3, 20)  # max +20s from highlights
                duration += min(destination_count * 5, 10)  # max +10s from destinations
                
            elif itinerary_data:
                # For PDF: base on hotels, destinations, duration
                hotel_count = len(getattr(itinerary_data, 'hotels', []))
                destination_count = len(getattr(itinerary_data, 'destinations', []))
                
                # Add 4s per hotel, 5s per destination  
                duration += min(hotel_count * 4, 15)  # max +15s from hotels
                duration += min(destination_count * 5, 15)  # max +15s from destinations
            
            # Cap between 30-60 seconds
            calculated_duration = max(30, min(duration, 60))
            logger.info(f"📏 Calculated dynamic video duration: {calculated_duration}s")
            return calculated_duration
            
        except Exception as e:
            logger.warning(f"⚠️ Failed to calculate dynamic duration: {e}")
            return 30  # fallback
    
    def __init__(self, output_dir: str = "enhanced_output", temp_dir: str = None):
        # Create date-based folder structure 
        self.base_output_dir = Path(output_dir)
        self.base_output_dir.mkdir(exist_ok=True)
        self.iteration_dir = self._create_iteration_folder()
        self.output_dir = self.iteration_dir  # Use iteration folder as output
        
        # Initialize cost tracking
        self.cost_tracker = CostTracker()
        
        # Initialize sample learning system
        try:
            from sample_learning_system import SampleLearningSystem
            self.learning_system = SampleLearningSystem()
            logger.info("🎓 Sample Learning System initialized")
        except Exception as e:
            logger.warning(f"⚠️ Learning system unavailable: {e}")
            self.learning_system = None
        
        # Create temporary directory
        if temp_dir:
            self.temp_dir = Path(temp_dir)
            self.temp_dir.mkdir(exist_ok=True)
        else:
            self.temp_dir = Path(tempfile.mkdtemp(prefix="enhanced_itinerary_"))
        
        # Initialize enhanced components
        self.content_augmenter = DemoContentAugmenter(str(self.temp_dir / "images"))
        self.narration_generator = EnhancedNarrationGenerator(str(self.temp_dir / "audio"))
        self.video_generator = EnhancedVideoGenerator(str(self.output_dir))
        self.info_extractor = InfoExtractor()
        
        # Display API key status
        self.display_api_status()
    
    def display_api_status(self):
        """Display status of API keys for real images."""
        unsplash_key = os.getenv('UNSPLASH_ACCESS_KEY')
        pexels_key = os.getenv('PEXELS_API_KEY')
        
        status_msg = "\n🔑 API Key Status:\n"
        status_msg += f"   Unsplash: {'✓ Connected' if unsplash_key else '✗ Not configured'}\n"
        status_msg += f"   Pexels: {'✓ Connected' if pexels_key else '✗ Not configured'}\n"
        
        if not (unsplash_key or pexels_key):
            status_msg += "\n💡 To use real images, set environment variables:\n"
            status_msg += "   export UNSPLASH_ACCESS_KEY=your_key\n"
            status_msg += "   export PEXELS_API_KEY=your_key\n"
            status_msg += "   (Enhanced placeholders will be used instead)\n"
        
        logger.info(status_msg)
    
    def process_pdf_enhanced(self, pdf_path: str, output_filename: str = None, 
                           with_music: bool = True, force_new_videos: bool = False, 
                           text_only: bool = False) -> Optional[str]:
        """Process PDF and generate complete 30-second itinerary video."""
        
        logger.info(f"🎬 Starting enhanced processing of PDF: {pdf_path}")
        
        try:
            # Step 1: Parse PDF
            logger.info("Step 1: Parsing PDF...")
            pdf_parser = PDFParser(pdf_path)
            text_content = pdf_parser.extract_text()
            
            if not text_content:
                logger.error("Failed to extract text from PDF")
                return None
            
            logger.info(f"Extracted {len(text_content)} characters of text")
            
            # Step 2: Extract information
            logger.info("Step 2: Extracting booking information...")
            itinerary_data = self.info_extractor.extract_all(text_content)
            
            self.log_extracted_info(itinerary_data)
            
            # Save extraction data for debugging
            self._save_extraction_data(pdf_path, itinerary_data, text_content)
            
            if not itinerary_data.flights and not itinerary_data.hotels:
                logger.warning("No flights or hotels found - creating generic travel video")
            
            # Step 3: Generate enhanced visual content (videos + images) - SKIP in text-only mode
            if not text_only:
                logger.info("Step 3: Generating enhanced visual content...")
                image_paths = self.generate_enhanced_images(itinerary_data)
                
                # Generate videos for content synchronization (90% of content should be videos)
                video_paths = self.generate_enhanced_videos(itinerary_data, force_new_videos=force_new_videos)
                logger.info(f"Generated {len(video_paths)} enhanced videos")
                
                if not image_paths:
                    logger.error("No images generated")
                    return None
            else:
                logger.info("📝 Text-only mode: Skipping all media generation (images, videos)")
                image_paths = []
                video_paths = []
            
            logger.info(f"Generated {len(image_paths)} enhanced images")
            
            # Step 4: Create cinematic timeline - SKIP in text-only mode
            if not text_only:
                logger.info("Step 4: Creating cinematic 3-minute timeline...")
                timeline = self.content_augmenter.create_cinematic_timeline(itinerary_data)
            else:
                logger.info("📝 Text-only mode: Skipping timeline creation")
                timeline = None
            
            # Step 5: Generate CLOUD LLM-enhanced script (High Quality!)
            logger.info("Step 5: Generating PROFESSIONAL LLM-enhanced script...")
            cloud_enhancer = create_cloud_llm_enhancer()
            
            # Try cloud services first for maximum quality
            if cloud_enhancer.available_service:
                logger.info(f"🤖 Using {cloud_enhancer.available_service.upper()} for professional script generation")
                llm_enhancer = cloud_enhancer
            else:
                logger.warning("⚠️  No cloud LLM services available, falling back to local")
                llm_enhancer = create_llm_enhancer()
            
            # Convert to LLM format (handle both old and new data structures)
            flights_list = []
            for flight in itinerary_data.flights:
                if hasattr(flight, '__dict__'):  # It's a FlightInfo object
                    flights_list.append({
                        'from': getattr(flight, 'departure_city', getattr(flight, 'from_city', 'Unknown')),
                        'to': getattr(flight, 'arrival_city', getattr(flight, 'to_city', 'Unknown')),
                        'date': getattr(flight, 'date', ''),
                        'airline': getattr(flight, 'airline', '')
                    })
                else:  # It's already a dict
                    flights_list.append(flight)
            
            hotels_list = []
            for hotel in itinerary_data.hotels:
                if hasattr(hotel, '__dict__'):  # It's a HotelInfo object
                    hotels_list.append({
                        'name': getattr(hotel, 'name', 'Hotel'),
                        'location': getattr(hotel, 'location', getattr(hotel, 'city', 'Unknown')),
                        'dates': getattr(hotel, 'dates', [])
                    })
                else:  # It's already a dict
                    hotels_list.append(hotel)
            
            llm_data = ItineraryData(
                flights=flights_list,
                hotels=hotels_list,
                dates=itinerary_data.dates,
                destinations=itinerary_data.destinations,
                raw_text=text_content
            )
            
            enhanced_script = llm_enhancer.enhance_video_script(llm_data)
            logger.info("🧠 Enhanced script preview:")
            logger.info(f"'{enhanced_script[:100]}...'")
            
            # Save narration script to file
            self._save_narration_script(enhanced_script)
            
            # If text_only mode, stop here and return success
            if text_only:
                logger.info("📝 Text-only mode: Completed! Saved extraction data and narration script")
                logger.info(f"📁 Data folder: {self.iteration_dir}")
                return str(self.iteration_dir / "text_only_mode.txt")  # Return path to indicate success
            
            # Step 6: Generate enhanced narration with LLM script
            logger.info("Step 6: Generating enhanced narration...")
            # Clean the script to remove Frame markers before TTS
            cleaned_script = self._clean_script_markers(enhanced_script)
            # Temporarily store the cleaned script for the narration generator
            self.narration_generator.custom_script = cleaned_script
            # Pass the extracted traveler name to the narration generator
            self.narration_generator.traveler_name = self._extract_traveler_name(itinerary_data, getattr(self, 'last_processed_pdf_text', ''))
            narration_path = self.narration_generator.generate_enhanced_narration(
                itinerary_data,
                "enhanced_narration.mp3"
            )
            
            # Save the complete script with personal greeting after narration generation
            if hasattr(self.narration_generator, 'last_complete_script'):
                self._save_narration_script(self.narration_generator.last_complete_script)
                logger.info("💾 Updated narration script with personal greeting")
            
            # Step 7: Get background music and mix with narration
            mixed_audio_path = narration_path
            if with_music:
                logger.info("Step 7: Adding background music...")
                music_path = self.get_background_music()
                
                if music_path and narration_path:
                    # Create proper mix of music and narration
                    mixed_audio_path = self.narration_generator.create_music_narration_mix(
                        narration_path, 
                        music_path,
                        "mixed_narration_music.mp3"
                    )
                    logger.info(f"Created mixed audio: {mixed_audio_path}")
            
            # Step 7: Create synchronized cinematic video with content matching
            logger.info("Step 7: Creating synchronized cinematic video...")
            if not output_filename:
                output_filename = f"synchronized_{Path(pdf_path).stem}_30s.mp4"

            segment_metadata = self._build_segment_metadata(itinerary_data=itinerary_data)

            # Use the new synchronized video creation with script-based content matching
            video_path = self.video_generator.create_synchronized_cinematic_video(
                script=enhanced_script,  # Pass the script for content analysis
                video_paths=video_paths,  # Real video clips (90% of content)
                image_paths=image_paths,  # Images for remaining 10%
                narration_path=mixed_audio_path,  # Synchronized audio
                music_path=None,  # Don't add music separately (already mixed)
                output_filename=output_filename,
                segment_metadata=segment_metadata
            )
            
            if video_path:
                logger.info(f"✅ Enhanced video created successfully: {video_path}")
                self.display_video_info(video_path)
                
                # Save cost breakdown
                self._save_cost_breakdown()
                
                return video_path
            else:
                logger.error("❌ Failed to create enhanced video")
                return None
                
        except Exception as e:
            logger.error(f"Error processing PDF: {e}")
            return None
        
        finally:
            # Clean up temporary files
            self.cleanup()
    
    def process_json_itinerary(self, json_path: str, output_filename: str = None,
                              with_music: bool = True, force_new_videos: bool = False,
                              text_only: bool = False) -> Optional[str]:
        """Process JSON itinerary data and generate complete 30-second video with relevant content."""
        
        logger.info(f"🎬 Starting FIXED JSON itinerary processing: {json_path}")
        
        try:
            # Step 1: Parse JSON data
            logger.info("Step 1: Parsing JSON itinerary...")
            json_parser = JsonItineraryParser()
            json_itinerary = json_parser.parse_json_file(json_path)
            
            if not json_itinerary.highlights:
                logger.warning("No highlights found in JSON - creating generic travel video")
            
            # Step 2: Convert JSON to ItineraryData format for compatibility
            logger.info("Step 2: Converting JSON to internal format...")
            itinerary_data = self._convert_json_to_itinerary_data(json_itinerary)
            
            # Save JSON extraction data for debugging
            self._save_json_extraction_data(json_path, json_itinerary)
            
            # Step 3: Generate enhanced visual content (videos + images) - SKIP in text-only mode
            if not text_only:
                logger.info("Step 3: Using JSON assets and generating minimal additional content...")
                
                # FIRST: Download and use images from JSON URLs (prioritize provided assets)
                logger.info("📥 Downloading images from JSON URLs...")
                json_itinerary = json_parser.download_images(json_itinerary)
                
                # Use images provided in JSON
                image_paths = [img.local_path for highlight in json_itinerary.highlights 
                              for img in highlight.images if img.local_path]
                
                json_image_count = len(image_paths)
                logger.info(f"✅ Downloaded {json_image_count} images from JSON URLs")
                
                # SECOND: Only generate additional content if we have very few JSON assets
                video_paths = []
                if json_image_count < 3:  # Only if we have very few assets from JSON
                    logger.info("📹 JSON has limited assets, generating additional videos for specific hotels...")
                    # Generate videos only for the specific hotels mentioned in JSON
                    hotel_search_terms = []
                    for highlight in json_itinerary.highlights:
                        city = self._extract_city_from_hotel_name(highlight.title)
                        if city:
                            hotel_search_terms.extend([f'{city} hotel', f'{city} luxury hotel', f'{city} city'])
                    
                    if hotel_search_terms:
                        hotel_videos = self.content_augmenter.video_downloader.get_travel_videos(
                            hotel_search_terms[:6], force_new=force_new_videos  # Limit to 6 searches
                        )
                        video_paths.extend(hotel_videos)
                    
                    logger.info(f"Generated {len(video_paths)} additional videos for hotels")
                else:
                    logger.info("🎯 JSON provides sufficient assets, skipping API video generation")
                
                # THIRD: Only add destination images if we have very few total assets
                total_assets = len(image_paths) + len(video_paths)
                if total_assets < 5:
                    logger.info("🖼️ Adding minimal destination images...")
                    # Try JSON destinations first, then fallback to extracted destinations
                    destinations_to_use = json_itinerary.destinations[:2] if json_itinerary.destinations else []
                    
                    # If JSON destinations empty, use extracted destinations from PDF  
                    if not destinations_to_use and hasattr(itinerary_data, 'destinations'):
                        destinations_to_use = [dest for _, dest in itinerary_data.destinations[:3]]
                        logger.info(f"📍 Using extracted destinations as fallback: {destinations_to_use}")
                    
                    # Generate destination images
                    for destination in destinations_to_use:
                        dest_image = self.content_augmenter.get_destination_image(destination)
                        if dest_image:
                            image_paths.append(dest_image)
                    
                    # If still no assets, generate generic travel images
                    if total_assets == 0:
                        logger.info("🎨 No specific destinations available, generating generic travel content...")
                        generic_terms = ["european travel", "luxury hotel", "city skyline", "travel adventure"]
                        for term in generic_terms:
                            generic_image = self.content_augmenter.get_destination_image(term)
                            if generic_image:
                                image_paths.append(generic_image)
                
                logger.info(f"📊 Final asset count: {len(image_paths)} images ({json_image_count} from JSON), {len(video_paths)} videos")
            else:
                logger.info("📝 Text-only mode: Skipping all media generation")
                image_paths = []
                video_paths = []
                
            # Step 4: Generate script from JSON data using learning system
            logger.info("Step 4: Generating script from JSON highlights using learned patterns...")
            enhanced_script = self.learning_system.generate_improved_script(json_itinerary)
            
            # Enhance with cloud LLM if available
            cloud_enhancer = create_cloud_llm_enhancer()
            if cloud_enhancer.available_service and not text_only:
                logger.info(f"🤖 Enhancing script with {cloud_enhancer.available_service.upper()}")
                
                # Use proper structured enhancement method (no prompt leak)
                enhanced_script = cloud_enhancer.enhance_video_script_direct(enhanced_script) or enhanced_script
            
            # Save narration script to file
            self._save_narration_script(enhanced_script)
            
            # If text_only mode, stop here and return success
            if text_only:
                logger.info("📝 Text-only mode: Completed! Saved JSON extraction and script")
                logger.info(f"📁 Data folder: {self.iteration_dir}")
                return str(self.iteration_dir / "text_only_mode.txt")
            
            # Step 5: Generate narration with ElevenLabs
            logger.info("Step 5: Generating premium narration with ElevenLabs...")
            cleaned_script = self._clean_script_markers(enhanced_script)
            
            # Try forced ElevenLabs first, fallback to regular if needed
            narration_path = self._generate_forced_elevenlabs_audio(cleaned_script)
            if not narration_path:
                logger.warning("⚠️ ElevenLabs failed, falling back to regular narration")
                self.narration_generator.custom_script = cleaned_script
                # Pass the extracted traveler name to the narration generator
                self.narration_generator.traveler_name = self._extract_traveler_name(itinerary_data, getattr(self, 'last_processed_pdf_text', ''))
                narration_path = self.narration_generator.generate_enhanced_narration(
                    itinerary_data,
                    "enhanced_narration.mp3"
                )
                
                # Save the complete script with personal greeting after narration generation
                if hasattr(self.narration_generator, 'last_complete_script'):
                    self._save_narration_script(self.narration_generator.last_complete_script)
                    logger.info("💾 Updated narration script with personal greeting")
            
            # Step 6: Add background music
            mixed_audio_path = narration_path
            # Initialize mixed_audio_path to narration_path as default
            mixed_audio_path = narration_path
            
            if with_music:
                logger.info("Step 6: Adding background music...")
                music_path = self.get_background_music()
                
                if music_path and narration_path:
                    mixed_audio_path = self.narration_generator.create_music_narration_mix(
                        narration_path,
                        music_path,
                        "mixed_narration_music.mp3"
                    )
                    logger.info(f"Created mixed audio: {mixed_audio_path}")
            else:
                logger.info(f"Using narration-only audio: {narration_path}")
            
            # Step 7: Create synchronized cinematic video
            logger.info("Step 7: Creating synchronized cinematic video...")
            if not output_filename:
                duration = self._calculate_dynamic_duration(json_itinerary=json_itinerary)
                output_filename = f"json_{json_itinerary.task_id[:8]}_{duration}s.mp4"

            segment_metadata = self._build_segment_metadata(itinerary_data=itinerary_data, json_itinerary=json_itinerary)

            video_path = self.video_generator.create_synchronized_cinematic_video(
                script=enhanced_script,
                video_paths=video_paths,
                image_paths=image_paths,
                narration_path=mixed_audio_path,
                music_path=None,  # Already mixed
                output_filename=output_filename,
                segment_metadata=segment_metadata
            )
            
            if video_path:
                logger.info(f"✅ Enhanced JSON video created successfully: {video_path}")
                self.display_video_info(video_path)
                
                # Update JSON with video URL (optional)
                self._update_json_with_video_url(json_path, video_path)
                
                # Copy source JSON to output folder for easy reference
                try:
                    import shutil
                    json_filename = os.path.basename(json_path)
                    destination_json = self.iteration_dir / json_filename
                    shutil.copy2(json_path, destination_json)
                    logger.info(f"📄 Copied source JSON to output: {destination_json}")
                except Exception as e:
                    logger.warning(f"⚠️ Failed to copy source JSON: {e}")
                
                # Save cost breakdown
                self._save_cost_breakdown()
                
                return video_path
            else:
                logger.error("❌ Failed to create enhanced video from JSON")
                return None
                
        except Exception as e:
            logger.error(f"Error processing JSON itinerary: {e}")
            return None
        
        finally:
            # Clean up temporary files
            self.cleanup()
    
    def _convert_json_to_itinerary_data(self, json_itinerary: JsonItineraryData):
        """Convert JSON itinerary to internal ItineraryData format."""
        from info_extractor import HotelInfo, FlightInfo, ItineraryData as InfoItineraryData
        
        # Convert hotels
        hotels = []
        for highlight in json_itinerary.highlights:
            hotel = HotelInfo(
                name=highlight.title,
                city=self._extract_city_from_hotel_name(highlight.title) or "Unknown",
                check_in_date=f"Day {highlight.day}"
            )
            hotels.append(hotel)
        
        # Create minimal flight info (no flights in JSON, but needed for compatibility)
        flights = []
        
        # Create ItineraryData using the correct class from info_extractor
        itinerary_data = InfoItineraryData()
        itinerary_data.flights = flights
        itinerary_data.hotels = hotels
        itinerary_data.destinations = json_itinerary.destinations
        itinerary_data.dates = [f"Day {i}" for i in range(1, json_itinerary.total_days + 1)]
        
        return itinerary_data
    
    def _extract_city_from_hotel_name(self, hotel_name: str) -> Optional[str]:
        """Extract city from hotel name - same logic as JSON parser."""
        hotel_lower = hotel_name.lower()

        city_keywords = {
            'paris': ['gare de l\'est', 'paris', 'francais', 'french'],
            'rome': ['rome', 'roma', 'italian'],
            'venice': ['venice', 'venezia'],
            'amsterdam': ['amsterdam', 'netherlands'],
            'brussels': ['brussels', 'belgium'],
            'florence': ['florence', 'firenze'],
            'vienna': ['vienna', 'wien', 'austria'],
            'milan': ['milan', 'milano'],
            'prague': ['prague', 'praha'],
            'berlin': ['berlin', 'german'],
            'london': ['london', 'british', 'england'],
            'dubai': ['dubai', 'burj', 'jumeirah', 'uae'],
            'abu dhabi': ['abu dhabi', 'yas island', 'saadiyat'],
            'singapore': ['singapore', 'sentosa', 'marina bay'],
            'bangkok': ['bangkok', 'thai'],
            'bali': ['bali', 'ubud', 'seminyak'],
            'maldives': ['maldives'],
            'doha': ['doha', 'qatar'],
            'istanbul': ['istanbul', 'turkey'],
            'tokyo': ['tokyo', 'japan'],
            'kyoto': ['kyoto'],
            'sydney': ['sydney', 'australia'],
            'melbourne': ['melbourne', 'australia'],
            'new york': ['new york', 'manhattan'],
            'los angeles': ['los angeles', 'hollywood'],
            'las vegas': ['las vegas', 'vegas'],
            'san francisco': ['san francisco', 'golden gate'],
            'orlando': ['orlando'],
            'miami': ['miami'],
            'seoul': ['seoul', 'korea'],
            'hong kong': ['hong kong'],
            'phuket': ['phuket', 'patong'],
        }

        for city, keywords in city_keywords.items():
            if any(keyword in hotel_lower for keyword in keywords):
                return city.title()

        return None

    def _extract_day_from_label(self, label: Optional[str]) -> Optional[int]:
        """Extract numeric day value from labels like 'Day 3'."""
        if not label:
            return None

        match = re.search(r"(\d+)", str(label))
        if match:
            try:
                return int(match.group(1))
            except ValueError:
                return None
        return None

    def _find_location_in_texts(self, texts: List[Optional[str]], known_destinations: Optional[List[str]] = None) -> Optional[str]:
        """Infer a location from text snippets and optional known destinations."""
        for text in texts:
            if not text:
                continue
            city = self._extract_city_from_hotel_name(text)
            if city:
                return city

        if known_destinations:
            for destination in known_destinations:
                if not destination:
                    continue
                dest_lower = destination.lower()
                for text in texts:
                    if text and dest_lower in text.lower():
                        return destination

        return None

    def _build_segment_metadata(self, itinerary_data: Any = None, json_itinerary: JsonItineraryData = None) -> List[Dict[str, Any]]:
        """Create ordered metadata entries for overlay and clip alignment."""
        metadata: List[Dict[str, Any]] = []

        # Collect known destinations for better inference
        known_destinations: List[str] = []

        if json_itinerary and getattr(json_itinerary, 'destinations', None):
            known_destinations.extend([dest for dest in json_itinerary.destinations if dest])

        if itinerary_data and getattr(itinerary_data, 'destinations', None):
            for dest_entry in itinerary_data.destinations:
                if isinstance(dest_entry, tuple) and len(dest_entry) == 2:
                    known_destinations.append(dest_entry[1])
                elif dest_entry:
                    known_destinations.append(dest_entry)

        # Remove duplicates while preserving order
        seen = set()
        ordered_destinations = []
        for destination in known_destinations:
            if destination and destination not in seen:
                ordered_destinations.append(destination)
                seen.add(destination)

        if json_itinerary and json_itinerary.highlights:
            sorted_highlights = sorted(json_itinerary.highlights, key=lambda h: (h.day, h.seq_no))

            for index, highlight in enumerate(sorted_highlights):
                text_sources: List[Optional[str]] = [highlight.title]
                media_path = None

                for image in getattr(highlight, 'images', []):
                    if not image:
                        continue
                    if getattr(image, 'local_path', None) and os.path.exists(image.local_path):
                        if not media_path:
                            media_path = image.local_path
                    text_sources.extend([
                        getattr(image, 'caption', None),
                        getattr(image, 'persuasion_text', None),
                        getattr(image, 'current_desc', None)
                    ])

                location = self._find_location_in_texts(text_sources, ordered_destinations)

                if not location and ordered_destinations:
                    # Fallback to destination list by day/index
                    destination_index = (highlight.day - 1) if highlight.day else index
                    if 0 <= destination_index < len(ordered_destinations):
                        location = ordered_destinations[destination_index]

                metadata.append({
                    "day": highlight.day or index + 1,
                    "title": highlight.title,
                    "location": location,
                    "media_path": media_path,
                    "source": "json_highlight"
                })

        elif itinerary_data and getattr(itinerary_data, 'hotels', None):
            for index, hotel in enumerate(itinerary_data.hotels, start=1):
                text_sources = [
                    getattr(hotel, 'name', None),
                    getattr(hotel, 'address', None),
                    getattr(hotel, 'city', None),
                    getattr(hotel, 'country', None)
                ]

                location = self._find_location_in_texts(text_sources, ordered_destinations) or getattr(hotel, 'city', None)
                day_value = self._extract_day_from_label(getattr(hotel, 'check_in_date', None)) or index

                metadata.append({
                    "day": day_value,
                    "title": getattr(hotel, 'name', None) or f"Hotel Day {day_value}",
                    "location": location,
                    "media_path": None,
                    "source": "hotel_info"
                })

        return metadata
    
    def _save_json_extraction_data(self, json_path: str, json_itinerary: JsonItineraryData):
        """Save JSON extraction data to text file."""
        from datetime import datetime
        
        data_file = self.iteration_dir / "extracted_data.txt"
        
        with open(data_file, 'w', encoding='utf-8') as f:
            f.write("=" * 80 + "\n")
            f.write("JSON ITINERARY EXTRACTION DATA\n")
            f.write("=" * 80 + "\n")
            f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Source: {json_path}\n")
            f.write("=" * 80 + "\n\n")
            
            f.write(f"📋 TASK INFO:\n")
            f.write(f"   Task ID: {json_itinerary.task_id}\n")
            f.write(f"   Itinerary ID: {json_itinerary.itinerary_id}\n")
            f.write(f"   Status: {json_itinerary.status}\n")
            f.write(f"   Total Days: {json_itinerary.total_days}\n\n")
            
            f.write(f"🏨 HOTELS EXTRACTED ({len(json_itinerary.hotels)}):\n")
            for i, hotel in enumerate(json_itinerary.hotels, 1):
                f.write(f"   {i}. {hotel}\n")
            f.write("\n")
            
            f.write(f"🏛️ DESTINATIONS IDENTIFIED ({len(json_itinerary.destinations)}):\n")
            for i, dest in enumerate(json_itinerary.destinations, 1):
                f.write(f"   {i}. {dest}\n")
            f.write("\n")
            
            f.write("📅 HIGHLIGHTS BY DAY:\n")
            for highlight in sorted(json_itinerary.highlights, key=lambda x: x.day):
                f.write(f"   Day {highlight.day}: {highlight.title}\n")
                for img in highlight.images:
                    f.write(f"     📷 {img.caption}\n")
                    f.write(f"        URL: {img.image_url}\n")
            f.write("\n")
            
            f.write("=" * 80 + "\n")
        
        logger.info(f"📋 Saved JSON extraction data: {data_file}")
    
    def _update_json_with_video_url(self, json_path: str, video_path: str):
        """Update the original JSON file with the generated video URL."""
        try:
            with open(json_path, 'r') as f:
                data = json.load(f)
            
            # Update video_url field
            data['video_url'] = str(Path(video_path).resolve())
            data['status'] = 'COMPLETED'
            data['finished_at'] = datetime.now().isoformat()
            
            # Save updated JSON
            with open(json_path, 'w') as f:
                json.dump(data, f, indent=2)
            
            logger.info(f"📄 Updated JSON with video URL: {video_path}")
            
        except Exception as e:
            logger.warning(f"⚠️ Failed to update JSON with video URL: {e}")
    
    def _extract_traveler_name(self, itinerary_data: Any, pdf_text: str = "") -> str:
        """Extract the first traveler's name from itinerary data."""
        try:
            # Try to extract from itinerary data first
            if hasattr(itinerary_data, 'raw_json') and itinerary_data.raw_json:
                json_data = itinerary_data.raw_json
                
                # Look for passenger/traveler information
                if 'passenger_details' in json_data:
                    passengers = json_data['passenger_details']
                    if passengers and len(passengers) > 0:
                        first_passenger = passengers[0]
                        if 'first_name' in first_passenger:
                            return first_passenger['first_name']
                        elif 'name' in first_passenger:
                            return first_passenger['name'].split()[0]
                
                # Look for booking details
                if 'booking_details' in json_data:
                    booking = json_data['booking_details']
                    if 'guest_name' in booking:
                        return booking['guest_name'].split()[0]
            
            # Fallback: extract from PDF text using regex
            if pdf_text:
                import re
                # Enhanced patterns for traveler names
                name_patterns = [
                    # MakeMyTrip specific pattern - "Sarvesh Sidhu 2+ Years Experience"
                    r'([A-Z][a-z]+\s+[A-Z][a-z]+)\s*\d+\+?\s*Years?\s*Experience',
                    # Traditional patterns
                    r'(?:Mr\.?|Ms\.?|Mrs\.?)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)',
                    r'Passenger\s*:\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)',
                    r'Name\s*:\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)',
                    r'Guest\s*:\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)',
                    r'Traveller?\s*:\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)',
                    r'Dear\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)'
                ]
                
                for pattern in name_patterns:
                    matches = re.findall(pattern, pdf_text, re.IGNORECASE)
                    if matches:
                        return matches[0]
        
        except Exception as e:
            logger.warning(f"Failed to extract traveler name: {e}")
        
        return None
    
    def _generate_json_sequential_script(self, json_itinerary) -> str:
        """Generate sequential script using learned patterns from reference samples."""
        
        # Use learning system if available
        if self.learning_system:
            try:
                logger.info("🎓 Applying learned patterns to script generation...")
                
                # Get learned patterns
                patterns = self.learning_system.learned_patterns
                if not patterns:
                    # Analyze samples if not already done
                    logger.info("🔍 Analyzing reference samples...")
                    patterns = self.learning_system.analyze_all_samples()
                
                # Extract traveler name for personalization
                pdf_text = ""
                try:
                    if hasattr(self, 'last_processed_pdf_text'):
                        pdf_text = self.last_processed_pdf_text
                except:
                    pass
                
                traveler_name = self._extract_traveler_name(json_itinerary, pdf_text)
                
                # Generate improved script using learned patterns with personalization
                improved_script = self.learning_system.generate_improved_script(json_itinerary, traveler_name=traveler_name)
                
                logger.info("✅ Generated script using learned patterns")
                return improved_script
                
            except Exception as e:
                logger.warning(f"⚠️ Learning system failed, using fallback: {e}")
        
        # Fallback to original method
        script_parts = []
        
        # Get destinations from JSON
        destinations = getattr(json_itinerary, 'destinations', [])
        
        # Enhanced opening based on manual analysis
        if any("dubai" in str(dest).lower() for dest in destinations):
            script_parts.append("Picture yourself stepping into a world where golden dunes meet gleaming skyscrapers...")
        elif any("europe" in str(destinations).lower() or "paris" in str(destinations).lower()):
            script_parts.append("Imagine strolling through cobblestone streets where history whispers from every corner...")
        else:
            script_parts.append("Embark on an extraordinary journey through breathtaking destinations...")
        
        # Sequential highlights with emotional engagement
        for i, highlight in enumerate(json_itinerary.highlights):
            if i == 0:
                script_parts.append(f"Begin your adventure at the magnificent {highlight.title}, where luxury meets comfort.")
            elif i == len(json_itinerary.highlights) - 1:
                script_parts.append(f"Culminate your journey at the stunning {highlight.title}, creating memories to last forever.")
            else:
                script_parts.append(f"Continue to the elegant {highlight.title}, your perfect sanctuary.")
        
        # Compelling closing
        script_parts.append("Your dream adventure starts now - book today and turn wanderlust into reality!")
        
        return " ".join(script_parts)
    
    def _generate_forced_elevenlabs_audio(self, script: str) -> Optional[str]:
        """Force ElevenLabs audio generation with cost tracking, try direct API call first."""
        try:
            from premium_voice import ElevenLabsVoice
            
            # Ensure .env is loaded
            try:
                from dotenv import load_dotenv
                load_dotenv()
                logger.info("🔄 Loaded .env file for ElevenLabs")
            except ImportError:
                logger.info("⚠️ python-dotenv not available, using system env vars")
            
            # Track cost before making the call
            character_count = len(script)
            logger.info(f"💰 ElevenLabs cost estimate: ${(character_count/1000) * 0.22:.4f} for {character_count} characters")
            
            # Try direct ElevenLabs API first
            elevenlabs = ElevenLabsVoice()
            logger.info(f"🔑 ElevenLabs API key available: {elevenlabs.available}")
            
            if not elevenlabs.available:
                logger.error("❌ ElevenLabs API key not found - cannot generate premium audio")
                logger.error("❌ Please check your .env file contains: ELEVENLABS_API_KEY=your_key")
                return None
            
            logger.info("🎙️ Using ElevenLabs API directly...")
            output_path = str(self.iteration_dir / "premium_voice.mp3")
            
            # Generate with ElevenLabs Rachel voice (professional female)
            audio_path = elevenlabs.generate_audio(
                text=script,
                output_path=output_path,
                voice_id=elevenlabs.voices["rachel"],  # Professional voice
                stability=0.8,
                similarity_boost=0.8
            )
            
            if audio_path:
                # Track successful API call cost
                self.cost_tracker.add_elevenlabs_cost(character_count)
                logger.info("✅ ElevenLabs audio generated successfully")
                logger.info(f"💰 ElevenLabs cost added: ${(character_count/1000) * 0.22:.4f}")
                return audio_path
            else:
                logger.error("❌ ElevenLabs API call failed - no cost incurred")
                return None
                
        except Exception as e:
            logger.error(f"❌ Direct ElevenLabs generation failed: {e}")
            return None
    
    def _get_relevant_videos_for_hotels(self, json_itinerary, force_new: bool = False) -> List[str]:
        """Get RELEVANT videos specifically for the hotels and destinations mentioned."""
        video_paths = []
        
        try:
            # Extract specific search terms from JSON
            relevant_terms = []
            
            for highlight in json_itinerary.highlights:
                hotel_name = highlight.title
                
                # Extract city from hotel name or use Paris (from destinations)
                if 'paris' in hotel_name.lower():
                    relevant_terms.extend([
                        'paris hotel lobby',
                        'paris luxury hotel',
                        'paris hotel room',
                        'paris city view'
                    ])
                elif 'libertel' in hotel_name.lower():
                    relevant_terms.extend([
                        'hotel lobby elegant',
                        'hotel reception modern',
                        'luxury hotel interior'
                    ])
                elif 'green house' in hotel_name.lower():
                    relevant_terms.extend([
                        'boutique hotel garden',
                        'hotel with plants',
                        'green hotel interior'
                    ])
                elif 'metropol' in hotel_name.lower():
                    relevant_terms.extend([
                        'luxury hotel exterior',
                        'hotel metropolitan',
                        'upscale hotel lobby'
                    ])
            
            # Add general Paris destination videos
            for destination in json_itinerary.destinations:
                if destination.lower() == 'paris':
                    relevant_terms.extend([
                        'paris tourism attractions',
                        'paris street view',
                        'paris landmarks',
                        'paris city tour'
                    ])
            
            # Get relevant videos with content filtering
            logger.info(f"🎯 Searching for relevant videos: {relevant_terms[:6]}")
            
            if relevant_terms and hasattr(self.content_augmenter, 'video_downloader'):
                api_calls_before = getattr(self.content_augmenter.video_downloader, 'api_calls_made', 0)
                
                video_paths = self.content_augmenter.video_downloader.get_travel_videos(
                    relevant_terms[:6], force_new=force_new
                )
                
                # Track Pexels API usage
                api_calls_after = getattr(self.content_augmenter.video_downloader, 'api_calls_made', 0)
                new_calls = api_calls_after - api_calls_before
                if new_calls > 0:
                    self.cost_tracker.add_pexels_usage(new_calls, len(video_paths))
                
                # Filter out inappropriate content
                video_paths = self._filter_inappropriate_videos(video_paths)
                
                logger.info(f"✅ Found {len(video_paths)} relevant, appropriate videos")
            
        except Exception as e:
            logger.error(f"❌ Failed to get relevant videos: {e}")
        
        return video_paths
    
    def _filter_inappropriate_videos(self, video_paths: List[str]) -> List[str]:
        """Filter out videos with inappropriate content."""
        filtered_paths = []
        
        # Keywords to avoid (case-insensitive)
        bad_keywords = [
            'smoking', 'smoke', 'cigarette', 'cigar',
            'alcohol', 'drink', 'bar', 'nightclub',
            'party', 'crowd', 'protest', 'violence',
            'adult', 'bikini', 'beach party', 'club'
        ]
        
        for video_path in video_paths:
            video_name = Path(video_path).stem.lower()
            
            # Check if video name contains inappropriate keywords
            is_appropriate = True
            for bad_keyword in bad_keywords:
                if bad_keyword in video_name:
                    logger.warning(f"🚫 Filtering inappropriate video: {video_name} (contains: {bad_keyword})")
                    is_appropriate = False
                    break
            
            if is_appropriate:
                filtered_paths.append(video_path)
        
        return filtered_paths

    def _convert_pdf_to_json_format(self, pdf_path: str, itinerary_data) -> str:
        """Convert PDF parsed data to JSON format for unified processing."""
        try:
            # First, get the raw PDF text to extract activities
            from pdf_parser import PDFParser
            pdf_parser = PDFParser(pdf_path)
            raw_text = pdf_parser.extract_text()
            
            # Create JSON structure similar to user_itinerary.json
            json_data = {
                "task_id": str(uuid.uuid4()),
                "itinerary_id": str(uuid.uuid4()),
                "attempt_no": 1,
                "status": "PENDING",
                "error_message": None,
                "created_at": datetime.now().isoformat(),
                "started_at": datetime.now().isoformat(),
                "finished_at": None,
                "video_url": None,
                "destinations": [],
                "highlights": []
            }
            
            # Add destinations if available
            if hasattr(itinerary_data, 'destinations') and itinerary_data.destinations:
                json_data["destinations"] = itinerary_data.destinations
            
            # Extract activities and attractions from PDF text
            highlights = self._extract_activities_from_pdf_text(raw_text)
            json_data["highlights"] = highlights
            
            # If no activities found, fall back to basic hotel conversion
            if not highlights and hasattr(itinerary_data, 'hotels') and itinerary_data.hotels:
                logger.warning("No activities extracted, falling back to hotel-based highlights")
                for idx, hotel in enumerate(itinerary_data.hotels, 1):
                    day = (idx - 1) * 2 + 1  # Day 1, 3, 5, etc.
                    
                    highlight = {
                        "highlight_id": str(uuid.uuid4()),
                        "day": day,
                        "seq_no": 1,
                        "title": hotel.name,
                        "status": "PENDING",
                        "images": [{
                            "image_id": str(uuid.uuid4()),
                            "image_url": "https://via.placeholder.com/900x675?text=" + hotel.name.replace(" ", "+"),
                            "status": "PENDING", 
                            "persuasion_text": None,
                            "caption": hotel.name,
                            "current_desc": None
                        }]
                    }
                    json_data["highlights"].append(highlight)
            
            # Save to temporary JSON file
            pdf_name = Path(pdf_path).stem
            temp_json_path = self.iteration_dir / f"converted_{pdf_name}.json"
            
            with open(temp_json_path, 'w', encoding='utf-8') as f:
                json.dump(json_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"✅ Converted PDF to JSON format: {temp_json_path}")
            logger.info(f"📋 Extracted {len(json_data['highlights'])} activity highlights")
            return str(temp_json_path)
            
        except Exception as e:
            logger.error(f"❌ Failed to convert PDF to JSON format: {e}")
            return None
    
    def _extract_activities_from_pdf_text(self, raw_text: str) -> list:
        """Extract specific activities and attractions from PDF text."""
        import re
        
        activities = []
        day_counter = 1
        
        # Define activity patterns for different types of attractions/activities
        activity_patterns = [
            # Dubai-specific patterns
            (r'Marina\s+Dhow\s+Cruise|Dhow\s+Cruise.*Marina', 'Dubai Marina Dhow Cruise', ['marina', 'cruise', 'dubai']),
            (r'Desert\s+Safari|Arabian.*voyage.*desert', 'Desert Safari Experience', ['desert', 'safari', 'dunes']),
            (r'Burj\s+Khalifa.*(?:124th|Floor|Ticket)', 'Burj Khalifa Observation Deck', ['burj khalifa', 'skyscraper', 'observation']),
            (r'Dubai\s+Frame|Frame.*world.*largest', 'Dubai Frame Visit', ['dubai frame', 'landmark', 'architecture']),
            (r'Jumeirah\s+Beach|Palm\s+Jumeirah', 'Jumeirah Beach & Palm Island', ['jumeirah', 'beach', 'palm']),
            (r'Burj\s+Al\s+Arab', 'Burj Al Arab Hotel Visit', ['burj al arab', 'luxury hotel', 'sail']),
            (r'Dubai\s+Mall|Mall.*Dubai', 'Dubai Mall Shopping', ['dubai mall', 'shopping', 'fountain']),
            (r'Gold.*Spice\s+Souk|Souk.*Gold', 'Gold & Spice Souk Tour', ['souk', 'traditional market', 'gold']),
            (r'Dubai\s+Museum|Museum.*Dubai', 'Dubai Museum Visit', ['dubai museum', 'history', 'culture']),
            (r'Dubai\s+Creek|Creek.*Dubai', 'Dubai Creek Exploration', ['dubai creek', 'waterway', 'traditional']),
            
            # European patterns (for other PDFs)
            (r'Eiffel\s+Tower|Tour\s+Eiffel', 'Eiffel Tower Visit', ['eiffel tower', 'paris', 'landmark']),
            (r'Louvre|Musée\s+du\s+Louvre', 'Louvre Museum Tour', ['louvre', 'museum', 'art']),
            (r'Sagrada\s+Familia|Sagrada\s+Família', 'Sagrada Familia Basilica', ['sagrada familia', 'barcelona', 'architecture']),
            (r'Park\s+Güell|Parc\s+Güell', 'Park Güell Visit', ['park guell', 'gaudi', 'barcelona']),
            (r'Colosseum|Colosseo', 'Colosseum Tour', ['colosseum', 'rome', 'ancient']),
            (r'Vatican|St\.?\s*Peter', 'Vatican City Tour', ['vatican', 'sistine chapel', 'pope']),
            (r'Trevi\s+Fountain|Fontana\s+di\s+Trevi', 'Trevi Fountain Visit', ['trevi fountain', 'rome', 'baroque']),
            
            # Indian patterns (for other PDFs) 
            (r'Taj\s+Mahal', 'Taj Mahal Visit', ['taj mahal', 'agra', 'monument']),
            (r'Red\s+Fort|Lal\s+Qila', 'Red Fort Exploration', ['red fort', 'delhi', 'mughal']),
            (r'India\s+Gate', 'India Gate Memorial', ['india gate', 'delhi', 'memorial']),
            (r'Gateway\s+of\s+India', 'Gateway of India', ['gateway of india', 'mumbai', 'colonial']),
            (r'Goa.*Beach|Beach.*Goa', 'Goa Beach Experience', ['goa', 'beach', 'coast']),
            (r'Fort\s+Aguada|Aguada\s+Fort', 'Fort Aguada Visit', ['fort aguada', 'goa', 'portuguese']),
            
            # Generic patterns
            (r'City\s+Tour|Sightseeing\s+Tour', 'City Sightseeing Tour', ['city tour', 'sightseeing', 'landmarks']),
            (r'Walking\s+Tour|Heritage\s+Walk', 'Heritage Walking Tour', ['walking tour', 'heritage', 'culture']),
            (r'Boat\s+Ride|River\s+Cruise', 'Scenic Boat Experience', ['boat', 'cruise', 'water']),
            (r'Cultural\s+Show|Folk\s+Dance', 'Cultural Performance', ['cultural show', 'traditional', 'performance']),
            (r'Shopping\s+Tour|Market\s+Visit', 'Shopping & Markets', ['shopping', 'local markets', 'souvenirs'])
        ]
        
        text_lower = raw_text.lower()
        
        for pattern, title, keywords in activity_patterns:
            matches = re.finditer(pattern, raw_text, re.IGNORECASE)
            for match in matches:
                # Try to extract day information from nearby text
                match_start = max(0, match.start() - 200)
                match_end = min(len(raw_text), match.end() + 200) 
                context = raw_text[match_start:match_end]
                
                # Look for day patterns in context
                day_match = re.search(r'Day\s+(\d+)|(\d+)(?:st|nd|rd|th)\s+Day', context, re.IGNORECASE)
                if day_match:
                    day = int(day_match.group(1) or day_match.group(2))
                else:
                    day = day_counter
                    day_counter += 1
                
                # Check if this activity is already added (avoid duplicates)
                if not any(h['title'] == title for h in activities):
                    highlight = {
                        "highlight_id": str(uuid.uuid4()),
                        "day": day,
                        "seq_no": len([h for h in activities if h['day'] == day]) + 1,
                        "title": title,
                        "status": "PENDING",
                        "images": [{
                            "image_id": str(uuid.uuid4()),
                            "image_url": "https://via.placeholder.com/900x675?text=" + title.replace(" ", "+"),
                            "status": "PENDING",
                            "persuasion_text": None,
                            "caption": title,
                            "current_desc": None
                        }]
                    }
                    activities.append(highlight)
                    logger.info(f"🎯 Extracted activity: {title} (Day {day})")
                    
                    # Limit to prevent too many activities
                    if len(activities) >= 8:
                        break
            
            if len(activities) >= 8:
                break
        
        # Sort by day and sequence
        activities.sort(key=lambda x: (x['day'], x['seq_no']))
        
        if activities:
            logger.info(f"✅ Successfully extracted {len(activities)} activities from PDF")
        else:
            logger.warning("⚠️ No specific activities found in PDF text")
            
        return activities
    
    def process_pdf_via_json(self, pdf_path: str, output_filename: str = None, 
                           with_music: bool = True, force_new_videos: bool = False,
                           text_only: bool = False) -> Optional[str]:
        """Process PDF by converting to JSON format first, then using JSON pipeline."""
        try:
            logger.info(f"🔄 Processing PDF via JSON conversion: {pdf_path}")
            
            # Step 1: Parse PDF using existing logic
            logger.info("Step 1: Parsing PDF...")
            from pdf_parser import PDFParser
            from info_extractor import InfoExtractor
            
            # Parse PDF text
            pdf_parser = PDFParser(pdf_path)
            extracted_text = pdf_parser.extract_text_pdfplumber() or pdf_parser.extract_text_pymupdf()
            
            # Store PDF text for name extraction
            self.last_processed_pdf_text = extracted_text
            
            # Extract itinerary information
            info_extractor = InfoExtractor()
            itinerary_data = info_extractor.extract_all(extracted_text)
            
            # Save PDF extraction data
            self._save_extraction_data(pdf_path, itinerary_data, extracted_text)
            
            # Step 2: Convert to JSON format
            logger.info("Step 2: Converting PDF data to JSON format...")
            temp_json_path = self._convert_pdf_to_json_format(pdf_path, itinerary_data)
            
            if not temp_json_path:
                logger.error("❌ Failed to convert PDF to JSON format")
                return None
            
            # Step 3: Process using JSON pipeline (this uses ElevenLabs, cost tracking, etc.)
            logger.info("Step 3: Processing via JSON pipeline...")
            
            # Calculate dynamic duration for PDF
            if not output_filename:
                duration = self._calculate_dynamic_duration(itinerary_data=itinerary_data)
                output_filename = f"pdf_via_json_{Path(pdf_path).stem}_{duration}s.mp4"
            
            result = self.process_json_itinerary(
                temp_json_path, 
                output_filename,
                with_music=with_music,
                force_new_videos=force_new_videos,
                text_only=text_only
            )
            
            # Step 4: Copy source PDF to output folder for easy reference
            if result:
                try:
                    import shutil
                    pdf_filename = os.path.basename(pdf_path)
                    destination_pdf = self.iteration_dir / pdf_filename
                    shutil.copy2(pdf_path, destination_pdf)
                    logger.info(f"📄 Copied source PDF to output: {destination_pdf}")
                except Exception as e:
                    logger.warning(f"⚠️ Failed to copy source PDF: {e}")
            
            return result
            
        except Exception as e:
            logger.error(f"❌ PDF via JSON processing failed: {e}")
            return None
    
    def _save_cost_breakdown(self):
        """Save cost breakdown to text file in iteration folder."""
        try:
            cost_file = self.iteration_dir / "cost_breakdown.txt"
            cost_breakdown = self.cost_tracker.get_cost_breakdown()
            
            with open(cost_file, 'w', encoding='utf-8') as f:
                f.write(cost_breakdown)
            
            logger.info(f"💰 Saved cost breakdown: {cost_file}")
            logger.info(f"💰 Total video generation cost: ${self.cost_tracker.costs['total']:.4f}")
            
        except Exception as e:
            logger.error(f"Failed to save cost breakdown: {e}")
    
    def log_extracted_info(self, itinerary_data):
        """Log the extracted information for debugging."""
        logger.info("=== EXTRACTED INFORMATION ===")
        logger.info(f"✈️  Flights found: {len(itinerary_data.flights)}")
        for i, flight in enumerate(itinerary_data.flights):
            logger.info(f"   {i+1}. {flight.flight_number} - {flight.departure_city} to {flight.arrival_city}")
        
        logger.info(f"🏨 Hotels found: {len(itinerary_data.hotels)}")
        for i, hotel in enumerate(itinerary_data.hotels):
            logger.info(f"   {i+1}. {hotel.name} in {hotel.city}")
        
        logger.info(f"📅 Dates: {itinerary_data.dates}")
        logger.info(f"📍 Destinations: {itinerary_data.destinations}")
        logger.info("==============================")
    
    def generate_enhanced_images(self, itinerary_data) -> List[str]:
        """Generate enhanced images with real photos when available."""
        image_paths = []
        
        logger.info("🖼️  Generating enhanced images...")
        
        # Skip flight images (as per user request - focusing on hotels/destinations)
        logger.info("   Skipping flight images (focusing on hotels/destinations)")
        # for i, flight in enumerate(itinerary_data.flights[:5]):  # More flights for 3-minute video
        #     if flight.departure_city and flight.arrival_city:
        #         logger.info(f"   Getting flight image for {flight.departure_city} → {flight.arrival_city}")
        #         flight_image = self.content_augmenter.get_flight_image(flight)
        #         if flight_image:
        #             image_paths.append(flight_image)
        
        # Destination images with real photos
        destinations = []
        for flight in itinerary_data.flights:
            if flight.arrival_city and flight.arrival_city not in destinations:
                destinations.append(flight.arrival_city)
        
        for destination in destinations[:3]:  # Limit for timing
            logger.info(f"   Getting destination image for {destination}")
            dest_image = self.content_augmenter.get_destination_image(destination)
            if dest_image:
                image_paths.append(dest_image)
        
        # Hotel images with real hotel photos
        for hotel in itinerary_data.hotels[:4]:  # Multiple hotels for 3-minute video
            if hotel.name:
                logger.info(f"   Getting hotel image for {hotel.name}")
                hotel_image = self.content_augmenter.get_hotel_image(
                    hotel.name, 
                    hotel.city or ""
                )
                if hotel_image:
                    image_paths.append(hotel_image)
        
        # Ensure we have at least some images for the video
        if len(image_paths) < 35:  # Need many more images for 3-minute video
            logger.info("   Adding additional diverse travel images...")
            # Add diverse travel images for different segment types
            diverse_searches = [
                "travel adventure", "vacation destination", "journey",
                "european architecture", "european culture", "european food",
                "luxury hotel", "airplane window view", "airport terminal",
                "european street scene", "european landmark", "travel photography",
                "destination sunset", "cultural experience", "fine dining",
                "luxury travel", "european cityscape", "travel moments",
                "european cafe", "mountain scenery", "city skyline",
                "historic buildings", "cobblestone streets", "castle view",
                "scenic landscapes", "local markets", "art galleries"
            ]
            for search in diverse_searches:
                if len(image_paths) >= 50:  # Ensure plenty of images for 3-minute video
                    break
                
                generic_image = self.content_augmenter.search_unsplash_images(search, 1)
                if not generic_image:
                    generic_image = self.content_augmenter.search_pexels_images(search, 1)
                
                if generic_image:
                    enhanced = self.content_augmenter.enhance_image(generic_image[0], f"✈️ Travel")
                    image_paths.append(enhanced)
        
        # If still no images, create enhanced placeholders
        if not image_paths:
            logger.warning("   No real images found, creating enhanced placeholders")
            image_paths = [
                self.content_augmenter.create_enhanced_placeholder("destination", "🌍 Amazing Journey"),
                self.content_augmenter.create_enhanced_placeholder("flight", "✈️ Travel Time"),
                self.content_augmenter.create_enhanced_placeholder("hotel", "🏨 Perfect Stay")
            ]
        
        logger.info(f"   Generated {len(image_paths)} total images")
        return image_paths
    
    def generate_enhanced_videos(self, itinerary_data, force_new_videos: bool = False) -> List[str]:
        """Generate enhanced videos with SPECIFIC European cities for perfect content synchronization."""
        video_paths = []
        
        logger.info("🎬 Generating enhanced videos...")
        
        # Extract CLEAN European city names from the itinerary
        european_cities = self._extract_clean_european_cities(itinerary_data)
        logger.info(f"🏛️  Clean European cities found: {european_cities}")
        
        # Download targeted videos
        if hasattr(self.content_augmenter, 'video_downloader') and self.content_augmenter.video_downloader:
            try:
                # Skip flight videos for now (as per user request)
                logger.info("   Skipping flight videos (focusing on hotels/destinations)")
                # flight_videos = self.content_augmenter.video_downloader.get_travel_videos(
                #     ['airplane interior', 'airport departure', 'flight view']
                # )
                # video_paths.extend(flight_videos)
                
                # SPECIFIC city videos for each European destination
                for city in european_cities:
                    logger.info(f"   Getting SPECIFIC videos for {city}...")
                    city_videos = self.content_augmenter.video_downloader.get_travel_videos([
                        f'{city} city',
                        f'{city} tourism', 
                        f'{city} travel',
                        f'{city} landmarks',
                        f'{city} attractions'
                    ], force_new=force_new_videos)
                    video_paths.extend(city_videos)
                
                # Hotel/accommodation videos
                logger.info("   Getting hotel videos...")
                hotel_videos = self.content_augmenter.video_downloader.get_travel_videos(
                    ['luxury hotel', 'hotel lobby', 'accommodation'], force_new=force_new_videos
                )
                video_paths.extend(hotel_videos)
                
                # General travel videos
                logger.info("   Getting general travel videos...")
                general_videos = self.content_augmenter.video_downloader.get_travel_videos(
                    ['travel adventure', 'vacation', 'tourism', 'journey'], force_new=force_new_videos
                )
                video_paths.extend(general_videos)
                
            except Exception as e:
                logger.error(f"Error downloading videos: {e}")
        
        # Remove duplicates
        video_paths = list(set(video_paths))
        
        logger.info(f"   Generated {len(video_paths)} total videos")
        return video_paths
    
    def _extract_clean_european_cities(self, itinerary_data) -> List[str]:
        """Extract clean European city names from itinerary data."""
        # EXPLICIT European cities mapping
        european_cities_map = {
            'paris': 'Paris',
            'amsterdam': 'Amsterdam', 
            'rome': 'Rome',
            'venice': 'Venice',
            'florence': 'Florence',
            'milan': 'Milan',
            'pisa': 'Pisa',
            'zurich': 'Zurich',
            'brussels': 'Brussels',
            'vienna': 'Vienna',
            'innsbruck': 'Innsbruck',
            'padova': 'Padua',
            'mannheim': 'Mannheim',
            'engelberg': 'Engelberg',
            'barcelona': 'Barcelona',
            'madrid': 'Madrid',
            'lisbon': 'Lisbon',
            'berlin': 'Berlin',
            'munich': 'Munich',
            'prague': 'Prague'
        }
        
        found_cities = []
        
        # Search in destinations
        for dest in itinerary_data.destinations:
            dest_lower = str(dest).lower()
            for city_key, city_name in european_cities_map.items():
                if city_key in dest_lower and city_name not in found_cities:
                    found_cities.append(city_name)
        
        # Search in hotels 
        for hotel in itinerary_data.hotels:
            location = ''
            if hasattr(hotel, 'location') and hotel.location:
                location = str(hotel.location).lower()
            elif hasattr(hotel, 'city') and hotel.city:
                location = str(hotel.city).lower()
            elif hasattr(hotel, 'name') and hotel.name:
                location = str(hotel.name).lower()
            
            for city_key, city_name in european_cities_map.items():
                if city_key in location and city_name not in found_cities:
                    found_cities.append(city_name)
        
        # Raw text search removed - not available in this ItineraryData class
        
        # Prioritize major European destinations
        priority_order = ['Paris', 'Rome', 'Venice', 'Amsterdam', 'Florence', 'Brussels', 'Zurich', 'Milan']
        sorted_cities = []
        
        for priority_city in priority_order:
            if priority_city in found_cities:
                sorted_cities.append(priority_city)
        
        # Add remaining cities
        for city in found_cities:
            if city not in sorted_cities:
                sorted_cities.append(city)
        
        return sorted_cities[:8]  # Top 8 cities for variety
    
    def _create_iteration_folder(self) -> Path:
        """Create iteration folder with today's date and incremental number."""
        from datetime import datetime
        
        today = datetime.now().strftime("%Y-%m-%d")
        date_folder = self.base_output_dir / today
        date_folder.mkdir(exist_ok=True)
        
        # Find next iteration number
        existing_iterations = [d for d in date_folder.iterdir() if d.is_dir() and d.name.isdigit()]
        next_iteration = len(existing_iterations) + 1
        
        iteration_folder = date_folder / str(next_iteration)
        iteration_folder.mkdir(exist_ok=True)
        
        print(f"📁 Created iteration folder: {iteration_folder}")
        return iteration_folder
    
    def _save_extraction_data(self, pdf_path: str, itinerary_data, extracted_text: str):
        """Save extracted data to text file for debugging."""
        from datetime import datetime
        
        data_file = self.iteration_dir / "extracted_data.txt"
        
        with open(data_file, 'w', encoding='utf-8') as f:
            f.write("=" * 80 + "\n")
            f.write("PDF ITINERARY DATA EXTRACTION REPORT\n")
            f.write("=" * 80 + "\n")
            f.write(f"PDF File: {pdf_path}\n")
            f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 80 + "\n\n")
            
            # EXTRACTED FLIGHTS
            f.write("EXTRACTED FLIGHTS:\n")
            f.write("-" * 40 + "\n")
            for i, flight in enumerate(itinerary_data.flights, 1):
                f.write(f"{i}. {flight}\n")
            f.write(f"Total flights: {len(itinerary_data.flights)}\n\n")
            
            # EXTRACTED HOTELS
            f.write("EXTRACTED HOTELS:\n") 
            f.write("-" * 40 + "\n")
            for i, hotel in enumerate(itinerary_data.hotels, 1):
                f.write(f"{i}. {hotel}\n")
            f.write(f"Total hotels: {len(itinerary_data.hotels)}\n\n")
            
            # EXTRACTED DESTINATIONS
            f.write("EXTRACTED DESTINATIONS:\n")
            f.write("-" * 40 + "\n")
            for i, dest in enumerate(itinerary_data.destinations, 1):
                f.write(f"{i}. {dest}\n")
            f.write(f"Total destinations: {len(itinerary_data.destinations)}\n\n")
            
            # EXTRACTED DATES
            f.write("EXTRACTED DATES:\n")
            f.write("-" * 40 + "\n")
            for i, date in enumerate(itinerary_data.dates, 1):
                f.write(f"{i}. {date}\n")
            f.write(f"Total dates: {len(itinerary_data.dates)}\n\n")
            
            # RAW TEXT SAMPLE
            f.write("RAW PDF TEXT (First 2000 chars):\n")
            f.write("-" * 40 + "\n")
            f.write(extracted_text[:2000])
            f.write("\n... (truncated)\n\n")
            
            f.write("=" * 80 + "\n")
            f.write("END OF EXTRACTION REPORT\n")
            f.write("=" * 80 + "\n")
        
        print(f"📋 Saved extraction data: {data_file}")

    def _save_narration_script(self, script: str):
        """Save narration script to text file."""
        from datetime import datetime
        
        script_file = self.iteration_dir / "narration_script.txt"
        
        with open(script_file, 'w', encoding='utf-8') as f:
            f.write("=" * 80 + "\n")
            f.write("NARRATION SCRIPT\n")
            f.write("=" * 80 + "\n")
            f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 80 + "\n\n")
            
            # Clean script (remove Frame markers)
            cleaned_script = self._clean_script_markers(script)
            
            f.write("CLEANED NARRATION SCRIPT:\n")
            f.write("-" * 40 + "\n")
            f.write(cleaned_script)
            f.write("\n\n")
            
            f.write("ORIGINAL SCRIPT (with markers):\n") 
            f.write("-" * 40 + "\n")
            f.write(script)
            f.write("\n\n")
            
            f.write("=" * 80 + "\n")
            f.write("END OF NARRATION SCRIPT\n")
            f.write("=" * 80 + "\n")
        
        logger.info(f"📝 Saved narration script: {script_file}")

    def _clean_script_markers(self, script: str) -> str:
        """Remove internal Frame markers from narration script."""
        import re
        
        # Remove Frame references like "FIRST FRAME (3s):", "DAY 1 (8s):", etc.
        cleaned = re.sub(r'(FIRST FRAME|DAY \d+|LAST DAY|LAST FRAME|DAY \d+-\d+)\s*\(\d+s\):\s*', '', script)
        
        # Remove numbered frame markers like "1.", "2.", etc at line starts
        cleaned = re.sub(r'^\s*\d+\.\s*', '', cleaned, flags=re.MULTILINE)
        
        # Remove quote marks that were meant for structure
        cleaned = re.sub(r'^"(.*)"$', r'\1', cleaned.strip())
        
        # Clean up extra whitespace and newlines
        cleaned = re.sub(r'\n\s*\n\s*\n', '\n\n', cleaned)  # Max 2 newlines
        cleaned = re.sub(r'\s+', ' ', cleaned)  # Normalize spaces
        
        return cleaned.strip()
    
    def get_background_music(self) -> Optional[str]:
        """Get background music for the video."""
        # Check for local music files first
        local_music_paths = [
            "music/travel_upbeat.mp3",
            "music/adventure.mp3",
            "assets/background_music.mp3",
            "upbeat_travel.mp3"
        ]
        
        for music_path in local_music_paths:
            if Path(music_path).exists():
                logger.info(f"Using local music: {music_path}")
                return str(Path(music_path))
        
        # Skip the awful beep generator - better to have no music than bad music
        logger.info("No local music files found")
        logger.info("💡 Tip: Add real music files to 'music/' directory for much better results!")
        logger.info("   Or wait for the upcoming Local LLM upgrade with AI-generated music!")
        
        return None
    
    def display_video_info(self, video_path: str):
        """Display information about the created video."""
        try:
            from moviepy.editor import VideoFileClip
            
            with VideoFileClip(video_path) as clip:
                duration = clip.duration
                size = clip.size
                fps = clip.fps
                
                file_size = os.path.getsize(video_path) / 1024 / 1024  # MB
                
                info_msg = f"""
📹 Video Information:
   📁 File: {video_path}
   ⏱️  Duration: {duration:.1f} seconds
   📐 Resolution: {size[0]}x{size[1]}
   🎞️  FPS: {fps}
   💾 Size: {file_size:.1f} MB
                """
                
                logger.info(info_msg)
                
        except Exception as e:
            logger.warning(f"Could not get video info: {e}")
    
    def process_pdf_quick_test(self, pdf_path: str, output_filename: str = None, 
                              with_music: bool = True) -> Optional[str]:
        """Generate 5-10 second quick test video for rapid iteration."""
        
        logger.info(f"🚀 Quick test processing: {pdf_path}")
        
        try:
            # Step 1: Parse PDF
            logger.info("Step 1: Parsing PDF...")
            pdf_parser = PDFParser(pdf_path)
            text_content = pdf_parser.extract_text()
            
            if not text_content:
                logger.error("Failed to extract text from PDF")
                return None
            
            logger.info(f"Extracted {len(text_content)} characters of text")
            
            # Step 2: Extract info
            logger.info("Step 2: Extracting booking information...")
            info_extractor = InfoExtractor()
            itinerary_data = info_extractor.extract_all(text_content)
            itinerary_data.raw_text = text_content
            
            # Step 3: Generate quick content (3 images max)
            logger.info("Step 3: Generating quick test content...")
            image_paths = []
            
            # Quick image generation
            terms = ["paris", "amsterdam", "europe"]
            for i, term in enumerate(terms):
                img_path = self.content_augmenter.get_destination_image(term)
                if img_path:
                    image_paths.append(img_path)
                if len(image_paths) >= 3:
                    break
            
            logger.info(f"Quick test content: {len(image_paths)} images")
            
            # Step 4: Create quick timeline
            logger.info("Step 4: Creating quick test timeline...")
            timeline = self.content_augmenter.create_quick_test_timeline(itinerary_data)
            
            # Step 5: Generate longer quick script for 8-10 seconds
            logger.info("Step 5: Generating quick test narration...")
            script_text = "Ready for an incredible European adventure? Discover Paris, Amsterdam, and breathtaking destinations. Your perfect journey starts here - book today!"
            
            # Quick TTS generation
            narration_path = self.narration_generator.generate_segment_audio(
                script_text, 
                "quick_test_narration.mp3",
                'high'
            )
            
            # Step 6: Create quick video with minimum 8 seconds
            logger.info("Step 6: Creating quick test video...")
            if not output_filename:
                output_filename = f"quick_test_{Path(pdf_path).stem}.mp4"
            
            # Use the cinematic video generator with quick settings
            # Force minimum 8 seconds duration
            video_path = self.video_generator.create_simple_video_with_duration(
                timeline=timeline,
                image_paths=image_paths,
                narration_path=narration_path,
                output_filename=output_filename,
                min_duration=8.0
            )
            
            if video_path:
                logger.info(f"✅ Quick test video created: {video_path}")
                
                # Save cost breakdown (even for quick tests)
                self._save_cost_breakdown()
                
                return video_path
            else:
                logger.error("Failed to create quick test video")
                return None
                
        except Exception as e:
            logger.error(f"Error in quick test: {e}")
            return None
    
    def cleanup(self):
        """Clean up temporary files."""
        try:
            self.content_augmenter.cleanup()
            self.narration_generator.cleanup()
            
            # Remove temp directory
            if self.temp_dir.exists():
                shutil.rmtree(self.temp_dir)
                logger.info("Cleaned up temporary files")
                
        except Exception as e:
            logger.warning(f"Error during cleanup: {e}")


# CLI Interface
@click.group()
@click.version_option(version="2.0.0")
def cli():
    """Enhanced PDF Itinerary Video Generator - Create fun 30-second travel videos!"""
    pass


@cli.command()
@click.argument('pdf_path', type=click.Path(exists=True))
def extract(pdf_path):
    """EXTRACT and show data from PDF WITHOUT creating video (dry-run)."""
    click.echo(f"\n{'='*60}")
    click.echo(f"📋 DRY-RUN EXTRACTION FROM: {pdf_path}")
    click.echo(f"{'='*60}")
    
    try:
        generator = EnhancedItineraryVideoGenerator()
        
        # Step 1: Parse PDF
        from pdf_parser import PDFParser
        pdf_parser = PDFParser(pdf_path)
        text_content = pdf_parser.extract_text()
        
        if not text_content:
            click.echo("❌ Failed to extract text from PDF")
            return
        
        click.echo(f"✅ Extracted {len(text_content)} characters of text")
        
        # Step 2: Extract information  
        itinerary_data = generator.info_extractor.extract_all(text_content)
        
        # Step 3: Save and DISPLAY extraction data
        generator._save_extraction_data(pdf_path, itinerary_data, text_content)
        
        # DETAILED DISPLAY
        click.echo(f"\n🎯 EXTRACTION RESULTS:")
        click.echo(f"{'='*40}")
        
        click.echo(f"\n✈️  FLIGHTS FOUND: {len(itinerary_data.flights)}")
        for i, flight in enumerate(itinerary_data.flights, 1):
            click.echo(f"   {i}. {flight}")
        
        click.echo(f"\n🏨 HOTELS FOUND: {len(itinerary_data.hotels)}")
        for i, hotel in enumerate(itinerary_data.hotels, 1):
            click.echo(f"   {i}. {hotel}")
            
        click.echo(f"\n📍 DESTINATIONS FOUND: {len(itinerary_data.destinations)}")
        for i, dest in enumerate(itinerary_data.destinations, 1):
            click.echo(f"   {i}. {dest}")
            
        click.echo(f"\n📅 DATES FOUND: {len(itinerary_data.dates)}")
        for i, date in enumerate(itinerary_data.dates, 1):
            click.echo(f"   {i}. {date}")
        
        click.echo(f"\n📁 Data saved to: {generator.iteration_dir / 'extracted_data.txt'}")
        click.echo(f"\n✅ EXTRACTION COMPLETE - Review before creating video!")
        
    except Exception as e:
        click.echo(f"❌ Error: {e}")

@cli.command()
@click.argument('pdf_path', type=click.Path(exists=True))
@click.option('--output', '-o', help='Output video filename')
@click.option('--output-dir', default='enhanced_output', help='Output directory')
@click.option('--no-music', is_flag=True, help='Skip background music')
@click.option('--verbose', '-v', is_flag=True, help='Enable verbose logging')
@click.option('--force-new-videos', is_flag=True, help='Skip existing videos and always download new ones')
@click.option('--text-only', is_flag=True, help='Only save text files (extraction + narration) without generating video')
def generate(pdf_path, output, output_dir, no_music, verbose, force_new_videos, text_only):
    """Generate enhanced 30-second video from PDF booking file."""
    
    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    click.echo("=" * 55)
    click.echo(f"📄 Processing PDF: {pdf_path}")
    click.echo("🎯 Target: Complete 30-second itinerary with all details!")
    
    # Create enhanced generator
    generator = EnhancedItineraryVideoGenerator(output_dir=output_dir)
    
    # Process the PDF
    with click.progressbar(length=7, label='Creating magic') as bar:
        result = generator.process_pdf_enhanced(
            pdf_path, 
            output,
            with_music=not no_music,
            force_new_videos=force_new_videos,
            text_only=text_only
        )
        bar.update(7)
    
    if result:
        click.echo(f"\n✅ Success! Enhanced video created:")
        click.echo(f"📁 Location: {result}")
        click.echo(f"⏱️  Duration: ~30 seconds")
        click.echo(f"🎨 Features: Real images, background music, smooth transitions")
        click.echo(f"\n🎉 Your enhanced travel video is ready!")
    else:
        click.echo("\n❌ Failed to create video. Check the logs for details.")
        sys.exit(1)


@cli.command()
@click.argument('pdf_path', type=click.Path(exists=True))
@click.option('--output', '-o', help='Output video filename')
@click.option('--output-dir', default='enhanced_output', help='Output directory')
@click.option('--no-music', is_flag=True, help='Skip background music')
@click.option('--verbose', '-v', is_flag=True, help='Enable verbose logging')
def quicktest(pdf_path, output, output_dir, no_music, verbose):
    """🚀 QUICK TEST: Generate 5-10 second sample video for rapid iteration."""
    
    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    click.echo("🚀 QUICK TEST MODE - 5-10 Second Sample Video")
    click.echo("=" * 55)
    click.echo(f"📄 Processing PDF: {pdf_path}")
    click.echo("⚡ Target: 5-10 second test video for rapid feedback!")
    
    # Create enhanced generator in quick test mode
    generator = EnhancedItineraryVideoGenerator(output_dir=output_dir)
    
    # Process the PDF with quick test settings
    try:
        video_path = generator.process_pdf_quick_test(
            pdf_path, 
            output_filename=output,
            with_music=not no_music
        )
        
        if video_path:
            click.echo(f"\n✅ Quick test video generated: {video_path}")
            click.echo("🎯 Review this sample and let me know if you want changes!")
        else:
            click.echo("❌ Failed to generate quick test video")
            
    except Exception as e:
        logger.error(f"Error in quick test: {e}")
        click.echo(f"❌ Error: {e}")


@cli.command()
@click.argument('pdf_path', type=click.Path(exists=True))
def quick(pdf_path):
    """Quick generate with default settings - fastest way to create video."""
    
    click.echo("⚡ Quick Enhanced Video Generation")
    click.echo("=" * 40)
    
    generator = EnhancedItineraryVideoGenerator()
    
    output_filename = f"quick_{Path(pdf_path).stem}.mp4"
    
    with click.progressbar(length=1, label='Quick processing') as bar:
        result = generator.process_pdf_enhanced(pdf_path, output_filename)
        bar.update(1)
    
    if result:
        click.echo(f"\n⚡ Quick video ready: {result}")
    else:
        click.echo("\n❌ Quick generation failed.")


@cli.command()
def demo():
    """Create demo video with sample data."""
    
    click.echo("🎪 Enhanced Demo Mode")
    click.echo("=" * 30)
    
    # Create sample data
    from info_extractor import FlightInfo, HotelInfo, ItineraryData
    
    sample_itinerary = ItineraryData()
    
    # Sample flights
    flight1 = FlightInfo()
    flight1.flight_number = "UA123"
    flight1.airline = "United Airlines"
    flight1.departure_city = "New York"
    flight1.arrival_city = "Tokyo"
    flight1.departure_date = "2024-04-01"
    sample_itinerary.flights.append(flight1)
    
    flight2 = FlightInfo()
    flight2.flight_number = "JL456" 
    flight2.airline = "JAL"
    flight2.departure_city = "Tokyo"
    flight2.arrival_city = "New York"
    flight2.departure_date = "2024-04-10"
    sample_itinerary.flights.append(flight2)
    
    # Sample hotel
    hotel = HotelInfo()
    hotel.name = "Tokyo Grand Hotel"
    hotel.city = "Tokyo"
    hotel.check_in_date = "2024-04-01"
    hotel.check_out_date = "2024-04-10"
    sample_itinerary.hotels.append(hotel)
    
    sample_itinerary.destinations = [(1, "Tokyo"), (2, "Japan")]
    sample_itinerary.dates = ["2024-04-01", "2024-04-10"]
    
    click.echo("📊 Sample Enhanced Itinerary:")
    click.echo(f"✈️  Flights: {len(sample_itinerary.flights)} roundtrip flights")
    click.echo(f"🏨 Hotels: {hotel.name} in {hotel.city}")
    click.echo(f"📅 Duration: 9 days in Japan")
    click.echo("\n🎬 Creating enhanced demo video...")
    
    generator = EnhancedItineraryVideoGenerator()
    
    # Generate content
    image_paths = generator.generate_enhanced_images(sample_itinerary)
    timeline = generator.content_augmenter.create_cinematic_timeline(sample_itinerary)
    
    # Generate narration
    narration_path = generator.narration_generator.generate_enhanced_narration(
        sample_itinerary, "demo_narration.mp3"
    )
    
    # Get music
    music_path = generator.get_background_music()
    
    # Create video
    video_path = generator.video_generator.create_cinematic_video(
        timeline=timeline,
        image_paths=image_paths,
        narration_path=narration_path,
        music_path=music_path,
        output_filename="enhanced_demo.mp4"
    )
    
    if video_path:
        click.echo(f"\n✅ Enhanced demo video created: {video_path}")
        generator.display_video_info(video_path)
    else:
        click.echo("\n❌ Demo video creation failed")
    
    # Cleanup
    generator.cleanup()


@cli.command()
def setup():
    """Show setup instructions for API keys and optimization."""
    
    click.echo("🛠️  Enhanced Video Generator Setup")
    click.echo("=" * 40)
    
    # Check for .env file
    env_file = Path(".env")
    if env_file.exists():
        click.echo("✓ Found .env file")
    else:
        click.echo("⚠️  No .env file found")
        click.echo("\n🔧 Quick Setup with .env file:")
        click.echo("1. Copy the template:")
        click.echo("   cp env_template.txt .env")
        click.echo("2. Edit .env with your API keys")
        click.echo("3. Run this setup command again")
    
    click.echo("\n🔑 API Keys for Real Images (.env file method):")
    click.echo("1. Unsplash (Free): https://unsplash.com/developers")
    click.echo("   Add to .env: UNSPLASH_ACCESS_KEY=your_access_key")
    click.echo("\n2. Pexels (Free): https://www.pexels.com/api/")
    click.echo("   Add to .env: PEXELS_API_KEY=your_api_key")
    
    click.echo("\n📝 Alternative: Environment Variables")
    click.echo("   export UNSPLASH_ACCESS_KEY=your_access_key")
    click.echo("   export PEXELS_API_KEY=your_api_key")
    
    click.echo("\n🎵 Background Music:")
    click.echo("• Place music files in: music/ directory")
    click.echo("• Supported: .mp3, .wav, .m4a")
    click.echo("• Recommended: 30-60 second upbeat tracks")
    
    click.echo("\n⚡ Performance Tips:")
    click.echo("• Use SSD storage for faster processing")
    click.echo("• Close other video applications")
    click.echo("• Ensure stable internet for image downloads")
    
    click.echo("\n📹 Output Specifications:")
    click.echo("• Resolution: 1920x1080 (Full HD)")
    click.echo("• Duration: Exactly 30 seconds")
    click.echo("• Format: MP4 H.264")
    click.echo("• FPS: 30 for smooth motion")
    
    # Check current environment
    unsplash_key = os.getenv('UNSPLASH_ACCESS_KEY')
    pexels_key = os.getenv('PEXELS_API_KEY')
    
    click.echo("\n📊 Current Status:")
    click.echo(f"   .env file: {'✓ Found' if env_file.exists() else '✗ Not found'}")
    click.echo(f"   Unsplash API: {'✓ Configured' if unsplash_key else '✗ Not set'}")
    click.echo(f"   Pexels API: {'✓ Configured' if pexels_key else '✗ Not set'}")
    
    # Check for music directory
    if Path("music").exists():
        music_files = list(Path("music").glob("*.mp3")) + list(Path("music").glob("*.wav"))
        click.echo(f"   Music files: {len(music_files)} found")
    else:
        click.echo("   Music directory: ✗ Not found")
    
    # Check for env template
    if Path("env_template.txt").exists():
        click.echo(f"   Template file: ✓ Found")
    
    click.echo("\n🚀 Ready to create amazing travel videos!")


@cli.command()
@click.argument('pdf_path', type=click.Path(exists=True))
@click.option('--output', '-o', help='Output video filename')
@click.option('--output-dir', default='enhanced_output', help='Output directory')
@click.option('--no-music', is_flag=True, help='Skip background music')
@click.option('--verbose', '-v', is_flag=True, help='Enable verbose logging')
@click.option('--force-new-videos', is_flag=True, help='Skip existing videos and always download new ones')
@click.option('--text-only', is_flag=True, help='Only save text files (extraction + narration) without generating video')
def generate_pdf_via_json(pdf_path, output, output_dir, no_music, verbose, force_new_videos, text_only):
    """Generate enhanced video from PDF using JSON conversion pipeline (RECOMMENDED)."""
    if verbose:
        logging.basicConfig(level=logging.DEBUG)
    else:
        logging.basicConfig(level=logging.INFO)
    
    try:
        generator = EnhancedItineraryVideoGenerator(output_dir)
        
        video_path = generator.process_pdf_via_json(
            pdf_path=pdf_path,
            output_filename=output,
            with_music=not no_music,
            force_new_videos=force_new_videos,
            text_only=text_only
        )
        
        if video_path and not text_only:
            click.echo(f"\n✅ Enhanced PDF video created successfully!")
            click.echo(f"📹 Video: {video_path}")
            click.echo(f"\n🎉 Your enhanced travel video is ready!")
        elif text_only:
            click.echo(f"\n✅ PDF extraction and script completed!")
            click.echo(f"📁 Data folder: {generator.iteration_dir}")
        else:
            click.echo("❌ Failed to create enhanced video")
            return 1
            
    except Exception as e:
        logger.error(f"Error processing PDF: {e}")
        return 1

@cli.command()
@click.argument('json_path', type=click.Path(exists=True))
@click.option('--output', '-o', help='Output video filename')
@click.option('--output-dir', default='enhanced_output', help='Output directory')
@click.option('--no-music', is_flag=True, help='Skip background music')
@click.option('--verbose', '-v', is_flag=True, help='Enable verbose logging')
@click.option('--force-new-videos', is_flag=True, help='Skip existing videos and always download new ones')
@click.option('--text-only', is_flag=True, help='Only save text files (extraction + narration) without generating video')
def generate_json(json_path, output, output_dir, no_music, verbose, force_new_videos, text_only):
    """Generate enhanced video from structured JSON itinerary data."""
    
    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    click.echo(f"\n{'='*60}")
    click.echo(f"🎬 ENHANCED JSON VIDEO GENERATION")
    click.echo(f"📄 JSON File: {json_path}")
    click.echo(f"📁 Output Directory: {output_dir}")
    click.echo(f"{'='*60}")
    
    try:
        generator = EnhancedItineraryVideoGenerator(output_dir=output_dir)
        
        result = generator.process_json_itinerary(
            json_path,
            output_filename=output,
            with_music=not no_music,
            force_new_videos=force_new_videos,
            text_only=text_only
        )
        
        if result:
            if text_only:
                click.echo(f"\n✅ Text extraction completed!")
                click.echo(f"📁 Data saved to: {result}")
            else:
                click.echo(f"\n✅ Enhanced JSON video created successfully!")
                click.echo(f"📹 Video: {result}")
                click.echo("\n🎉 Your enhanced travel video is ready!")
        else:
            click.echo("\n❌ Video generation failed")
            sys.exit(1)
            
    except Exception as e:
        logger.error(f"❌ Enhanced JSON processing failed: {e}")
        click.echo(f"\n❌ Error: {str(e)}")
        sys.exit(1)


if __name__ == '__main__':
    cli()

#!/usr/bin/env python3
"""
PDF Itinerary Video Generator - Main Script

A comprehensive tool for converting booking PDFs into engaging video itineraries.
"""

import click
import logging
import sys
from pathlib import Path
from typing import Optional
import tempfile
import shutil

# Import our modules
from pdf_parser import PDFParser
from info_extractor import InfoExtractor
from content_augmentation import ContentAugmenter
from destination_utils import normalize_destination_names
from text_to_speech import TextToSpeechEngine, ItineraryNarrationGenerator
from video_generator import VideoGenerator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('itinerary_generator.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class ItineraryVideoGenerator:
    """Main orchestrator class for the entire process."""
    
    def __init__(self, output_dir: str = "output", temp_dir: str = None):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Create temporary directory
        if temp_dir:
            self.temp_dir = Path(temp_dir)
            self.temp_dir.mkdir(exist_ok=True)
        else:
            self.temp_dir = Path(tempfile.mkdtemp(prefix="itinerary_"))
        
        # Initialize components
        self.content_augmenter = ContentAugmenter(str(self.temp_dir / "images"))
        self.tts_engine = TextToSpeechEngine("gtts", str(self.temp_dir / "audio"))
        self.narration_generator = ItineraryNarrationGenerator(self.tts_engine)
        self.video_generator = VideoGenerator(str(self.output_dir))
        self.info_extractor = InfoExtractor()
    
    def process_pdf(self, pdf_path: str, output_filename: str = None) -> Optional[str]:
        """Process a PDF and generate video itinerary."""
        
        logger.info(f"Starting processing of PDF: {pdf_path}")
        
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
            
            # Step 3: Generate content
            logger.info("Step 3: Generating visual content...")
            image_paths = self.generate_images(itinerary_data)
            
            if not image_paths:
                logger.warning("No images generated, creating default content")
                image_paths = [self.content_augmenter.create_title_card(
                    "Your Travel Itinerary", 
                    "Generated from your booking PDF"
                )]
            
            # Step 4: Generate narration
            logger.info("Step 4: Generating narration...")
            audio_path = self.narration_generator.generate_full_narration(
                itinerary_data, 
                "complete_narration.wav"
            )
            
            if not audio_path:
                logger.warning("Failed to generate audio narration")
            
            # Step 5: Create video
            logger.info("Step 5: Creating video...")
            if not output_filename:
                output_filename = f"itinerary_{Path(pdf_path).stem}.mp4"
            
            video_path = self.video_generator.create_itinerary_video(
                image_paths=image_paths,
                audio_path=audio_path,
                title="Your Travel Itinerary",
                subtitle=f"Generated from {Path(pdf_path).name}",
                output_filename=output_filename
            )
            
            if video_path:
                logger.info(f"✅ Video created successfully: {video_path}")
                return video_path
            else:
                logger.error("❌ Failed to create video")
                return None
                
        except Exception as e:
            logger.error(f"Error processing PDF: {e}")
            return None
        
        finally:
            # Clean up temporary files
            self.cleanup()
    
    def log_extracted_info(self, itinerary_data):
        """Log the extracted information for debugging."""
        logger.info("=== EXTRACTED INFORMATION ===")
        logger.info(f"Flights found: {len(itinerary_data.flights)}")
        for i, flight in enumerate(itinerary_data.flights):
            logger.info(f"  Flight {i+1}: {flight.flight_number} - {flight.departure_city} to {flight.arrival_city}")
        
        logger.info(f"Hotels found: {len(itinerary_data.hotels)}")
        for i, hotel in enumerate(itinerary_data.hotels):
            logger.info(f"  Hotel {i+1}: {hotel.name} in {hotel.city}")
        
        logger.info(f"Dates found: {itinerary_data.dates}")
        logger.info(f"Destinations found: {normalize_destination_names(itinerary_data.destinations)}")
        logger.info("==============================")
    
    def generate_images(self, itinerary_data) -> list:
        """Generate images for the video."""
        image_paths = []
        
        # Create title card
        title_card = self.content_augmenter.create_title_card(
            "Your Travel Itinerary",
            "Let's explore your journey"
        )
        image_paths.append(title_card)
        
        # Generate flight images
        for i, flight in enumerate(itinerary_data.flights):
            if flight.departure_city and flight.arrival_city:
                flight_text = f"Flight to {flight.arrival_city}"
                flight_image = self.content_augmenter.get_flight_image(flight_text)
                if flight_image:
                    image_paths.append(flight_image)
                
                # Create route map
                route_map = self.content_augmenter.create_route_map(
                    flight.departure_city, 
                    flight.arrival_city
                )
                if route_map:
                    image_paths.append(route_map)
        
        # Generate hotel images
        for hotel in itinerary_data.hotels:
            if hotel.name:
                hotel_image = self.content_augmenter.get_hotel_image(hotel.name)
                if hotel_image:
                    image_paths.append(hotel_image)
        
        # Generate destination images
        for destination in normalize_destination_names(itinerary_data.destinations)[:5]:  # Limit to 5 destinations
            dest_image = self.content_augmenter.get_destination_image(destination)
            if dest_image:
                image_paths.append(dest_image)
        
        # Create timeline if we have dates and events
        events = []
        for flight in itinerary_data.flights:
            if flight.departure_city and flight.arrival_city:
                events.append(f"Flight to {flight.arrival_city}")
        for hotel in itinerary_data.hotels:
            if hotel.name:
                events.append(f"Stay at {hotel.name}")
        
        if itinerary_data.dates and events:
            timeline = self.content_augmenter.create_itinerary_timeline(
                itinerary_data.dates[:len(events)], 
                events
            )
            if timeline:
                image_paths.append(timeline)
        
        return image_paths
    
    def cleanup(self):
        """Clean up temporary files."""
        try:
            self.content_augmenter.cleanup()
            self.tts_engine.cleanup()
            
            # Remove temp directory
            if self.temp_dir.exists():
                shutil.rmtree(self.temp_dir)
                logger.info("Cleaned up temporary files")
                
        except Exception as e:
            logger.warning(f"Error during cleanup: {e}")


# CLI Interface
@click.group()
@click.version_option(version="1.0.0")
def cli():
    """PDF Itinerary Video Generator - Convert booking PDFs into engaging videos."""
    pass


@cli.command()
@click.argument('pdf_path', type=click.Path(exists=True))
@click.option('--output', '-o', help='Output video filename')
@click.option('--output-dir', default='output', help='Output directory (default: output)')
@click.option('--temp-dir', help='Temporary directory (default: auto-generated)')
@click.option('--verbose', '-v', is_flag=True, help='Enable verbose logging')
def generate(pdf_path, output, output_dir, temp_dir, verbose):
    """Generate video itinerary from PDF booking file."""
    
    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    click.echo("🎬 PDF Itinerary Video Generator")
    click.echo("=" * 50)
    click.echo(f"📄 Processing PDF: {pdf_path}")
    
    # Create generator instance
    generator = ItineraryVideoGenerator(output_dir=output_dir, temp_dir=temp_dir)
    
    # Process the PDF
    with click.progressbar(length=5, label='Processing') as bar:
        bar.update(1)  # PDF parsing
        result = generator.process_pdf(pdf_path, output)
        bar.update(4)  # Complete
    
    if result:
        click.echo(f"✅ Success! Video created: {result}")
        click.echo("\n🎉 Your travel itinerary video is ready!")
        click.echo(f"📁 Location: {result}")
    else:
        click.echo("❌ Failed to create video. Check the logs for details.")
        sys.exit(1)


@cli.command()
@click.argument('pdf_path', type=click.Path(exists=True))
def analyze(pdf_path):
    """Analyze PDF and show extracted information without generating video."""
    
    click.echo("🔍 Analyzing PDF...")
    
    try:
        # Parse PDF
        pdf_parser = PDFParser(pdf_path)
        text_content = pdf_parser.extract_text()
        
        if not text_content:
            click.echo("❌ Could not extract text from PDF")
            return
        
        # Extract information
        info_extractor = InfoExtractor()
        itinerary_data = info_extractor.extract_all(text_content)
        
        # Display results
        click.echo("\n📊 ANALYSIS RESULTS")
        click.echo("=" * 30)
        
        click.echo(f"\n✈️  FLIGHTS ({len(itinerary_data.flights)}):")
        for i, flight in enumerate(itinerary_data.flights, 1):
            click.echo(f"  {i}. {flight.flight_number or 'N/A'} - {flight.departure_city or flight.departure_airport or 'N/A'} → {flight.arrival_city or flight.arrival_airport or 'N/A'}")
        
        click.echo(f"\n🏨 HOTELS ({len(itinerary_data.hotels)}):")
        for i, hotel in enumerate(itinerary_data.hotels, 1):
            click.echo(f"  {i}. {hotel.name or 'N/A'} in {hotel.city or 'N/A'}")
            if hotel.check_in_date or hotel.check_out_date:
                click.echo(f"     Check-in: {hotel.check_in_date or 'N/A'}, Check-out: {hotel.check_out_date or 'N/A'}")
        
        click.echo(f"\n📅 DATES ({len(itinerary_data.dates)}):")
        for date in itinerary_data.dates:
            click.echo(f"  • {date}")
        
        destinations = normalize_destination_names(itinerary_data.destinations)
        click.echo(f"\n📍 DESTINATIONS ({len(destinations)}):")
        for dest in destinations:
            click.echo(f"  • {dest}")
        
        click.echo(f"\n🔢 CONFIRMATION NUMBERS ({len(itinerary_data.confirmation_numbers)}):")
        for conf in itinerary_data.confirmation_numbers:
            click.echo(f"  • {conf}")
        
    except Exception as e:
        click.echo(f"❌ Error analyzing PDF: {e}")


@cli.command()
def demo():
    """Run a demonstration with sample data."""
    
    click.echo("🎪 Running Demo Mode")
    click.echo("=" * 30)
    
    # Create sample data
    from info_extractor import FlightInfo, HotelInfo, ItineraryData
    
    # Sample itinerary
    sample_itinerary = ItineraryData()
    
    # Add sample flight
    flight = FlightInfo()
    flight.flight_number = "AA123"
    flight.airline = "American Airlines"
    flight.departure_city = "New York"
    flight.arrival_city = "Paris"
    flight.departure_date = "2024-03-15"
    sample_itinerary.flights.append(flight)
    
    # Add sample hotel
    hotel = HotelInfo()
    hotel.name = "Hotel de Paris"
    hotel.city = "Paris"
    hotel.check_in_date = "2024-03-15"
    hotel.check_out_date = "2024-03-20"
    sample_itinerary.hotels.append(hotel)
    
    # Add sample data
    sample_itinerary.destinations = ["Paris", "France"]
    sample_itinerary.dates = ["2024-03-15", "2024-03-20"]
    
    click.echo("📊 Sample Itinerary Data:")
    click.echo(f"✈️  Flight: {flight.airline} {flight.flight_number} from {flight.departure_city} to {flight.arrival_city}")
    click.echo(f"🏨 Hotel: {hotel.name} in {hotel.city}")
    click.echo(f"📅 Dates: {' to '.join(sample_itinerary.dates)}")
    
    # Generate demo video
    click.echo("\n🎬 Generating demo video...")
    
    generator = ItineraryVideoGenerator()
    
    # Generate images
    image_paths = generator.generate_images(sample_itinerary)
    
    # Generate narration
    audio_path = generator.narration_generator.generate_full_narration(
        sample_itinerary, 
        "demo_narration.wav"
    )
    
    # Create video
    video_path = generator.video_generator.create_itinerary_video(
        image_paths=image_paths,
        audio_path=audio_path,
        title="Demo Travel Itinerary",
        subtitle="Sample video generation",
        output_filename="demo_itinerary.mp4"
    )
    
    if video_path:
        click.echo(f"✅ Demo video created: {video_path}")
    else:
        click.echo("❌ Failed to create demo video")
    
    # Cleanup
    generator.cleanup()


if __name__ == '__main__':
    cli()

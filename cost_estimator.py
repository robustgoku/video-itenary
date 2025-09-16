"""Utility for estimating AWS cost for generating travel videos.

This script approximates per-video and total daily cost based on common
infrastructure components used by the project. It takes into account:

- **Text-to-Speech (Amazon Polly)** – choose between standard and neural voices
  which have different per-character pricing.
- **Compute time** – a simple per-video compute estimate for rendering.
- **S3 storage** – cost for storing the output video for one month.
- **Data transfer out** – egress cost when viewers download the video. Multiple
  downloads increase this cost.

The defaults mirror previous rough estimates (1000 characters, 5 MB video,
standard voice, one download). Override the parameters to see how
high-resolution output, neural voices, or additional egress affect pricing.
"""
from __future__ import annotations

from dataclasses import dataclass


def _dynamic_currency(value: float, *, minimum_decimals: int = 2, maximum_decimals: int = 6) -> str:
    """Return a currency string with enough precision for small numbers."""

    if value == 0:
        return "$0.00"

    decimals = minimum_decimals
    abs_value = abs(value)

    while decimals < maximum_decimals and abs_value < 10 ** (-decimals):
        decimals += 1

    return f"${value:.{decimals}f}"


@dataclass
class CostConfig:
    """Configuration values for cost estimation."""

    chars_per_video: int = 1000
    video_mb: float = 5.0
    downloads_per_video: int = 1
    voice: str = "standard"  # "standard" or "neural"
    compute_cost_per_video: float = 0.0003

    # AWS pricing constants (USD)
    tts_rates = {
        "standard": 16 / 1_000_000,  # $16 per 1M characters
        "neural": 24 / 1_000_000,    # $24 per 1M characters
    }
    storage_rate_per_gb_month: float = 0.023  # S3 standard
    transfer_rate_per_gb: float = 0.09        # data transfer out to internet


def estimate_cost(num_videos: int, cfg: CostConfig | None = None) -> dict:
    """Estimate AWS costs for generating ``num_videos`` travel videos.

    Returns a dictionary with per-component, per-video, and total costs.
    """
    cfg = cfg or CostConfig()
    size_gb = cfg.video_mb / 1024

    tts_per_video = cfg.chars_per_video * cfg.tts_rates[cfg.voice]
    storage_per_video = size_gb * cfg.storage_rate_per_gb_month
    transfer_per_video = size_gb * cfg.transfer_rate_per_gb * cfg.downloads_per_video
    compute_per_video = cfg.compute_cost_per_video

    per_video = tts_per_video + storage_per_video + transfer_per_video + compute_per_video
    total = per_video * num_videos

    return {
        "tts": tts_per_video * num_videos,
        "compute": compute_per_video * num_videos,
        "storage": storage_per_video * num_videos,
        "transfer": transfer_per_video * num_videos,
        "per_video": per_video,
        "total": total,
    }


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Estimate AWS cost for batch video generation.")
    parser.add_argument("--videos", type=int, default=10_000, help="Number of videos to generate per day")
    parser.add_argument("--chars", type=int, default=1000, help="Average character count per video")
    parser.add_argument("--video-mb", type=float, default=5.0, help="Average size of each video in megabytes")
    parser.add_argument("--downloads", type=int, default=1, help="Downloads per video (egress multiplier)")
    parser.add_argument("--voice", choices=["standard", "neural"], default="standard", help="Amazon Polly voice type")
    args = parser.parse_args()

    cfg = CostConfig(
        chars_per_video=args.chars,
        video_mb=args.video_mb,
        downloads_per_video=args.downloads,
        voice=args.voice,
    )
    result = estimate_cost(args.videos, cfg)

    per_video_cents = result['per_video'] * 100
    if per_video_cents < 0.1:
        cents_precision = 4
    elif per_video_cents < 1:
        cents_precision = 3
    else:
        cents_precision = 2

    per_video_display = _dynamic_currency(result['per_video'], minimum_decimals=4, maximum_decimals=8)
    total_display = _dynamic_currency(result['total'], minimum_decimals=2, maximum_decimals=2)
    cents_display = f"{per_video_cents:.{cents_precision}f}"

    print(f"Per-video cost: {per_video_display} ({cents_display}¢)")
    print(f"Daily cost ({args.videos} videos): {total_display}")

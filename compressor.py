#!/usr/bin/env python3
"""
Simple Video Compressor
-----------------------
A CLI tool to compress video files using FFmpeg.

Usage:
    python3 compressor.py input.mp4
    python3 compressor.py input.mp4 -o output.mp4 -r 720 -q 28
    python3 compressor.py input.mp4 --codec libx265 --quality 30
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time

try:
    import ffmpeg
except ImportError:
    print("Error: ffmpeg-python is not installed.")
    print("Install it with: pip3 install ffmpeg-python")
    sys.exit(1)


# ─── Helpers ────────────────────────────────────────────────────────────────────


def check_ffmpeg():
    """Check if FFmpeg is installed on the system."""
    if shutil.which("ffmpeg") is None:
        print("Error: FFmpeg is not installed on your system.")
        print()
        print("Install it with:")
        print("  macOS:   brew install ffmpeg")
        print("  Ubuntu:  sudo apt install ffmpeg")
        print("  Windows: choco install ffmpeg")
        sys.exit(1)


def get_video_info(filepath):
    """Get video file information using ffprobe."""
    try:
        probe = ffmpeg.probe(filepath)
    except ffmpeg.Error as e:
        print(f"Error: Could not read video file '{filepath}'")
        print(f"  {e.stderr.decode().strip() if e.stderr else 'Unknown error'}")
        sys.exit(1)

    video_stream = next(
        (s for s in probe["streams"] if s["codec_type"] == "video"), None
    )
    audio_stream = next(
        (s for s in probe["streams"] if s["codec_type"] == "audio"), None
    )

    if video_stream is None:
        print(f"Error: No video stream found in '{filepath}'")
        sys.exit(1)

    # Duration from format or stream
    duration = float(probe["format"].get("duration", 0))

    info = {
        "width": int(video_stream.get("width", 0)),
        "height": int(video_stream.get("height", 0)),
        "codec": video_stream.get("codec_name", "unknown"),
        "bitrate": int(probe["format"].get("bit_rate", 0)),
        "duration": duration,
        "size": int(probe["format"].get("size", 0)),
        "fps": eval(video_stream.get("r_frame_rate", "0/1")),
        "audio_codec": audio_stream.get("codec_name", "none") if audio_stream else "none",
    }
    return info


def format_size(size_bytes):
    """Format bytes into a human-readable string."""
    for unit in ["B", "KB", "MB", "GB"]:
        if size_bytes < 1024:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.2f} TB"


def format_duration(seconds):
    """Format seconds into HH:MM:SS."""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def print_header():
    """Print a stylish header."""
    print()
    print("╔══════════════════════════════════════════╗")
    print("║        🎬  Video Compressor  🎬         ║")
    print("╚══════════════════════════════════════════╝")
    print()


def print_video_info(label, info, filepath):
    """Print formatted video information."""
    print(f"  📄 {label}: {os.path.basename(filepath)}")
    print(f"     Resolution : {info['width']}×{info['height']}")
    print(f"     Codec      : {info['codec']}")
    print(f"     Duration   : {format_duration(info['duration'])}")
    print(f"     Bitrate    : {info['bitrate'] // 1000} kbps")
    print(f"     FPS        : {info['fps']:.2f}")
    print(f"     Audio      : {info['audio_codec']}")
    print(f"     File size  : {format_size(info['size'])}")
    print()


# ─── Compression ────────────────────────────────────────────────────────────────


RESOLUTION_MAP = {
    2160: (3840, 2160),
    1440: (2560, 1440),
    1080: (1920, 1080),
    720: (1280, 720),
    480: (854, 480),
    360: (640, 360),
}


def compress_video(input_path, output_path, resolution=None, crf=23, codec="libx264",
                   audio_bitrate="128k", preset="medium"):
    """
    Compress a video file using FFmpeg.

    Args:
        input_path:     Path to the input video file.
        output_path:    Path for the compressed output file.
        resolution:     Target height in pixels (e.g., 720, 480). None = keep original.
        crf:            Constant Rate Factor (0–51). Higher = smaller file, lower quality.
        codec:          Video codec to use (libx264 or libx265).
        audio_bitrate:  Audio bitrate (e.g., '128k', '64k').
        preset:         Encoding speed preset (ultrafast, fast, medium, slow, veryslow).
    """
    stream = ffmpeg.input(input_path)

    # Separate video and audio streams
    video = stream.video
    audio = stream.audio

    # Apply resolution scaling if requested
    if resolution and resolution in RESOLUTION_MAP:
        target_w, target_h = RESOLUTION_MAP[resolution]
        # Scale to fit within target, maintaining aspect ratio
        # -2 ensures dimensions are divisible by 2 (required by most codecs)
        video = video.filter("scale", -2, target_h)

    # Build output with encoding options
    output = ffmpeg.output(
        video,
        audio,
        output_path,
        vcodec=codec,
        crf=crf,
        preset=preset,
        acodec="aac",
        audio_bitrate=audio_bitrate,
        movflags="faststart",  # Optimize for web streaming
    )

    # Overwrite output file if it exists
    output = output.overwrite_output()

    print("  ⚙️  Compressing... (this may take a while)")
    print(f"     Codec   : {codec}")
    print(f"     CRF     : {crf}")
    print(f"     Preset  : {preset}")
    if resolution:
        print(f"     Scale to: {resolution}p")
    print()

    start_time = time.time()

    try:
        output.run(quiet=True)
    except ffmpeg.Error as e:
        print(f"  ❌ Compression failed!")
        stderr_output = e.stderr.decode() if e.stderr else "Unknown error"
        # Show last few lines of FFmpeg error
        for line in stderr_output.strip().split("\n")[-5:]:
            print(f"     {line}")
        sys.exit(1)

    elapsed = time.time() - start_time
    return elapsed


# ─── Main ───────────────────────────────────────────────────────────────────────


def build_parser():
    """Build the argument parser."""
    parser = argparse.ArgumentParser(
        description="🎬 Simple Video Compressor — Compress videos using FFmpeg",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s video.mp4                        Compress with defaults (CRF 23, x264)
  %(prog)s video.mp4 -o small.mp4           Specify output filename
  %(prog)s video.mp4 -r 720                 Downscale to 720p
  %(prog)s video.mp4 -q 30                  Lower quality, smaller file
  %(prog)s video.mp4 --codec libx265        Use H.265 for better compression
  %(prog)s video.mp4 -r 480 -q 28 -p fast   Combine options
        """,
    )

    parser.add_argument("input", help="Path to the input video file")
    parser.add_argument("-o", "--output", help="Output file path (default: input_compressed.ext)")
    parser.add_argument(
        "-r", "--resolution",
        type=int,
        choices=sorted(RESOLUTION_MAP.keys()),
        help="Target resolution height (e.g., 720, 480, 360)",
    )
    parser.add_argument(
        "-q", "--quality",
        type=int,
        default=23,
        help="CRF quality (0-51, default: 23). Higher = smaller file, lower quality",
    )
    parser.add_argument(
        "--codec",
        choices=["libx264", "libx265"],
        default="libx264",
        help="Video codec (default: libx264). libx265 gives better compression",
    )
    parser.add_argument(
        "-p", "--preset",
        choices=["ultrafast", "superfast", "veryfast", "faster", "fast",
                 "medium", "slow", "slower", "veryslow"],
        default="medium",
        help="Encoding speed preset (default: medium). Slower = better compression",
    )
    parser.add_argument(
        "--audio-bitrate",
        default="128k",
        help="Audio bitrate (default: 128k)",
    )
    parser.add_argument(
        "--info",
        action="store_true",
        help="Only show video info, don't compress",
    )

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()

    check_ffmpeg()
    print_header()

    # Validate input file
    if not os.path.isfile(args.input):
        print(f"  ❌ Error: File not found: '{args.input}'")
        sys.exit(1)

    # Get input video info
    input_info = get_video_info(args.input)
    print_video_info("Input", input_info, args.input)

    # Info-only mode
    if args.info:
        return

    # Determine output path
    if args.output:
        output_path = args.output
    else:
        name, ext = os.path.splitext(args.input)
        output_path = f"{name}_compressed{ext}"

    # Warn if output already exists
    if os.path.isfile(output_path):
        print(f"  ⚠️  Output file '{output_path}' will be overwritten.")
        print()

    # Validate CRF
    if not 0 <= args.quality <= 51:
        print("  ❌ Error: Quality (CRF) must be between 0 and 51.")
        sys.exit(1)

    # Compress
    elapsed = compress_video(
        input_path=args.input,
        output_path=output_path,
        resolution=args.resolution,
        crf=args.quality,
        codec=args.codec,
        audio_bitrate=args.audio_bitrate,
        preset=args.preset,
    )

    # Get output info and show results
    output_info = get_video_info(output_path)

    print("  ✅ Compression complete!")
    print()
    print_video_info("Output", output_info, output_path)

    # Summary
    original_size = input_info["size"]
    compressed_size = output_info["size"]
    reduction = ((original_size - compressed_size) / original_size) * 100 if original_size > 0 else 0

    print("  ┌──────────────────────────────────────────┐")
    print(f"  │  📊 Results                               │")
    print("  ├──────────────────────────────────────────┤")
    print(f"  │  Before : {format_size(original_size):>12}               │")
    print(f"  │  After  : {format_size(compressed_size):>12}               │")
    print(f"  │  Saved  : {reduction:>5.1f}%                       │")
    print(f"  │  Time   : {elapsed:>5.1f}s                       │")
    print("  └──────────────────────────────────────────┘")
    print()


if __name__ == "__main__":
    main()

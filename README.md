# multimedia-mcp-server

MCP server that wraps FFmpeg, ImageMagick, and SoX for multimedia file processing

Lets LLMs cut videos, resize images, convert audio formats, and run other media operations through the Model Context Protocol

## Install

```bash
pip install multimedia-mcp-server
```

Or from source:

```bash
pip install -e .
```

## Run

```bash
python -m multimedia_mcp_server
```

## Configure in OpenCode

Add this entry to your MCP config:

```json
{
    "mcp": {
        "multimedia": {
        "type": "local",
        "command": ["python", "-m", "multimedia_mcp_server"]
        }
    }
}
```

## Tools

### FFmpeg (17 tools)

- `get_media_info` -- video/audio metadata: codec, duration, resolution, fps, bitrate, channels
- `convert_video` -- container/codec format conversion (use format="gif" for optimized GIF output)
- `compress_video` -- re-encode with CRF and preset controls
- `trim_video` -- cut segment by start time and duration
- `extract_audio` -- pull audio track to a separate file
- `resize_video` -- scale to target width and height
- `extract_frames` -- sequence of images or single frame at a given time
- `concat_videos` -- join multiple files in order
- `add_subtitle` -- burn subtitle file into video
- `speed_change` -- adjust playback rate
- `merge_audio_video` -- replace or attach audio to a video
- `add_text_overlay` -- overlay text on video
- `video_crop` -- crop a region from the video frame
- `video_rotate` -- rotate or flip video
- `adjust_volume` -- adjust audio volume (set to 0 to mute)
- `extract_subtitle` -- extract subtitle stream to SRT file
- `video_reverse` -- reverse video and audio

### ImageMagick (14 tools)

- `convert_image` -- change image format and quality
- `resize_image` -- scale to exact dimensions
- `crop_image` -- extract a rectangular region
- `rotate_image` -- rotate by degrees
- `add_watermark` -- overlay text on image
- `batch_convert` -- convert all images in a directory
- `get_image_info` -- dimensions, format, colorspace, filesize
- `negate_image` -- invert image colors (preserves alpha)
- `sharpen_image` -- sharpen with unsharp mask
- `blur_image` -- apply gaussian blur
- `adjust_image` -- adjust brightness, saturation, hue
- `threshold_image` -- convert to black and white
- `border_image` -- add a solid border
- `composite_images` -- overlay one image on another

### SoX (5 tools)

- `get_audio_info` -- duration, sample rate, channels, bit depth
- `convert_audio` -- format, sample rate, or channel count conversion
- `trim_audio` -- extract a segment by start and duration
- `apply_effect` -- named effects: fade, reverse, repeat, phaser, chorus, reverb, vol, norm
- `spectrogram_audio` -- generate spectrogram PNG image

## Windows note

ImageMagick ships both `magick` and `convert` commands. On Windows the `convert` command conflicts with the filesystem utility `convert.exe`, so the server uses `magick` explicitly. You need ImageMagick installed with the "Install legacy utilities" option or simply use `magick` on its own

Make sure FFmpeg, ImageMagick, and SoX are all on your PATH. On Windows, `where ffmpeg`, `where magick`, and `where sox` will tell you if each is available

## License

MIT License

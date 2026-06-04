<h1 align="center">multimedia-mcp-server · 多媒体 MCP 服务</h1>

<p align="center">
  <a href="README.md">English</a>
  |
  <a href="README-zh.md">简体中文</a>
</p>

通过 MCP 协议让 LLM 直接调用 FFmpeg、ImageMagick、SoX 处理媒体文件。剪视频、压图片、转音频，一句话的事

## 安装

```bash
pip install multimedia-mcp-server
```

或者从源码安装：

```bash
git clone https://github.com/sglwsjxh/multimedia-mcp-server
cd multimedia-mcp-server
pip install -e .
```

## 运行

```bash
python -m multimedia_mcp_server
```

## 在 OpenCode 中配置

在 opencode.json 的 mcp 字段添加：

```json
{
    "mcp": {
        "multimedia": {
            "enabled": true,
            "type": "local",
            "command": ["python", "-m", "multimedia_mcp_server"]
        }
    }
}
```

## 工具列表

### FFmpeg（17 个）

| 工具 | 功能 |
|------|------|
| `get_media_info` | 读取视频/音频元信息（编码、时长、分辨率、帧率、码率、声道） |
| `convert_video` | 转换容器/编码（format="gif" 自动调色板优化） |
| `compress_video` | 用 CRF + preset 控制重新编码压缩 |
| `trim_video` | 按起始时间和时长裁剪片段 |
| `extract_audio` | 提取音轨到独立文件 |
| `resize_video` | 缩放到目标宽高 |
| `extract_frames` | 按帧率抽帧或按时间点截取单帧 |
| `concat_videos` | 按顺序拼接多个视频文件 |
| `add_subtitle` | 将字幕文件烧录到视频中 |
| `speed_change` | 调整播放速度 |
| `merge_audio_video` | 替换或合并音视频 |
| `add_text_overlay` | 视频加文字叠加 |
| `video_crop` | 裁切画面区域 |
| `video_rotate` | 旋转或翻转 |
| `adjust_volume` | 调整音量（设为 0 可静音） |
| `extract_subtitle` | 提取字幕流为 SRT |
| `video_reverse` | 倒放 |

### ImageMagick（14 个）

| 工具 | 功能 |
|------|------|
| `convert_image` | 转换图片格式和质量 |
| `resize_image` | 缩放到精确尺寸 |
| `crop_image` | 裁剪矩形区域 |
| `rotate_image` | 按角度旋转 |
| `add_watermark` | 叠加文字水印 |
| `batch_convert` | 批量转换目录内所有图片 |
| `get_image_info` | 读取尺寸、格式、色彩空间、文件大小 |
| `negate_image` | 反色（保留透明通道） |
| `sharpen_image` | 锐化 |
| `blur_image` | 高斯模糊 |
| `adjust_image` | 调整亮度/饱和度/色相 |
| `threshold_image` | 二值化 |
| `border_image` | 加边框 |
| `composite_images` | 两张图合成叠加 |

### SoX（5 个）

| 工具 | 功能 |
|------|------|
| `get_audio_info` | 读取时长、采样率、声道数、位深 |
| `convert_audio` | 转换格式、采样率、声道数 |
| `trim_audio` | 按起始时间和时长截取片段 |
| `apply_effect` | 应用音频效果：fade / reverse / repeat / phaser / chorus / reverb / vol / norm |
| `spectrogram_audio` | 生成频谱图 PNG |

## Windows 注意事项

ImageMagick 同时提供了 `magick` 和 `convert` 两个命令。Windows 自带的 `convert.exe` 是文件系统转换工具，会与 ImageMagick 冲突，因此服务端统一使用 `magick`

确保 FFmpeg、ImageMagick、SoX 都在 PATH 中。在命令行用 `where ffmpeg`、`where magick`、`where sox` 检查各工具是否可用
## 许可证

MIT License

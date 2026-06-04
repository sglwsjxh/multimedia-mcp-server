from mcp.server.fastmcp import FastMCP

from multimedia_mcp_server.tools import ffmpeg_tools, magick_tools, sox_tools

mcp = FastMCP("multimedia-mcp-server")

ffmpeg_tools.register(mcp)
magick_tools.register(mcp)
sox_tools.register(mcp)


def main() -> None:
    mcp.run(transport="stdio")

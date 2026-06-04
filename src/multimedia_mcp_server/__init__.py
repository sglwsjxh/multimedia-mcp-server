__version__ = "1.0.0"


def main() -> None:
    from multimedia_mcp_server.server import main as server_main

    server_main()

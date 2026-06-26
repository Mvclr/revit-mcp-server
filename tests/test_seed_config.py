import configparser
from pathlib import Path


def test_seed_config_forces_routes_to_loopback():
    seed_path = (
        Path(__file__).resolve().parents[1]
        / "packaging"
        / "seed"
        / "pyRevit_config.ini"
    )
    parser = configparser.ConfigParser()
    parser.read(seed_path)

    server_host = parser.get("routes", "server_host").strip('"')
    server_port = parser.getint("routes", "server_port")

    assert server_host == "127.0.0.1"
    assert server_port == 48884

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.carla_sim.connection import connect
from src.config_loader import load_config


def main() -> None:
    config = load_config(); client = connect(config); world = client.get_world()
    print("server_version:", client.get_server_version()); print("client_version:", client.get_client_version()); print("town:", world.get_map().name); print("spawn_points:", len(world.get_map().get_spawn_points()))


if __name__ == "__main__":
    main()

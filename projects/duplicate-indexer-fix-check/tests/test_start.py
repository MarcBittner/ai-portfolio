"""The start script follows Compose's naming rule."""

from dupfix import compose, host, world


def start_twice(tmp_path, text):
    server = tmp_path / "server"
    (server).mkdir()
    folder = world.write(server / "indexer", text)
    started = []

    def spawn(command):
        started.append(compose.spawn_detached(command))
        return started[-1]

    try:
        compose.up(server, folder, spawn=spawn)
        folder = folder.rename(server / "Chain.Indexer")
        compose.up(server, folder, spawn=spawn)
        return [p["project"] for p in host.programs(server)]
    finally:
        for process in started:
            process.kill()
            process.wait()


def test_a_renamed_folder_starts_a_second_project(tmp_path):
    assert start_twice(tmp_path, world.compose_file()) == ["indexer", "chainindexer"]


def test_a_fixed_name_in_the_file_keeps_it_one(tmp_path):
    assert start_twice(tmp_path, world.compose_file(name="indexer")) == ["indexer"]

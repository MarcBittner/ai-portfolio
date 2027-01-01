from retrystorm.cli import main
from retrystorm.manifests import sample


def test_exit_code_stops_a_pipeline(tmp_path, capsys):
    f = tmp_path / "all.yaml"
    f.write_text(sample())
    assert main([str(f), "--rate", "280", "--service-ms", "80"]) == 1
    assert "does not come back" in capsys.readouterr().out
    assert main([str(f), "--rate", "10", "--service-ms", "80"]) == 0
    f.write_text("a: [")
    assert main([str(f), "--rate", "280", "--service-ms", "80"]) == 2

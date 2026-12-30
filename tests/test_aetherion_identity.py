from aetherion import __version__
from aetherion.cli import main


def test_aetherion_public_package_version():
    assert __version__ == "0.2.0"


def test_aetherion_cli_is_legacy_cli_bridge():
    from mingforge.cli import main as legacy_main
    assert main is legacy_main

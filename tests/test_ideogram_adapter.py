from pathlib import Path
import pytest

from mingforge.ideogram_adapter import IdeogramCLI, IdeogramExecutionError, WEIGHT_REPOS


def _repo(tmp_path, script):
    repo = tmp_path / "ideogram4.6"
    repo.mkdir()
    (repo / "run_inference.py").write_text(script, encoding="utf-8")
    return repo


def test_ideogram_requires_explicit_license_acknowledgment(tmp_path):
    runner = IdeogramCLI(_repo(tmp_path, ""))
    with pytest.raises(PermissionError, match="license acknowledgment"):
        runner.generate("a landscape", tmp_path / "out.png")


def test_ideogram_invokes_official_cli_and_collects_output(tmp_path):
    repo = _repo(
        tmp_path,
        "import argparse\nfrom pathlib import Path\n"
        "from PIL import Image\n"
        "p=argparse.ArgumentParser()\n"
        "p.add_argument('--prompt', required=True); p.add_argument('--output', required=True)\n"
        "p.add_argument('--seed'); p.add_argument('--weights-repo'); p.add_argument('--width', type=int)\n"
        "p.add_argument('--height', type=int); p.add_argument('--no-magic-prompt', action='store_true')\n"
        "a=p.parse_args(); Image.new('RGB',(a.width,a.height)).save(a.output)\n",
    )
    runner = IdeogramCLI(repo)
    result = runner.generate(
        "quiet alpine lake", tmp_path / "out.png", width=512, height=512,
        precision="fp8", accept_license=True,
    )
    assert result.output.is_file()
    assert WEIGHT_REPOS["fp8"] in result.command
    assert "--no-magic-prompt" in result.command


def test_ideogram_reference_edit_uses_reference_flag(tmp_path):
    repo = _repo(
        tmp_path,
        "import argparse\nfrom pathlib import Path\n"
        "p=argparse.ArgumentParser()\n"
        "p.add_argument('--prompt', required=True); p.add_argument('--output', required=True)\n"
        "p.add_argument('--seed'); p.add_argument('--weights-repo'); p.add_argument('--reference-image', action='append')\n"
        "p.add_argument('--no-magic-prompt', action='store_true')\n"
        "a=p.parse_args(); Path(a.output).write_bytes(b'image')\n",
    )
    reference = tmp_path / "reference.png"
    reference.write_bytes(b"reference")
    result = IdeogramCLI(repo).generate(
        "make the sky warmer", tmp_path / "edited.png",
        reference_images=[reference], accept_license=True,
    )
    assert "--reference-image" in result.command
    assert "--width" not in result.command


def test_ideogram_rejects_invalid_dimensions_and_existing_output(tmp_path):
    runner = IdeogramCLI(_repo(tmp_path, ""))
    with pytest.raises(ValueError, match="multiples of 16"):
        runner.generate("test", tmp_path / "x.png", width=500, height=512, accept_license=True)
    existing = tmp_path / "existing.png"
    existing.write_bytes(b"keep")
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        runner.generate("test", existing, accept_license=True)


def test_ideogram_requires_reference_file(tmp_path):
    runner = IdeogramCLI(_repo(tmp_path, ""))
    with pytest.raises(FileNotFoundError, match="Reference image"):
        runner.generate("edit", tmp_path / "x.png", reference_images=[tmp_path / "missing.png"], accept_license=True)

def test_ideogram_uses_aetherion_model_cache(tmp_path):
    from mingforge.model_catalog import DEFAULT_CACHE

    repo = _repo(
        tmp_path,
        "import argparse, os\nfrom pathlib import Path\n"
        "p=argparse.ArgumentParser()\n"
        "p.add_argument('--prompt', required=True); p.add_argument('--output', required=True)\n"
        "p.add_argument('--seed'); p.add_argument('--weights-repo'); p.add_argument('--width', type=int)\n"
        "p.add_argument('--height', type=int); p.add_argument('--no-magic-prompt', action='store_true')\n"
        "a=p.parse_args(); Path(a.output).write_text(os.environ['HF_HUB_CACHE'])\n",
    )
    output = tmp_path / "cache-path.txt"
    IdeogramCLI(repo).generate("test", output, width=512, height=512, accept_license=True)
    assert output.read_text() == str(DEFAULT_CACHE)

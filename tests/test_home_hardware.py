import mingforge.hardware as hardware
from mingforge.ming_adapter import MingCLI
import pytest


def test_hardware_report_does_not_require_torch(monkeypatch):
    monkeypatch.setattr(hardware, "_torch_report", lambda: {
        "torch_available": False, "torch_version": None, "cuda_available": False,
        "cuda_runtime_version": None, "cuda_devices": [], "mps_available": False,
        "mps_built": False, "torch_error": "ModuleNotFoundError",
    })
    report = hardware.hardware_report()
    assert report["inference_verified"] is False
    assert report["recommended_profile"] == "cpu-only-or-no-accelerator-detected"
    assert "cpu_instruction_sets" in report
    assert "available_ram_bytes" in report


def test_hardware_report_distinguishes_cuda_detection_from_inference(monkeypatch):
    monkeypatch.setattr(hardware, "_torch_report", lambda: {
        "torch_available": True, "torch_version": "test", "cuda_available": True,
        "cuda_runtime_version": "test", "cuda_devices": [{
            "index": 0, "name": "test GPU", "total_vram_bytes": 8 * 1024**3,
            "compute_capability": [8, 6],
        }], "mps_available": False, "mps_built": False, "torch_error": None,
    })
    report = hardware.hardware_report()
    assert report["recommended_profile"] == "cuda-below-upstream-validated-class"
    assert report["inference_verified"] is False


def test_hardware_report_detects_mps_without_claiming_ming_support(monkeypatch):
    monkeypatch.setattr(hardware, "_torch_report", lambda: {
        "torch_available": True, "torch_version": "test", "cuda_available": False,
        "cuda_runtime_version": None, "cuda_devices": [], "mps_available": True,
        "mps_built": True, "torch_error": None,
    })
    report = hardware.hardware_report()
    assert report["recommended_profile"] == "apple-mps-detected"
    assert "NOT VERIFIED" in report["guidance"]


def test_ming_adapter_forwards_device_placement_and_precision(tmp_path):
    repo = tmp_path / "Ming-Image"
    repo.mkdir()
    (repo / "infer.py").write_text(
        "import argparse\nfrom pathlib import Path\n"
        "p=argparse.ArgumentParser()\n"
        "p.add_argument('--model',required=True); p.add_argument('--task',required=True)\n"
        "p.add_argument('--prompt'); p.add_argument('--input-image'); p.add_argument('--num-layers',type=int,default=1)\n"
        "p.add_argument('--output-dir',required=True); p.add_argument('--width',type=int); p.add_argument('--height',type=int)\n"
        "p.add_argument('--steps',type=int); p.add_argument('--cfg',type=float); p.add_argument('--seed',type=int)\n"
        "p.add_argument('--attn-implementation'); p.add_argument('--resolution',type=int); p.add_argument('--revision')\n"
        "p.add_argument('--local-files-only',action='store_true'); p.add_argument('--device'); "
        "p.add_argument('--device-map'); p.add_argument('--num-gpus',type=int); p.add_argument('--dtype')\n"
        "a=p.parse_args(); out=Path(a.output_dir); out.mkdir(parents=True,exist_ok=True)\n"
        "from PIL import Image\nImage.new('RGBA',(a.width or 32,a.height or 32)).save(out/'result.png')\n"
    )
    result = MingCLI(repo, expected_upstream_commit=None).generate("test", tmp_path / "out", width=64, height=64,
                                    device="cpu", device_map="none", dtype="float32")
    assert result.command[result.command.index("--device") + 1] == "cpu"
    assert result.command[result.command.index("--device-map") + 1] == "none"
    assert result.command[result.command.index("--dtype") + 1] == "float32"


@pytest.mark.parametrize("kwargs", [
    {"device": "bogus"}, {"device_map": "invalid"}, {"num_gpus": 0}, {"dtype": "int8"},
])
def test_ming_adapter_rejects_unsupported_controls(tmp_path, kwargs):
    repo = tmp_path / "Ming-Image"
    repo.mkdir()
    (repo / "infer.py").write_text("raise SystemExit(0)\n")
    runner = MingCLI(repo, expected_upstream_commit=None)
    with pytest.raises(ValueError):
        runner.generate("x", tmp_path / "out", width=64, height=64, **kwargs)

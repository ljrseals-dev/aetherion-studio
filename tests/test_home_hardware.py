import json
import subprocess
from pathlib import Path

from mingforge.hardware import hardware_report
from mingforge.ming_adapter import MingCLI


def test_hardware_report_is_available_without_torch(monkeypatch):
    import mingforge.hardware as hardware
    monkeypatch.setattr(hardware, "_torch_devices", lambda: {
        "torch_available": False, "cuda_available": False,
        "cuda_devices": [], "mps_available": False,
    })
    report = hardware.hardware_report()
    assert report["recommended_profile"] == "cpu-only-or-non-cuda"
    assert "--device cpu" in report["cpu_experimental_command"]
    assert "unvalidated" in report["guidance"]


def test_hardware_report_identifies_validated_cuda_class(monkeypatch):
    import mingforge.hardware as hardware
    monkeypatch.setattr(hardware, "_torch_devices", lambda: {
        "torch_available": True, "cuda_available": True,
        "cuda_devices": [{"index": 0, "name": "test", "total_vram_bytes": 80 * 1024**3,
                          "compute_capability": [9, 0]}],
        "mps_available": False,
    })
    assert hardware.hardware_report()["recommended_profile"] == "ming-bf16-validated-hardware-class"


def test_hardware_report_does_not_claim_small_gpu_is_supported(monkeypatch):
    import mingforge.hardware as hardware
    monkeypatch.setattr(hardware, "_torch_devices", lambda: {
        "torch_available": True, "cuda_available": True,
        "cuda_devices": [{"index": 0, "name": "small", "total_vram_bytes": 8 * 1024**3,
                          "compute_capability": [8, 6]}],
        "mps_available": False,
    })
    report = hardware.hardware_report()
    assert report["recommended_profile"] == "cuda-below-upstream-validated-class"
    assert "not a guarantee" in report["guidance"]


def test_ming_adapter_forwards_device_and_memory_options(tmp_path, monkeypatch):
    repo = tmp_path / "Ming-Image"
    repo.mkdir()
    infer = repo / "infer.py"
    infer.write_text(
        "import argparse\\nfrom pathlib import Path\\n"
        "p=argparse.ArgumentParser()\\n"
        "p.add_argument('--model',required=True); p.add_argument('--task',required=True)\\n"
        "p.add_argument('--prompt'); p.add_argument('--input-image'); p.add_argument('--num-layers',type=int,default=1)\\n"
        "p.add_argument('--output-dir',required=True); p.add_argument('--width',type=int); p.add_argument('--height',type=int)\\n"
        "p.add_argument('--steps',type=int); p.add_argument('--cfg',type=float); p.add_argument('--seed',type=int)\\n"
        "p.add_argument('--attn-implementation'); p.add_argument('--resolution',type=int); p.add_argument('--revision')\\n"
        "p.add_argument('--local-files-only',action='store_true'); p.add_argument('--device'); "
        "p.add_argument('--device-map'); p.add_argument('--num-gpus',type=int); p.add_argument('--dtype')\\n"
        "a=p.parse_args(); out=Path(a.output_dir); out.mkdir(parents=True,exist_ok=True)\\n"
        "from PIL import Image\\nImage.new('RGBA',(a.width or 32,a.height or 32)).save(out/'result.png')\\n"
    )
    result = MingCLI(repo).generate(
        "test", tmp_path / "out", width=64, height=64,
        device="cpu", device_map="none", dtype="float32",
    )
    assert result.command[result.command.index("--device") + 1] == "cpu"
    assert result.command[result.command.index("--device-map") + 1] == "none"
    assert result.command[result.command.index("--dtype") + 1] == "float32"


def test_ming_adapter_rejects_invalid_device_map_and_dtype(tmp_path):
    repo = tmp_path / "Ming-Image"
    repo.mkdir()
    (repo / "infer.py").write_text("raise SystemExit(0)")
    runner = MingCLI(repo)
    import pytest
    with pytest.raises(ValueError, match="device_map"):
        runner.generate("x", tmp_path / "out", width=64, height=64, device_map="bogus")
    with pytest.raises(ValueError, match="dtype"):
        runner.generate("x", tmp_path / "out2", width=64, height=64, dtype="int8")

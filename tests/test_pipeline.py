from pathlib import Path
import json
import pytest
from PIL import Image
from mingforge.offline_llm import SimulatedOfflineLLM
from mingforge.schemas import PipelineWeights
from mingforge.renderer import render
from mingforge.optimizer import search
from mingforge.ming_adapter import MingCLI, MingExecutionError
from mingforge.layer_package import package_layer_outputs

def test_offline_llm_is_explicit_simulation():
    spec, trace = SimulatedOfflineLLM().generate_design("robot in a city")
    assert spec.depth_layers == 6
    assert trace["provider"] == "simulated-offline-llm"
    assert "SIMULATION ONLY" in trace["warning"]

def test_renderer_and_metrics():
    from mingforge.metrics import image_metrics
    spec, _ = SimulatedOfflineLLM().generate_design("forest observatory")
    im = render(spec, PipelineWeights(), (128,128))
    assert im.size == (128,128)
    assert 0 <= image_metrics(im)["contrast"] <= 1

def test_search_is_deterministic():
    spec, _ = SimulatedOfflineLLM().generate_design("robot")
    assert search(spec, 4) == search(spec, 4)

def test_weights_validate():
    with pytest.raises(ValueError):
        PipelineWeights(grain=1.2).validate()

def test_layer_package_creates_real_rgba_files(tmp_path):
    source=tmp_path/"model-layer.png"
    im=Image.new("RGBA",(64,48),(255,0,0,128)); im.save(source)
    result=package_layer_outputs([source],tmp_path/"out")
    assert result["layer_count"] == 1
    assert (tmp_path/"out/layer_01.png").is_file()
    assert (tmp_path/"out/contact_sheet.jpg").is_file()
    assert json.loads((tmp_path/"out/layers.json").read_text())["layers"][0]["has_transparency"]

def test_ming_cli_invokes_official_infer_and_collects_outputs(tmp_path):
    repo=tmp_path/"Ming-Image"; repo.mkdir()
    (repo/"infer.py").write_text(
        "import argparse\nfrom pathlib import Path\n"
        "p=argparse.ArgumentParser()\n"
        "p.add_argument('--model',required=True); p.add_argument('--task',required=True)\n"
        "p.add_argument('--prompt'); p.add_argument('--input-image'); p.add_argument('--num-layers',type=int,default=1)\n"
        "p.add_argument('--output-dir',required=True); p.add_argument('--width',type=int); p.add_argument('--height',type=int)\n"
        "p.add_argument('--steps',type=int); p.add_argument('--cfg',type=float); p.add_argument('--seed',type=int)\n"
        "p.add_argument('--attn-implementation'); p.add_argument('--resolution',type=int); p.add_argument('--revision')\n"
        "p.add_argument('--local-files-only',action='store_true')\n"
        "p.add_argument('--device'); p.add_argument('--device-map'); p.add_argument('--num-gpus',type=int); p.add_argument('--dtype')\n"
        "a=p.parse_args(); out=Path(a.output_dir); out.mkdir(parents=True,exist_ok=True)\n"
        "from PIL import Image\nImage.new('RGBA',(a.width or 32,a.height or 32),(0,0,0,255)).save(out/'result.png')\n"
    )
    runner=MingCLI(repo, expected_upstream_commit=None)
    result=runner.generate("test prompt",tmp_path/"generated",width=64,height=64)
    assert result.task == "text-to-image"
    assert len(result.files)==1 and result.files[0].name=="result.png"
    assert "cuda:0" == result.command[result.command.index("--device") + 1]
    assert "balanced" == result.command[result.command.index("--device-map") + 1]
    assert "1" == result.command[result.command.index("--num-gpus") + 1]
    assert "bfloat16" == result.command[result.command.index("--dtype") + 1]
    assert "--seed" in result.command
    assert result.evidence_path.is_file()
    evidence=json.loads(result.evidence_path.read_text())
    assert evidence["status"] == "inference_process_succeeded_outputs_validated"
    assert evidence["outputs"][0]["width"] == 64
    assert len(evidence["outputs"][0]["sha256"]) == 64

def test_missing_ming_repository_fails_explicitly(tmp_path):
    with pytest.raises(FileNotFoundError,match="Ming inference repository"):
        MingCLI(tmp_path/"not-ming")


def test_ming_layer_decompose_invokes_real_task_and_packages_outputs(tmp_path):
    repo=tmp_path/"Ming-Image"; repo.mkdir()
    (repo/"infer.py").write_text(
        "import argparse\nfrom pathlib import Path\n"
        "p=argparse.ArgumentParser()\n"
        "p.add_argument('--model',required=True); p.add_argument('--task',required=True)\n"
        "p.add_argument('--prompt'); p.add_argument('--input-image'); p.add_argument('--num-layers',type=int,default=1)\n"
        "p.add_argument('--output-dir',required=True); p.add_argument('--resolution',type=int)\n"
        "p.add_argument('--steps',type=int); p.add_argument('--cfg',type=float); p.add_argument('--seed',type=int)\n"
        "p.add_argument('--attn-implementation'); p.add_argument('--revision'); p.add_argument('--local-files-only',action='store_true')\n"
        "p.add_argument('--device'); p.add_argument('--device-map'); p.add_argument('--num-gpus',type=int); p.add_argument('--dtype')\n"
        "a=p.parse_args(); out=Path(a.output_dir); out.mkdir(parents=True,exist_ok=True)\n"
        "from PIL import Image\n"
        "Image.new('RGBA',(40,30),(255,0,0,128)).save(out/'layer_01.png')\n"
        "Image.new('RGBA',(40,30),(0,0,255,255)).save(out/'layer_02.png')\n"
    )
    source=tmp_path/"source.png"; Image.new("RGB",(40,30),"white").save(source)
    runner=MingCLI(repo, expected_upstream_commit=None)
    result=runner.decompose(source,tmp_path/"layers",num_layers=2)
    assert result.task=="layer-decompose"
    assert result.evidence_path.is_file()
    assert len(json.loads(result.evidence_path.read_text())["outputs"]) == 2
    assert "--task" in result.command and "layer-decompose" in result.command
    assert "cuda:0" == result.command[result.command.index("--device") + 1]
    assert "balanced" == result.command[result.command.index("--device-map") + 1]
    assert "1" == result.command[result.command.index("--num-gpus") + 1]
    assert "bfloat16" == result.command[result.command.index("--dtype") + 1]
    manifest=package_layer_outputs(result.files,tmp_path/"layers"/"packaged")
    assert manifest["layer_count"]==2
    assert (tmp_path/"layers"/"packaged"/"layer_02.png").is_file()


def test_ming_cli_rejects_invalid_png_output(tmp_path):
    repo=tmp_path/"Ming-Image"; repo.mkdir()
    (repo/"infer.py").write_text(
        "import argparse\nfrom pathlib import Path\n"
        "p=argparse.ArgumentParser()\n"
        "p.add_argument('--model'); p.add_argument('--task'); p.add_argument('--prompt')\n"
        "p.add_argument('--output-dir'); p.add_argument('--width',type=int); p.add_argument('--height',type=int)\n"
        "p.add_argument('--steps'); p.add_argument('--cfg'); p.add_argument('--seed')\n"
        "p.add_argument('--attn-implementation'); p.add_argument('--device'); p.add_argument('--device-map')\n"
        "p.add_argument('--num-gpus'); p.add_argument('--dtype')\n"
        "a=p.parse_args(); out=Path(a.output_dir); out.mkdir(parents=True,exist_ok=True)\n"
        "(out/'not-an-image.png').write_text('not a png')\n"
    )
    with pytest.raises(MingExecutionError, match="unreadable PNG"):
        MingCLI(repo, expected_upstream_commit=None).generate(
            "test", tmp_path/"invalid", width=64, height=64
        )


def test_production_ming_requires_immutable_checkpoint_revision(tmp_path):
    repo=tmp_path/"Ming-Image"; repo.mkdir()
    (repo/"infer.py").write_text("raise SystemExit(0)\\n")
    runner=MingCLI(repo)
    with pytest.raises(ValueError, match="immutable 40-character model commit revision"):
        runner.generate("test",tmp_path/"out",width=64,height=64)
    with pytest.raises(ValueError, match="immutable 40-character model commit revision"):
        runner.generate("test",tmp_path/"out",width=64,height=64,revision="main")

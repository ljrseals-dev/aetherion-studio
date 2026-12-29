from __future__ import annotations
import argparse, json
from hashlib import sha256
from pathlib import Path
from .offline_llm import SimulatedOfflineLLM
from .schemas import PipelineWeights
from .renderer import render
from .optimizer import search
from .ming_adapter import MingCLI, TEXT_MODEL, LAYER_MODEL
from .checkpoint_integrity import build_checkpoint_manifest, verify_checkpoint_manifest
from .ideogram_adapter import IdeogramCLI
from .typography import LAYOUTS, typeset
from .layer_package import package_layer_outputs
from .llama_wrapper import LlamaDesignClient, LlamaConfig
from .studio import init_project, save_brief, save_plan
from .presets import PRESETS, get_preset
from .image_ops import refine_mask, apply_mask
from .export import export_openraster
from .model_catalog import DEFAULT_CACHE, fetch_model, list_models, search_updated_models
from .model_install import install_direct3d_v3, DIRECT3D_V3_PROFILES
from .download_jobs import start_download, list_download_jobs, get_download_job, control_download
from .capabilities import list_capabilities, assess_hardware
from .hardware import hardware_report
from .distillation import evaluate_lora, filter_trajectories, train_lora

def main():
    p=argparse.ArgumentParser(prog="mingforge",description="Aetherion visual design studio, Ming inference and local model training")
    sub=p.add_subparsers(dest="cmd",required=True)
    g=sub.add_parser("demo",help="Run the deterministic procedural demonstration; no neural model is loaded")
    g.add_argument("--prompt",default="A luminous robot in a misty futuristic city"); g.add_argument("--out",default="artifacts/demo.png")
    o=sub.add_parser("optimize",help="Search renderer pipeline controls on the synthetic diagnostic objective")
    o.add_argument("--prompt",default="A luminous robot in a misty futuristic city"); o.add_argument("--trials",type=int,default=24); o.add_argument("--out",default="artifacts/search.json")
    mg=sub.add_parser("generate",help="Run actual Ming-Image text-to-image inference")
    mg.add_argument("--ming-repo",required=False); mg.add_argument("--model",default=TEXT_MODEL)
    mg.add_argument("--prompt",required=True); mg.add_argument("--width",type=int,default=1024); mg.add_argument("--height",type=int,default=1024)
    mg.add_argument("--steps",type=int,default=12); mg.add_argument("--cfg",type=float,default=1.0); mg.add_argument("--seed",type=int,default=42)
    mg.add_argument("--attention",choices=("eager","flash_attention_2","sdpa"),default="eager")
    mg.add_argument("--revision",required=True,help="Immutable 40-character Hugging Face model commit SHA")
    mg.add_argument("--checkpoint-dir",required=True,help="Materialized local checkpoint directory whose bytes are verified before loading")
    mg.add_argument("--checkpoint-manifest",required=True); mg.add_argument("--checkpoint-manifest-sha256",required=True)
    mg.add_argument("--accepted-license",action="append",required=True,help="Explicit deployment license allowlist; repeat for multiple identifiers")
    mg.add_argument("--offline",action="store_true"); mg.add_argument("--out",default="artifacts/ming-generation")
    mg.add_argument("--device",default="cuda:0",help="Ming inference device: cpu, cuda, cuda:N, or mps")
    mg.add_argument("--device-map",choices=("balanced","none","auto"),default="balanced",help="auto applies to the language model only; image modules remain on --device")
    mg.add_argument("--num-gpus",type=int,default=1); mg.add_argument("--dtype",choices=("bfloat16","float16","float32"),default="bfloat16")
    ig=sub.add_parser("ideogram-generate",help="Generate or edit with the optional Ideogram 4.6 Dev backend")
    ig.add_argument("--ideogram-repo",required=True,help="Trusted checkout of ideogram-oss/ideogram4.6")
    ig.add_argument("--prompt",required=True); ig.add_argument("--out",default="artifacts/ideogram-generation.png")
    ig.add_argument("--width",type=int,default=1024); ig.add_argument("--height",type=int,default=1024)
    ig.add_argument("--seed",type=int,default=0); ig.add_argument("--precision",choices=("bf16","fp8","nf4"),default="bf16")
    ig.add_argument("--reference-image",action="append",dest="reference_images",help="Reference image for editing; repeatable")
    ig.add_argument("--device",help="Torch device, e.g. cuda, mps or cpu")
    ig.add_argument("--offline",action="store_true"); ig.add_argument("--magic-prompt",action="store_true")
    ig.add_argument("--accept-license",action="store_true",help="Confirm review of the Ideogram 4.6 Non-Commercial model agreement")
    md=sub.add_parser("decompose",help="Run actual Ming-Image-0.2-Design-Layer inference on an input image")
    md.add_argument("--ming-repo",required=False); md.add_argument("--model",default=LAYER_MODEL)
    md.add_argument("--input-image",required=True); md.add_argument("--prompt"); md.add_argument("--num-layers",type=int)
    md.add_argument("--resolution",type=int,choices=(512,1024),default=512); md.add_argument("--steps",type=int,default=12); md.add_argument("--cfg",type=float,default=2.0)
    md.add_argument("--attention",choices=("eager","flash_attention_2","sdpa"),default="eager")
    md.add_argument("--revision",required=True,help="Immutable 40-character Hugging Face model commit SHA")
    md.add_argument("--checkpoint-dir",required=True,help="Materialized local checkpoint directory whose bytes are verified before loading")
    md.add_argument("--checkpoint-manifest",required=True); md.add_argument("--checkpoint-manifest-sha256",required=True)
    md.add_argument("--accepted-license",action="append",required=True,help="Explicit deployment license allowlist; repeat for multiple identifiers")
    md.add_argument("--offline",action="store_true"); md.add_argument("--out",default="artifacts/ming-layers")
    md.add_argument("--device",default="cuda:0",help="Ming inference device: cpu, cuda, cuda:N, or mps")
    md.add_argument("--device-map",choices=("balanced","none","auto"),default="balanced",help="auto applies to the language model only; image modules remain on --device")
    md.add_argument("--num-gpus",type=int,default=1); md.add_argument("--dtype",choices=("bfloat16","float16","float32"),default="bfloat16")
    cm=sub.add_parser("checkpoint-manifest",help="Measure local checkpoint files and write an operator-approved integrity manifest")
    cm.add_argument("--checkpoint-dir",required=True); cm.add_argument("--model-id",required=True)
    cm.add_argument("--revision",required=True); cm.add_argument("--variant",required=True)
    cm.add_argument("--task",required=True,choices=("text-to-image","layer-decompose"))
    cm.add_argument("--license-id",required=True); cm.add_argument("--license-source-url",required=True)
    cm.add_argument("--approved-by",required=True); cm.add_argument("--approved-at",required=True)
    cm.add_argument("--created-at",required=True); cm.add_argument("--out",required=True)
    cm.add_argument("--approve-license",action="store_true",required=True,help="Explicitly attest that the referenced license was reviewed and approved")
    cv=sub.add_parser("checkpoint-verify",help="Verify a checkpoint manifest, pinned manifest digest, license policy and exact file inventory")
    cv.add_argument("--checkpoint-dir",required=True); cv.add_argument("--manifest",required=True)
    cv.add_argument("--manifest-sha256",required=True); cv.add_argument("--model-id",required=True)
    cv.add_argument("--revision",required=True); cv.add_argument("--task",required=True,choices=("text-to-image","layer-decompose"))
    cv.add_argument("--accepted-license",action="append",required=True)
    si=sub.add_parser("studio-init",help="Create a structured visual-design project workspace")
    si.add_argument("--project",required=True); si.add_argument("--title",required=True)
    sp=sub.add_parser("studio-plan",help="Ask the configured local Llama model for a structured visual production plan")
    sp.add_argument("--project",required=True); sp.add_argument("--brief",required=True)
    sp.add_argument("--aspect-ratio",default="16:9"); sp.add_argument("--output-target",default="high-quality visual design"); sp.add_argument("--llama-config",default="configs/llama32-1b-local.json")
    sub.add_parser("hardware",help="Report CPU, RAM, CUDA, VRAM, Apple Silicon and MPS detection (not inference validation)")
    sub.add_parser("presets",help="List built-in visual direction presets")
    mr=sub.add_parser("mask-refine",help="Create a derived mask with optional threshold, feather and inversion")
    mr.add_argument("--input",required=True); mr.add_argument("--out",required=True); mr.add_argument("--threshold",type=int); mr.add_argument("--feather",type=float,default=0.0); mr.add_argument("--invert",action="store_true")
    ma=sub.add_parser("mask-apply",help="Apply a same-size grayscale mask to an image alpha channel")
    ma.add_argument("--input",required=True); ma.add_argument("--mask",required=True); ma.add_argument("--out",required=True)
    ty=sub.add_parser("typeset",help="Overlay three-level typography on a photo")
    ty.add_argument("--photo",required=True); ty.add_argument("--spec",required=True); ty.add_argument("--out",required=True)
    ty.add_argument("--layout",choices=sorted(LAYOUTS),default="spiral"); ty.add_argument("--mask")
    eo=sub.add_parser("export-ora",help="Package editable RGBA layers into an OpenRaster project")
    eo.add_argument("--layer",action="append",required=True,help="Layer in bottom-to-top order as NAME=PATH")
    eo.add_argument("--out",required=True)
    cp=sub.add_parser("capabilities",help="Show model/task/runtime capabilities and conservative hardware tiers")
    cp.add_argument("--vram-gb",type=float,help="Available GPU VRAM in GiB; omitted means unknown")
    distill=sub.add_parser("distill",help="Filter teacher trajectories and train a small student with LoRA SFT")
    distill_sub=distill.add_subparsers(dest="distill_cmd",required=True)
    df=distill_sub.add_parser("filter",help="Keep only teacher examples passing deterministic verifiers")
    df.add_argument("--input",required=True); df.add_argument("--output",required=True); df.add_argument("--report",default="artifacts/distillation/filter-report.json")
    dt=distill_sub.add_parser("train-lora",help="Train LoRA adapters on a local causal-LM student checkpoint")
    dt.add_argument("--base-model",required=True); dt.add_argument("--dataset",required=True); dt.add_argument("--output",required=True)
    dt.add_argument("--rank",type=int,default=8); dt.add_argument("--alpha",type=int,default=16); dt.add_argument("--dropout",type=float,default=0.05)
    dt.add_argument("--epochs",type=float,default=1.0); dt.add_argument("--learning-rate",type=float,default=2e-4)
    dt.add_argument("--max-length",type=int,default=1024); dt.add_argument("--batch-size",type=int,default=1)
    dt.add_argument("--eval-fraction",type=float,default=0.1); dt.add_argument("--seed",type=int,default=42)
    dt.add_argument("--target-modules",default="q_proj,v_proj",help="Comma-separated module names; verify these exist in the student architecture")
    de=distill_sub.add_parser("evaluate-lora",help="Generate and verify held-out answers from a trained LoRA adapter")
    de.add_argument("--base-model",required=True); de.add_argument("--adapter",required=True)
    de.add_argument("--dataset",required=True); de.add_argument("--out",default="artifacts/distillation/held-out-evaluation.json")
    de.add_argument("--eval-fraction",type=float,default=0.1); de.add_argument("--seed",type=int,default=42)
    de.add_argument("--max-new-tokens",type=int,default=256); de.add_argument("--max-examples",type=int)
    models=sub.add_parser("models",help="List, fetch and discover Aetherion model weights")
    model_sub=models.add_subparsers(dest="models_cmd",required=True)
    model_sub.add_parser("list",help="List registered models and license notes")
    mi=model_sub.add_parser("install",help="Install curated model weights into a supported runtime directory")
    mi.add_argument("model_id",choices=("direct3d-v3",))
    mi.add_argument("--comfyui-dir",required=True,help="Path to the ComfyUI checkout")
    mi.add_argument("--profile",choices=tuple(DIRECT3D_V3_PROFILES),default="int8-1536")
    mi.add_argument("--revision",help="Optional Hub revision; resolved to an immutable commit SHA")
    mi.add_argument("--accept-dinov3-license",action="store_true",help="Confirm review of Meta's separate DINOv3 license")
    mi.add_argument("--overwrite",action="store_true",help="Replace different files already present at the destination")
    mf=model_sub.add_parser("fetch",help="Fetch a registered model snapshot from Hugging Face")
    mf.add_argument("model_id",help="Stable catalog ID; see models list")
    mf.add_argument("--revision",help="Optional branch, tag or commit; defaults to current Hub commit and pins that SHA")
    mf.add_argument("--cache-dir",default=str(DEFAULT_CACHE))
    mf.add_argument("--include",action="append",dest="allow_patterns",help="Restrict downloaded paths; repeatable")
    mf.add_argument("--exclude",action="append",dest="ignore_patterns",help="Skip matching paths; repeatable")
    mf.add_argument("--local-files-only",action="store_true"); mf.add_argument("--force-download",action="store_true")
    mf.add_argument("--accept-license",action="store_true",help="Acknowledge the model license when required")
    ms=model_sub.add_parser("search",help="Search recently updated Hugging Face image-model weights")
    ms.add_argument("--query"); ms.add_argument("--days",type=int,default=30); ms.add_argument("--limit",type=int,default=20)
    mstart=model_sub.add_parser("download",help="Start a controllable background model download")
    mstart.add_argument("model_id"); mstart.add_argument("--revision",required=True,help="Immutable 40-character Hugging Face model commit SHA") ; mstart.add_argument("--accept-license",action="store_true")
    mstart.add_argument("--include",action="append",dest="allow_patterns"); mstart.add_argument("--exclude",action="append",dest="ignore_patterns")
    model_sub.add_parser("jobs",help="List model download jobs")
    mstatus=model_sub.add_parser("status",help="Show a model download job"); mstatus.add_argument("job_id")
    for action in ("pause","resume","stop","cancel"):
        control=model_sub.add_parser(action,help=f"{action.title()} a model download job"); control.add_argument("job_id")
    a=p.parse_args()
    if a.cmd=="checkpoint-manifest":
        manifest=build_checkpoint_manifest(
            a.checkpoint_dir, model_id=a.model_id, revision=a.revision, variant=a.variant,
            task=a.task, license_id=a.license_id, license_source_url=a.license_source_url,
            approved_by=a.approved_by, approved_at=a.approved_at, created_at=a.created_at,
        )
        out=Path(a.out); out.parent.mkdir(parents=True,exist_ok=True)
        payload=(json.dumps(manifest,indent=2,sort_keys=True)+"\\n").encode("utf-8")
        out.write_bytes(payload)
        print(json.dumps({"manifest":str(out),"manifest_sha256":sha256(payload).hexdigest(),
                          "checkpoint_file_count":len(manifest["checkpoint_files"]),
                          "approval_status":manifest["approval"]["status"]},indent=2))
        return
    if a.cmd=="checkpoint-verify":
        result=verify_checkpoint_manifest(
            a.manifest,a.checkpoint_dir,expected_manifest_sha256=a.manifest_sha256,
            expected_model_id=a.model_id,expected_revision=a.revision,expected_task=a.task,
            accepted_licenses=set(a.accepted_license),
        )
        print(json.dumps(result,indent=2))
        return
    if a.cmd=="capabilities":
        print(json.dumps(assess_hardware(a.vram_gb) if a.vram_gb is not None else {"models":list_capabilities(),"hardware":assess_hardware(None)},indent=2))
        return
    if a.cmd=="distill" and a.distill_cmd=="filter":
        print(json.dumps(filter_trajectories(a.input,a.output,a.report),indent=2))
    elif a.cmd=="distill" and a.distill_cmd=="train-lora":
        result=train_lora(a.base_model,a.dataset,a.output,rank=a.rank,alpha=a.alpha,dropout=a.dropout,
                           epochs=a.epochs,learning_rate=a.learning_rate,max_length=a.max_length,
                           batch_size=a.batch_size,eval_fraction=a.eval_fraction,seed=a.seed,
                           target_modules=tuple(x.strip() for x in a.target_modules.split(",") if x.strip()))
        print(json.dumps(result,indent=2,default=str))
    elif a.cmd=="distill" and a.distill_cmd=="evaluate-lora":
        result=evaluate_lora(a.base_model,a.adapter,a.dataset,a.out,eval_fraction=a.eval_fraction,
                             seed=a.seed,max_new_tokens=a.max_new_tokens,max_examples=a.max_examples)
        print(json.dumps(result,indent=2,default=str))
    elif a.cmd=="demo":
        spec,trace=SimulatedOfflineLLM().generate_design(a.prompt)
        image=render(spec,PipelineWeights()); out=Path(a.out); out.parent.mkdir(parents=True,exist_ok=True); image.save(out)
        trace["image"]=str(out); print(json.dumps(trace,indent=2))
    elif a.cmd=="optimize":
        spec,_=SimulatedOfflineLLM().generate_design(a.prompt)
        result=search(spec,a.trials); out=Path(a.out); out.parent.mkdir(parents=True,exist_ok=True)
        out.write_text(json.dumps({"design":spec.to_dict(),"result":result},indent=2)); print(json.dumps(result["best"],indent=2))
    elif a.cmd=="generate":
        runner=MingCLI(a.ming_repo)
        result=runner.generate(a.prompt,a.out,model=a.model,width=a.width,height=a.height,steps=a.steps,cfg=a.cfg,seed=a.seed,
                               attention=a.attention,offline=a.offline,revision=a.revision,device=a.device,device_map=a.device_map,num_gpus=a.num_gpus,dtype=a.dtype,
                               checkpoint_manifest=a.checkpoint_manifest,checkpoint_dir=a.checkpoint_dir,
                               checkpoint_manifest_sha256=a.checkpoint_manifest_sha256,accepted_licenses=set(a.accepted_license))
        print(json.dumps({"task":result.task,"files":[str(x) for x in result.files],"elapsed_seconds":result.elapsed_seconds,"evidence":str(result.evidence_path),"command":result.command},indent=2))
    elif a.cmd=="ideogram-generate":
        result=IdeogramCLI(a.ideogram_repo).generate(
            a.prompt,a.out,width=a.width,height=a.height,seed=a.seed,precision=a.precision,
            reference_images=a.reference_images,device=a.device,magic_prompt=a.magic_prompt,
            offline=a.offline,accept_license=a.accept_license)
        print(json.dumps({"backend":"ideogram-46-dev","task":"image-editing" if a.reference_images else "text-to-image",
                          "output":str(result.output),"elapsed_seconds":result.elapsed_seconds,
                          "command":result.command},indent=2))
    elif a.cmd=="decompose":
        runner=MingCLI(a.ming_repo)
        result=runner.decompose(a.input_image,a.out,prompt=a.prompt,num_layers=a.num_layers,model=a.model,
                                resolution=a.resolution,steps=a.steps,cfg=a.cfg,attention=a.attention,offline=a.offline,revision=a.revision,device=a.device,device_map=a.device_map,num_gpus=a.num_gpus,dtype=a.dtype,
                                checkpoint_manifest=a.checkpoint_manifest,checkpoint_dir=a.checkpoint_dir,
                                checkpoint_manifest_sha256=a.checkpoint_manifest_sha256,accepted_licenses=set(a.accepted_license))
        manifest=package_layer_outputs(result.files,Path(a.out)/"packaged")
        print(json.dumps({"task":result.task,"elapsed_seconds":result.elapsed_seconds,"evidence":str(result.evidence_path),"manifest":manifest,"command":result.command},indent=2))
    elif a.cmd=="hardware":
        print(json.dumps(hardware_report(),indent=2))
    elif a.cmd=="presets":
        print(json.dumps({name:get_preset(name) for name in sorted(PRESETS)},indent=2))
    elif a.cmd=="mask-refine":
        print(json.dumps(refine_mask(a.input,a.out,threshold=a.threshold,feather_radius=a.feather,invert=a.invert),indent=2))
    elif a.cmd=="mask-apply":
        print(json.dumps({"output":str(apply_mask(a.input,a.mask,a.out)),"source_preserved":True},indent=2))
    elif a.cmd=="export-ora":
        layers=[]
        for value in a.layer:
            if "=" not in value: raise ValueError("--layer must be NAME=PATH")
            name,path=value.split("=",1); layers.append({"name":name,"path":path})
        print(json.dumps({"output":str(export_openraster(layers,a.out)),"layers":len(layers)},indent=2))
    elif a.cmd=="typeset":
        levels=json.loads(Path(a.spec).read_text(encoding="utf-8"))
        print(json.dumps({"output":str(typeset(a.photo,levels,a.out,layout=a.layout,subject_mask=a.mask))},indent=2))
    elif a.cmd=="studio-init":
        manifest=init_project(a.project,a.title)
        print(json.dumps({"project":str(Path(a.project).resolve()),"manifest":manifest},indent=2))
    elif a.cmd=="studio-plan":
        brief_path=save_brief(a.project,a.brief)
        plan=LlamaDesignClient(LlamaConfig.from_file(a.llama_config)).plan(a.brief,aspect_ratio=a.aspect_ratio,output_target=a.output_target)
        plan_path=save_plan(a.project,plan,brief_path)
        print(json.dumps({"plan":str(plan_path),"status":"planned-not-rendered","project":str(Path(a.project).resolve())},indent=2))
    elif a.cmd=="models" and a.models_cmd=="list":
        print(json.dumps(list_models(),indent=2))
    elif a.cmd=="models" and a.models_cmd=="fetch":
        print(json.dumps(fetch_model(a.model_id,revision=a.revision,cache_dir=a.cache_dir,allow_patterns=a.allow_patterns,
                                     ignore_patterns=a.ignore_patterns,local_files_only=a.local_files_only,force_download=a.force_download,
                                     license_acknowledged=a.accept_license),indent=2))
    elif a.cmd=="models" and a.models_cmd=="install":
        print(json.dumps(install_direct3d_v3(a.comfyui_dir,profile=a.profile,revision=a.revision,
                                             accept_dinov3_license=a.accept_dinov3_license,overwrite=a.overwrite),indent=2))
    elif a.cmd=="models" and a.models_cmd=="search":
        print(json.dumps(search_updated_models(a.query,days=a.days,limit=a.limit),indent=2))
    elif a.cmd=="models" and a.models_cmd=="download":
        print(json.dumps(start_download(a.model_id,revision=a.revision,allow_patterns=a.allow_patterns,
                                        ignore_patterns=a.ignore_patterns,license_acknowledged=a.accept_license),indent=2))
    elif a.cmd=="models" and a.models_cmd=="jobs":
        print(json.dumps(list_download_jobs(),indent=2))
    elif a.cmd=="models" and a.models_cmd=="status":
        print(json.dumps(get_download_job(a.job_id),indent=2))
    elif a.cmd=="models" and a.models_cmd in {"pause","resume","stop","cancel"}:
        print(json.dumps(control_download(a.job_id,a.models_cmd),indent=2))

if __name__=="__main__": main()

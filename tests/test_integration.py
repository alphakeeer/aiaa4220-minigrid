"""Compatibility checks for the two branches and the relocated entry points."""

import json
import sys
import time
import types
from argparse import Namespace
from pathlib import Path

import pytest
import torch

from src.algorithms import canonical_method, model_class_for
from src.checkpoints import load_checkpoint
from src.config import PROJECT_ROOT, load_config
from src.envs import make_env
from src.experiments import memory, followup, curriculum
from src.models.cnn import MinigridFeaturesExtractor


@pytest.mark.parametrize("method", ["baseline", "recurrent", "ppo_lstm"])
def test_checkpoint_with_former_feature_extractor_path(method, monkeypatch, tmp_path):
    # Make a real SB3 archive with the old import path, then remove that package.
    package = types.ModuleType("aiaa_minigrid")
    module = types.ModuleType("aiaa_minigrid.model")
    legacy = type("MinigridFeaturesExtractor", (MinigridFeaturesExtractor,),
                  {"__module__": module.__name__})
    module.MinigridFeaturesExtractor = legacy
    package.model = module
    monkeypatch.setitem(sys.modules, package.__name__, package)
    monkeypatch.setitem(sys.modules, module.__name__, module)
    config, _ = load_config(Namespace(config=PROJECT_ROOT / "configs/ppo_recurrent.json",
                                     seed=None, total_steps=None))
    recurrent = canonical_method(method) == "recurrent"
    kwargs = {"features_extractor_class": legacy, "normalize_images": False,
              "features_extractor_kwargs": {"features_dim": 128}}
    if recurrent:
        kwargs.update(config["recurrent"])
    torch.set_num_threads(1)
    model = model_class_for(method)("CnnLstmPolicy" if recurrent else "CnnPolicy",
                                   make_env(config["train_env_id"]), seed=0, device="cpu",
                                   policy_kwargs=kwargs, n_steps=16, batch_size=8)
    try:
        model.experiment_method = method
        path = tmp_path / "legacy.zip"
        model.save(path)
        monkeypatch.delitem(sys.modules, module.__name__)
        monkeypatch.delitem(sys.modules, package.__name__)
        restored = load_checkpoint(path)
        assert restored.experiment_method == canonical_method(method)
        assert restored.policy.features_extractor_class is MinigridFeaturesExtractor
        for name, value in model.policy.state_dict().items():
            assert torch.equal(value, restored.policy.state_dict()[name])
    finally:
        model.get_env().close()


def test_recurrent_alias_has_identical_effective_policy_settings():
    configurations = []
    for filename in ("ppo_lstm.json", "ppo_recurrent.json"):
        config, seeds = load_config(Namespace(config=PROJECT_ROOT / "configs" / filename,
                                             seed=None, total_steps=None))
        config.pop("purpose")
        config["recurrent"] = {"share_features_extractor": True,
                               "net_arch": {"pi": [64, 64], "vf": [64, 64]},
                               **config["recurrent"]}
        configurations.append((config, seeds))
    assert configurations[0] == configurations[1]


@pytest.mark.parametrize("module", [memory, followup, curriculum])
@pytest.mark.parametrize("phase", ["validation", "formal"])
def test_suites_launch_root_entry_points(module, phase, monkeypatch, tmp_path):
    heartbeat = tmp_path / "heartbeat"
    heartbeat.touch()
    commands = []

    def capture(command, *args, **kwargs):
        commands.append(command)
        assert command[0] == sys.executable
        assert Path(command[1]).parent == PROJECT_ROOT
        assert Path(command[1]).name in {"train.py", "evaluate.py", "analyze.py"}
        assert Path(command[1]).is_file()
        if "--config" in command:
            config = json.loads(Path(command[command.index("--config") + 1]).read_text())
            if phase == "validation":
                assert "--total-steps" in command and "--eval-episodes" in command
                assert Path(config["eval_seeds_file"]).name == "eval_seeds.json"
        return 0

    if module is memory:
        monkeypatch.setattr(module.subprocess, "run", lambda *a, **kw: Namespace(returncode=capture(*a, **kw)))
    else:
        monkeypatch.setattr(module, "run_supervised", capture)
    args = Namespace(phase=phase, output_dir=tmp_path / "suite", heartbeat=heartbeat,
                     stop_file=tmp_path / "STOP", deadline=time.time() + 3 * 3600,
                     reference_suite=tmp_path / "references", followup_suite=tmp_path / "followup")
    module.run(args)
    assert commands
    manifest = json.loads((args.output_dir / "manifest.json").read_text())
    assert manifest["status"] == "completed"
    assert all(job["status"] == "completed" for job in manifest["jobs"])

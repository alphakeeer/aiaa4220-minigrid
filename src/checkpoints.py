"""Load experiment checkpoints, including baseline models from before the move."""

import base64
import io
import json
import pickle
from pathlib import Path
from zipfile import ZipFile

from src.algorithms.ppo import BudgetedPPO
from src.models.cnn import MinigridFeaturesExtractor


class _PolicyUnpickler(pickle.Unpickler):
    def find_class(self, module, name):
        # Older SB3 archives refer to the former feature-extractor module.
        if (module, name) == (
            "aiaa_minigrid.model", "MinigridFeaturesExtractor"
        ):
            return MinigridFeaturesExtractor
        return super().find_class(module, name)


def load_checkpoint(path, device="cpu"):
    """Select the algorithm recorded in an archive; old archives are baseline."""
    path = Path(path)
    if not path.is_file() and path.suffix != ".zip":
        path = Path(str(path) + ".zip")
    with ZipFile(path) as archive:
        method = json.loads(archive.read("data")).get(
            "experiment_method", "baseline"
        )
    if method == "baseline":
        return load_baseline_checkpoint(path, device=device)
    if method == "ppo_lstm":
        from src.algorithms.recurrent_ppo import BudgetedRecurrentPPO

        return BudgetedRecurrentPPO.load(path, device=device)
    raise ValueError(f"Unknown checkpoint method: {method}")


def load_baseline_checkpoint(path, device="cpu"):
    """Restore a baseline's saved architecture and weights without rewriting it."""
    path = Path(path)
    if not path.is_file() and path.suffix != ".zip":
        path = Path(str(path) + ".zip")

    with ZipFile(path) as archive:
        policy_kwargs = json.loads(archive.read("data"))["policy_kwargs"]

    # Preserve every saved policy option, remapping only the moved class.
    if ":serialized:" in policy_kwargs:
        payload = base64.b64decode(policy_kwargs[":serialized:"])
        policy_kwargs = _PolicyUnpickler(io.BytesIO(payload)).load()

    return BudgetedPPO.load(
        path,
        device=device,
        custom_objects={"policy_kwargs": policy_kwargs},
    )

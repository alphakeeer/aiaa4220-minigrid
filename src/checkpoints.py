"""Load baseline checkpoints, including models saved before the source move."""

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

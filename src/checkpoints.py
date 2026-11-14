"""Load experiment checkpoints, including baseline models from before the move."""

import base64
import io
import json
import pickle
from pathlib import Path
from zipfile import ZipFile

from src.algorithms import canonical_method, model_class_for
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
    """Load either branch's archives without changing stored weights or options."""
    path = Path(path)
    if not path.is_file() and path.suffix != ".zip":
        path = Path(str(path) + ".zip")
    with ZipFile(path) as archive:
        data = json.loads(archive.read("data"))
    method = canonical_method(data.get("experiment_method", "baseline"))
    policy_kwargs = data["policy_kwargs"]
    if ":serialized:" in policy_kwargs:
        payload = base64.b64decode(policy_kwargs[":serialized:"])
        policy_kwargs = _PolicyUnpickler(io.BytesIO(payload)).load()
    model = model_class_for(method).load(
        path, device=device, custom_objects={"policy_kwargs": policy_kwargs},
    )
    model.experiment_method = method
    return model


def load_baseline_checkpoint(path, device="cpu"):
    """Compatibility entry point for the original baseline loader."""
    return load_checkpoint(path, device=device)

from __future__ import annotations

import pandas as pd
import pytest

from market_engine.models import model_store


def test_pseudo_label_blocked_from_training(monkeypatch: pytest.MonkeyPatch) -> None:
    invalid_frame = pd.DataFrame([{"label_type": "pseudo_label"}])
    monkeypatch.setattr(model_store, "load_supervised_rows", lambda: invalid_frame)

    with pytest.raises(ValueError, match="invalid label_type"):
        model_store._load_and_validate_training_data()

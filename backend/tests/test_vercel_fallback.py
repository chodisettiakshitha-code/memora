import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT_DIR))

from api.index import app as vercel_app  # noqa: E402
from app.services import ai_assistant, model_comparison, prediction_engine  # noqa: E402


def test_vercel_entrypoint_and_numpy_fallback():
    client = TestClient(vercel_app)
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "healthy"

    # Verify pure-NumPy Ridge & Boosted Stumps fallbacks work accurately
    X = np.array([[80, 75, 4, 2, 1, 1.0, 15, 0.7], [60, 50, 10, 8, 0, 1.2, 30, 0.4]], dtype=float)
    y = np.array([78.0, 46.0], dtype=float)
    ridge = prediction_engine._NumpyRidgeRegressor().fit(X, y)
    stumps = prediction_engine._NumpyBoostedStumps(n_estimators=10).fit(X, y)
    assert ridge.predict(X).shape == (2,)
    assert stumps.predict(X).shape == (2,)

    # Verify Demo Login & Research Overview work with HAS_SKLEARN=False
    demo = client.post("/api/auth/demo-login")
    assert demo.status_code == 200
    tok = demo.json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    with (
        patch.object(prediction_engine, "HAS_SKLEARN", False),
        patch.object(model_comparison, "HAS_SKLEARN", False),
        patch.object(ai_assistant, "HAS_SKLEARN", False),
    ):
        ov = client.get("/api/research/overview", headers=headers)
        assert ov.status_code == 200
        assert ov.json()["model_comparison"]["data_status"] == "evaluated"

        chat = client.post(
            "/api/assistant/query",
            headers=headers,
            json={"message": "Explain gradient descent", "action": "chat"},
        )
        assert chat.status_code == 200
        assert len(chat.json()["citations"]) >= 1

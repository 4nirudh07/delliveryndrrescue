import json
from pathlib import Path
from fastapi import APIRouter

router = APIRouter(prefix="/api/eval-harness", tags=["eval-harness"])

RESULTS_PATH = Path(__file__).resolve().parents[3] / "docs" / "eval_results.json"


@router.get("/results")
def get_eval_results():
    if not RESULTS_PATH.exists():
        return {"available": False, "message": "Evaluation harness has not been run yet."}
    try:
        data = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
        return {"available": True, **data}
    except Exception as exc:
        return {"available": False, "message": f"Failed to load eval results: {exc}"}

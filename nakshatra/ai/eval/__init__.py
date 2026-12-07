"""Model evaluation and comparison harness for Nakshatra AI."""

from nakshatra.ai.eval.runner import (
    DEFAULT_CANDIDATES,
    GOLDEN_EVAL_QUESTIONS,
    CandidateConfig,
    EvalAnswerMetrics,
    ModelEvalSummary,
    evaluate_candidate,
    run_model_comparison,
)

__all__ = [
    "CandidateConfig",
    "DEFAULT_CANDIDATES",
    "EvalAnswerMetrics",
    "GOLDEN_EVAL_QUESTIONS",
    "ModelEvalSummary",
    "evaluate_candidate",
    "run_model_comparison",
]

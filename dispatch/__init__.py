"""Deterministic dispatch simulation. No UI or third-party business dependencies."""

from .models import Candidate, Behavior, Scenario, Policy, Result
from .engine import simulate
from .cases import base_cases, standard_policies, run_suite

__all__ = ["Candidate", "Behavior", "Scenario", "Policy", "Result", "simulate",
           "base_cases", "standard_policies", "run_suite"]

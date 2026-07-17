"""Run the Phase 10 integrated verification suite."""
import os
import subprocess
import sys

TESTS = [
    "tests/test_phase4_customer_tracking.py",
    "tests/test_phase5_customer_documents.py",
    "tests/test_phase6_operations_inbox.py",
    "tests/test_phase7_payment_verification.py",
    "tests/test_phase8_booking_improvements.py",
    "tests/test_phase9_route_consolidation.py",
    "tests/test_end_to_end_single_company_flow.py",
]

env = dict(os.environ)
env["PYTHONPATH"] = os.path.abspath(".")
raise SystemExit(subprocess.call([sys.executable, "-m", "pytest", "-q", *TESTS], env=env))

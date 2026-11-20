#!/usr/bin/env bash
set -euo pipefail

echo "================================================================="
echo "        eSim EnvDoctor — Interactive Installation Demo           "
echo "================================================================="
echo ""

# Ensure package lists are populated so candidate versions can be resolved
if [ -z "$(ls -A /var/lib/apt/lists 2>/dev/null)" ]; then
    echo ">>> Populating APT package lists..."
    sudo apt-get update -qq
    echo ""
fi

echo ">>> 1. Initial State Check (spice_engine profile)"
echo "Expectation: BLOCKED because 'ngspice' is not installed."
echo "-----------------------------------------------------------------"
envdoctor doctor --profile spice_engine || true
echo ""

echo ">>> 2. Inspecting Mutation Plan"
echo "-----------------------------------------------------------------"
envdoctor plan install ngspice
echo ""

echo ">>> 3. Executing Safe Two-Phase Installation & Verification"
echo "-----------------------------------------------------------------"
envdoctor install ngspice --yes
echo ""

echo ">>> 4. Verifying State After Installation"
echo "Expectation: READY with verified 5.0V voltage divider smoke test."
echo "-----------------------------------------------------------------"
envdoctor doctor --profile spice_engine
echo ""

echo ">>> 5. Idempotency Check (Attempting Re-installation)"
echo "Expectation: NO_OP — tool already satisfied."
echo "-----------------------------------------------------------------"
envdoctor install ngspice --yes
echo ""

echo ">>> 6. Audit Action Log"
echo "-----------------------------------------------------------------"
envdoctor history --last 6
echo ""
echo "================================================================="
echo "              DEMO COMPLETED SUCCESSFULLY                        "
echo "================================================================="

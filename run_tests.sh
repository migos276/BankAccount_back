#!/usr/bin/env bash
# Exécute la suite de tests et écrit le rapport dans test-report.txt (ENF-05)
set -o pipefail
cd "$(dirname "$0")"
python manage.py test accounts -v 2 2>&1 | tee test-report.txt

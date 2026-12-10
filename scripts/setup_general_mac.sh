#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
if [[ "$(uname -s)" != Darwin || "$(uname -m)" != arm64 ]]; then
  echo "Use a native Apple Silicon terminal on macOS." >&2
  exit 1
fi
if [[ "$(sysctl -n hw.memsize)" -lt 8589934592 ]]; then
  echo "General inspection needs at least 8 GiB of installed RAM." >&2
  exit 1
fi
if [[ "$(sw_vers -productVersion | cut -d. -f1)" -lt 15 ]]; then
  echo "The pinned OpenCV wheels require macOS 15 or newer." >&2
  exit 1
fi
if [[ "$(df -Pk . | awk 'NR == 2 {print $4}')" -lt 4194304 ]]; then
  echo "Keep at least 4 GiB free for dependencies, model files and evidence, plus space for the v2 backup." >&2
  exit 1
fi
if [[ "$#" -gt 1 || ( "$#" -eq 1 && "$1" != --grounding-dino ) ]]; then
  echo "Usage: bash scripts/setup_general_mac.sh [--grounding-dino]" >&2
  exit 2
fi
qv_python=".venv-qualityvision-v2/bin/python"
if [[ ! -x "$qv_python" ]]; then
  python3.12 -m scripts.install_migrate_local
fi
"$qv_python" -m pip install -r backend/requirements-general.txt
if [[ "$#" -eq 1 ]]; then
  "$qv_python" -m pip install "transformers==5.27.0"
fi
cache_dir="${QV_GENERAL_MODELS:-artifacts/models/general}"
"$qv_python" -m scripts.setup_general_models --model-dir "$cache_dir" "$@"
evidence="$(mktemp -d "${TMPDIR:-/tmp}/qualityvision-general.XXXXXX")"
for engine in winclip ssdlite; do
  HF_HUB_OFFLINE=1 "$qv_python" -m scripts.benchmark_general_real \
    --smoke --engine "$engine" --model-dir "$cache_dir" --output "$evidence/$engine"
done
if [[ "$#" -eq 1 ]]; then
  HF_HUB_OFFLINE=1 "$qv_python" -m scripts.benchmark_general_real \
    --smoke --engine grounding_dino --model-dir "$cache_dir" --output "$evidence/grounding-dino"
fi
echo "Offline CPU smoke evidence: $evidence"

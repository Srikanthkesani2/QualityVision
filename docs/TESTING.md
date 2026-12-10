# QualityVision 2.0 verification

This sprint was developed from `983a85d` on a Linux x86-64 Codex workspace. Application tests used isolated SQLite databases and synthetic media. The intended operator setup is local and supports offline operation after dependencies and trusted weights are installed.

| Check | Result |
| --- | --- |
| Backend pytest | 22 passed, 1 skipped. The skipped case requires the original Bottle test dataset, checkpoint and calibration |
| Frontend Vitest | 21 passed across 4 files |
| TypeScript | Passed `tsc --noEmit` |
| Frontend production build | Passed with a standalone Node server |
| Browser workflow against the production build | Passed product registration, upload of 30 references, CPU training, QR lookup, receipt discrepancy, all inspection modes, manual review, mobile reports, CSV download and A4 PDF rendering |
| SQLite and archive validation | Passed in isolated fixtures. Covered additive migration, foreign keys, integrity checks, restore confirmation and unsafe archive entry rejection |
| Offline-style CPU inference | The new custom model was trained from locally cached ResNet-18 weights and used the production engine to produce scores and actual heatmaps. No benchmark or manufacturing performance claim follows from these fixtures |

The browser smoke test allowed only loopback application traffic. Remaining non-blocking build or runtime warnings include a Three.js CommonJS deprecation, a large visual bundle, and dependency deprecations from Timm and Anomalib.

## Repeat checks

Run from the repository root. Set `QV_TEST_WEIGHTS` to the official cached ResNet-18 checkpoint described in the installation guide. Without it, the optional custom training test skips.

```bash
HF_HUB_OFFLINE=1 QV_TEST_WEIGHTS=/absolute/path/resnet18-f37072fd.pth \
  .venv/bin/python -m pytest -q -rs backend/tests
cd frontend
npm test
./node_modules/.bin/tsc --noEmit
npm run build
```

To repeat the browser smoke test, install `playwright-core` in a temporary npm prefix and use a local Chromium executable. From the repository root start the isolated API fixture with a new empty directory:

```bash
export QV_BROWSER_FIXTURE="$(mktemp -d)"
export QV_TEST_WEIGHTS=/absolute/path/resnet18-f37072fd.pth
HF_HUB_OFFLINE=1 .venv/bin/python -m scripts.browser_fixture
```

The isolated browser fixture uses port `5000`. In another terminal, from `frontend`, build for that fixture and start the output:

```bash
VITE_API_BASE_URL=http://127.0.0.1:5000 npm run build
HOST=127.0.0.1 PORT=5173 node .output/server/index.mjs
```

In another terminal, from the repository root, point to the same temporary fixture path and the installed browser tools:

```bash
QV_BROWSER_FIXTURE=/same/temporary/path \
QV_PLAYWRIGHT_MODULE=/absolute/npm/prefix/node_modules/playwright-core \
QV_CHROMIUM=/absolute/path/to/chromium \
node scripts/browser_smoke.cjs
```

The smoke script checks the fixture identity before issuing any writes.

## Final delivery checks

The backup-first migration was executed against a disposable copy of the available workspace SQLite database. It preserved existing suppliers, products, model profiles, batches and inspection records. All three built-in checkpoint locations, matching calibration versions, and legacy relative registry paths were exercised with synthetic checkpoint fixtures. Each fixture loaded on the CPU and produced a valid PNG heatmap. Native installation was not executed on Apple Silicon. PyPI release tags were checked for the locked dependencies on macOS 15 with native CPython 3.12, including the FrEIA source distribution.

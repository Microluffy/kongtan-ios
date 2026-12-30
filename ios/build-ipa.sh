#!/usr/bin/env bash
# 在 macOS 上生成 IPA（需 Xcode 15+ 与 Python 3.12）
set -euo pipefail
cd "$(dirname "$0")"

python3.12 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip briefcase

briefcase create iOS
briefcase build iOS

# 不签名：产物可交给 AltStore / Sideloadly / 企业重签
briefcase package iOS --adhoc-sign

echo "IPA: $(ls dist/*.ipa)"

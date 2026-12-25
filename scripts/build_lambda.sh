#!/bin/sh
# Builds build/medifamily-api.zip, the file you upload to AWS Lambda.
# Works on a Mac too: it downloads the Linux version of every package.
set -eu
cd "$(dirname "$0")/.."

rm -rf build
mkdir build
uv export --quiet --frozen --no-dev --no-emit-project -o build/requirements.txt
uv pip install --quiet --no-installer-metadata --only-binary :all: \
  --python-platform x86_64-manylinux_2_28 --python-version 3.13 \
  --target build/package -r build/requirements.txt
cp -R app build/package/app
find build/package -name __pycache__ -type d -prune -exec rm -rf {} +

(cd build/package && zip -qr ../medifamily-api.zip .)
echo "Built build/medifamily-api.zip ($(du -h build/medifamily-api.zip | cut -f1))"

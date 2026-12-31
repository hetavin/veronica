# Python for the Mac app. From conda-forge, because the onnxruntime of PyPI needs macOS 13.4 and this one runs on macOS 11 and newer, with Intel and Apple processors
set -euo pipefail
E="$HOME/veronica_env"
if [ ! -x "$E/bin/python" ]; then
  if [ "$(uname -m)" = arm64 ]; then n=osx-arm64; s=488515013ecdeb3756bb81439a58d612866abecd0b3f3bbbc69de5e31a04efff; else n=osx-64; s=0d6a447ffb45a422089b10da0ee284a975e3c511e8445d561ce527626c542324; fi
  curl -fsSL --retry 3 -o "$RUNNER_TEMP/micromamba" "https://github.com/mamba-org/micromamba-releases/releases/download/2.10.0-1/micromamba-$n"
  echo "$s  $RUNNER_TEMP/micromamba" | shasum -a 256 -c -
  chmod +x "$RUNNER_TEMP/micromamba"
  # as if this Mac had macOS 12: nothing that needs a newer one may come in
  CONDA_OVERRIDE_OSX=12.0 "$RUNNER_TEMP/micromamba" create -q -y -r "$RUNNER_TEMP/mm" -p "$E" -c conda-forge --override-channels python=3.12 pip onnxruntime=1.22.2 numpy=2.2.6
  "$E/bin/python" -m pip install --disable-pip-version-check -q --only-binary :all: -r requirements_mac.txt pyinstaller==6.22.3
fi
"$E/bin/python" -m pip list --disable-pip-version-check | grep -i "onnx\|numpy\|pyside\|crypto\|tokenizers\|viper"
echo "$E/bin" >> "$GITHUB_PATH"

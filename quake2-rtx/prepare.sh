#!/usr/bin/env bash
set -euo pipefail
: "${Q2RTX_GAME:?Set Q2RTX_GAME to the installed Quake II RTX directory containing baseq2}"
game=$(cd "$Q2RTX_GAME" && pwd -P)
cd "$(dirname "$0")"
for asset in pak0.pak q2rtx_media.pkz blue_noise.pkz; do
    if [[ ! -r "$game/baseq2/$asset" ]]; then
        echo "Missing game asset: $game/baseq2/$asset" >&2
        exit 1
    fi
done
mkdir -p runtime/baseq2
if [[ "$game/baseq2" -ef runtime/baseq2 ]]; then
    echo "Use a separate game installation as the asset source." >&2
    exit 1
fi
cmake -S source -B build -G Ninja \
    -DCMAKE_BUILD_TYPE=Release -DCONFIG_LINUX_SPLIT_FRAME=ON \
    -DCONFIG_USE_CURL=OFF -DUSE_SYSTEM_SDL2=ON -DUSE_SYSTEM_ZLIB=ON \
    -DCONFIG_BUILD_GLSLANG=OFF
cmake --build build --target client --parallel "${BUILD_JOBS:-8}"
for item in "$game"/baseq2/*; do
    name=$(basename "$item")
    if [[ "$name" != shaders.pkz ]]; then
        ln -sfn "$item" "runtime/baseq2/$name"
    fi
done
python3 - <<'PY'
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

base = Path("source/baseq2")
shaders = sorted((base / "shader_vkpt").glob("*.spv"))
if not shaders:
    raise SystemExit("Build did not produce Vulkan shaders")
out = Path("runtime/baseq2/shaders.pkz")
with ZipFile(out.with_suffix(".tmp"), "w", ZIP_DEFLATED) as archive:
    for shader in shaders:
        archive.write(shader, shader.relative_to(base))
out.with_suffix(".tmp").replace(out)
PY

"""Build the pinned Twofish decoder library as part of the application image."""

import os
import platform
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    compiler = os.environ.get("CC") or next(
        (shutil.which(item) for item in ("cc", "gcc", "clang", "tcc") if shutil.which(item)),
        None,
    )
    if not compiler:
        raise SystemExit("Packet Tracer decoder build requires a C compiler (gcc, clang, or tcc).")
    system = platform.system().lower()
    suffix = ".dll" if system == "windows" else ".dylib" if system == "darwin" else ".so"
    output = ROOT / "pka2xml" / f"libtwofish{suffix}"
    linker = "-dynamiclib" if system == "darwin" else "-shared"
    command = [compiler, linker, "-O2", "-o", str(output), str(ROOT / "vendor" / "twofish" / "twofish.c")]
    if system != "windows":
        command.insert(2, "-fPIC")
    subprocess.run(command, check=True)
    print(output)


if __name__ == "__main__":
    main()

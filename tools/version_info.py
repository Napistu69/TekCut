"""Read APP_NAME / APP_VERSION from src/tekstudio/__init__.py (regex, no import) and render the Windows version
resource for TekStudio.exe. Also: python tools/version_info.py --version  (prints 0.1.0, used by CI/installer)."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read_constants() -> dict:
    with open(os.path.join(ROOT, "src", "tekstudio", "__init__.py"), encoding="utf-8") as fh:
        text = fh.read()
    out = {}
    for key in ("APP_NAME", "APP_VERSION"):
        m = re.search(rf'^{key}\s*=\s*"([^"]+)"', text, re.M)
        if not m:
            raise SystemExit(f"{key} not found")
        out[key] = m.group(1)
    return out


def render(exe_name: str = "TekStudio.exe", desc: str = "TekStudio - offline Quick Cut video editor") -> str:
    c = read_constants()
    ver, name = c["APP_VERSION"], c["APP_NAME"]
    nums = [int(n) for n in re.findall(r"\d+", ver)[:4]]
    nums += [0] * (4 - len(nums))
    tup = ", ".join(str(n) for n in nums)
    return f"""# Generated at build time from src/tekstudio/__init__.py. Do not edit.
VSVersionInfo(
  ffi=FixedFileInfo(filevers=({tup}), prodvers=({tup}), mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'TekTribe'),
      StringStruct('FileDescription', '{desc}'),
      StringStruct('FileVersion', '{ver}'),
      StringStruct('InternalName', '{name}'),
      StringStruct('LegalCopyright', 'MIT License, TekTribe / Napi\\u0161tu'),
      StringStruct('OriginalFilename', '{exe_name}'),
      StringStruct('ProductName', '{name}'),
      StringStruct('ProductVersion', '{ver}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""


if __name__ == "__main__":
    print(read_constants()["APP_VERSION"] if "--version" in sys.argv else render())

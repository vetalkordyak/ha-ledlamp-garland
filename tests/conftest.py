"""Load the HA-independent modules without importing Home Assistant."""
import sys
import types
from pathlib import Path

PKG_DIR = Path(__file__).resolve().parent.parent / "custom_components" / "leddmx"

pkg = types.ModuleType("leddmx")
pkg.__path__ = [str(PKG_DIR)]
sys.modules.setdefault("leddmx", pkg)

"""Repository root, so every script can find corpus/, eval/ and raw/ wherever the repo is cloned."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

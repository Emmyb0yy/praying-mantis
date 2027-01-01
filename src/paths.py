"""Where things are. Everything the film makes along the way goes in WORK (build/ unless you set it)."""
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.environ.get('WORK', os.path.join(ROOT, 'build')); os.makedirs(WORK, exist_ok=True)
FONTS = os.path.join(ROOT, 'fonts')
FILM = os.path.join(ROOT, 'src', 'film.py')

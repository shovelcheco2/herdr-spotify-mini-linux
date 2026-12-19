import json
import sys
from pathlib import Path

SHORTCUTS = {'m': 'abrir', 'p': 'play', 'left': 'anterior', 'right': 'proxima',
             'down': 'menos', 'up': 'mais', 'l': 'salvar'}


def configure(path, remove):
    data = json.loads(path.read_text()) if path.exists() else {}
    bindings = data.setdefault('global', {})
    for key, action in SHORTCUTS.items():
        chord = 'ctrl-alt-shift-' + key
        command = 'spotify-mini.' + action
        if remove:
            if bindings.get(chord) == command:
                del bindings[chord]
        elif not any(chord in section for section in data.values() if isinstance(section, dict)):
            bindings[chord] = command
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')


if __name__ == '__main__':
    configure(Path(sys.argv[1]), '--remover' in sys.argv)

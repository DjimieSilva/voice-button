"""Liga o bloco de notas (autocolante amarelo, folha e quadro) ao botão. Sem este ficheiro, o botão funciona sozinho."""
from pathlib import Path

import agenda, arrumar, avisos, folha, modelos, notas, pastas

COLUMNS = ["Quick notes", "Ideas", "To do", "Done"]      # a ordem conta: a primeira recebe as novas
CARDS = [1, 2, 0]                                        # as que aparecem ao passar por cima do autocolante
NAMES = """# People and places you talk about, one per line. Used by the "Everyone" filter on the Board,
# and by "Tidy new notes" to spell names right. Short names can become full names:
# Ana = Ana Silva
# Rui (Blue Cafe)
"""


def connect(app, ui, rec, run):
    cfg, log = app.CFG, app.log
    folder = Path(cfg["notes"]).expanduser() if cfg["notes"] else pastas.HOME / "Notes"
    folder.mkdir(parents=True, exist_ok=True)
    people = pastas.HOME / "Names.txt"
    if not people.exists():
        pastas.write(people, NAMES)
    store = notas.Columns(pastas.SETTINGS / "columns.json", cfg.get("note_columns", COLUMNS))
    book, desk = notas.Book(folder, store), {}
    inbox = arrumar.Inbox(book, people, lambda: modelos.key("groq"), ui.call, log)
    inbox.on = lambda: cfg["tidy"]
    arrived = []                                     # notas faladas, acabadas de guardar
    ui.take_note = lambda text: arrived.append(notas.save(folder, text))

    def board():
        """O quadro só é carregado quando se usa."""
        if not desk:
            import quadro
            desk["board"] = quadro.Board(ui, book, inbox)
        desk["board"].open()
    bell = avisos.Bell(ui, book, lambda path: pad.show_note(path))
    alarms = book.alarms = avisos.Alarms(pastas.SETTINGS / "alarms.json", ui.root, bell.ring)
    days = agenda.Agenda(alarms)
    pad = folha.Pad(ui, book, inbox, lambda: run(lambda: rec.toggle(to_note=True)), board, cfg.get("note_cards", CARDS), days)
    n = ui.notes = notas.Sticker(ui, pad)
    ui.avoid = (n.x / ui.S, n.y / ui.S, notas.TAB)   # o botão não fica por cima do autocolante
    ui.settle(); ui.place()

    def show(job):
        for w in (pad, *desk.values()):
            w.job(job)
    inbox.show = show

    def alarms_changed():
        pad.changed(); pad.show_days()
        for w in desk.values():
            w.refresh()
    alarms.changed = alarms_changed
    inbox.editing = lambda path: any(w.win and w.page.path == path for w in (pad, *desk.values()))

    def state():
        n.set_recording(bool(rec.stream and rec.to_note))
        while arrived:
            inbox.sent(arrived.pop(0))
        inbox.drain()
    ui.on_state = state

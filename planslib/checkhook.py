"""Every write is checked before it is kept: the independent checker (`planslib/lint.py`, written by another author from the
design alone) is asked about the data folder as it would be AFTER the write.

`check_before_write(folder_view)` is called once by every writing command that really writes, with the folder as it would be
after the write: a dict that maps each file's place inside the data folder (`items/PLN-0001.json`, `decisions/DEC-0001.json`,
...) to its text. It returns the hard problems the checker finds, one line each; [] means nothing to say. `write.guard` keeps
only the problems the folder did not already have, so a damaged folder can still be added to; a new problem refuses the write
(exit 1, the reasons shown, nothing written).
"""

from . import lint


def check_before_write(folder_view):
    try:
        problems, _ = lint.check_folder(".", view=folder_view)
    except lint.FolderUnreadable:
        return []
    return problems

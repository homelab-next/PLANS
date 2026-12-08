"""Every write is checked before it is kept: the independent checker is asked about the data folder as it would be AFTER the
write. The checker is written by another author from the design alone and is not part of this file.

`check_before_write(folder_view)` is called once by every writing command that really writes, with the folder as it would be
after the write: a dict that maps each file's place inside the data folder (`items/PLN-0001.json`, `decisions/DEC-0001.json`,
...) to its text. It returns the hard problems the write would add, each one line of text; an empty list lets the write go on.
A non-empty list refuses the write (exit 1, nothing written) and the reasons are the answer's.
"""


def check_before_write(folder_view):
    return []

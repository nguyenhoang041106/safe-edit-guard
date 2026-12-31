"""Why something was refused or stopped, in words for the person who reads it."""


class Problem(Exception):
    def __init__(self, *lines):
        super().__init__("\n".join(lines))
        self.lines = list(lines)


class Conflicts(Problem):
    """Parts of a plan that do not fit the notes. `places` holds the reason for each (number of the note, number of the change or None)."""

    def __init__(self, places, names):
        super().__init__(*(f"{place(at)}  {names[at[0]]}: {why}" for at, why in places.items()))
        self.places = places


def place(at):
    """The number that a person sees for a note or for one change in it."""
    return str(at[0]) if at[1] is None else f"{at[0]}.{at[1]}"


class Stopped(Problem):
    """The plan was fine, but the notes were not as expected, or a file could not be written."""


class NoScreen(Exception):
    """No window can be opened on this computer."""


class Changed(Stopped):
    """Something changed between the preview and the yes, so the yes was for something else."""

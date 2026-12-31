"""Why something was refused or stopped, in words for the person who reads it."""


class Problem(Exception):
    def __init__(self, *lines):
        super().__init__("\n".join(lines))
        self.lines = list(lines)


class Stopped(Problem):
    """The plan was fine, but the notes were not as expected, or a file could not be written."""

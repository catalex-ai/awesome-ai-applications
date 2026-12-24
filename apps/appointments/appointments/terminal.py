"""Talking to the person: plain lines, and questions only when someone is there."""
import sys


class NeedsPerson(Exception):
    """Setup can't go on without an answer or an action from the person."""


class Terminal:
    def __init__(self, interactive=None):
        self.source = sys.stdin
        if interactive is None:
            interactive = sys.stdin.isatty() and sys.stdout.isatty()
            if not interactive and sys.stdout.isatty():  # curl ... | sh: the pipe is stdin
                try:
                    self.source = open("/dev/tty")
                    interactive = True
                except OSError:
                    pass
        self.interactive = interactive

    def say(self, text=""):
        print(text, flush=True)

    def ask(self, question, default=None, needs=None):
        if not self.interactive:
            if default is not None:
                return default
            raise NeedsPerson(needs or question)
        print(f"{question}{f' [{default}]' if default else ''}: ", end="", flush=True)
        line = self.source.readline()
        if not line:
            raise NeedsPerson(needs or question)
        return line.strip() or default or ""

    def yes(self, question, default=False, needs=None):
        if not self.interactive:
            raise NeedsPerson(needs or question)
        while True:
            answer = self.ask(f"{question} ({'Y/n' if default else 'y/N'})").lower()
            if answer in ("y", "yes", "n", "no", ""):
                return default if not answer else answer.startswith("y")

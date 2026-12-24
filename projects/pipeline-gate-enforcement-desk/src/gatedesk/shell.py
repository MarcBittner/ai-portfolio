"""Follows an exit code through a shell script: which status does the step end with when one command fails?

The script is parsed and its statuses are worked out. Nothing in it is ever run.
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field

from .errors import ReadError
from .model import Atom, Run

OPERATORS = ("&&", "||", ";;", "|&", ";", "|", "&", "(", ")", "\n")
REDIRECT = re.compile(r"\d*(?:&>>|&>|>>|>\||>&|<&|<>|<<<|<<-|<<|>|<)")
RESERVED_END = {"then", "elif", "else", "fi", "do", "done", "esac", "}", "in"}
QUERIES = {"test", "[", "[[", "grep", "egrep", "fgrep", "diff", "cmp", "command", "which", "type"}
# Commands that only move or show a report. Any other command that names the report may be judging it.
CARRIERS = {"cat", "echo", "printf", "tee", "cp", "mv", "ls", "head", "tail", "gzip", "tar", "zip", "curl", "aws", "az",
            "gsutil", "rm", "mkdir", "touch", "sed", "chmod", "true", ":"}  # fmt: skip
REPORT = re.compile(r"^[\w./${}-]+\.(?:json|txt|sarif|xml|html|log|csv|out)$")
MOST_DEPTH = 40


@dataclass(frozen=True)
class Mode:
    errexit: bool
    pipefail: bool
    says: str = ""


@dataclass
class Token:
    kind: str  # word, op, redirect
    value: str
    line: int
    raw: str = ""
    subs: list = field(default_factory=list)


@dataclass
class Command:
    line: int
    words: list[Token]
    assigns: list[tuple[str, Token]]
    atom: Atom
    files: list[str]
    inner: Script | None = None
    inner_mode: Mode | None = None


@dataclass
class Pipeline:
    line: int
    parts: list
    negated: bool


@dataclass
class AndOr:
    line: int
    parts: list[Pipeline]
    ops: list[str]
    background: bool = False


@dataclass
class Group:
    line: int
    body: list
    subshell: bool


@dataclass
class If:
    line: int
    branches: list  # (condition list or None, body list)


@dataclass
class Loop:
    line: int
    kind: str
    cond: list | None
    body: list


@dataclass
class Case:
    line: int
    bodies: list


@dataclass
class Function:
    line: int
    name: str
    body: object


@dataclass
class Script:
    body: list
    atoms: list[Atom]
    line: int
    text: str
    powershell: bool = False


# Reading


class _Lexer:
    def __init__(self, text: str, line: int, step: int, depth: int):
        self.text, self.line, self.step, self.depth = text, line, step, depth
        self.at = 0
        self.tokens: list[Token] = []
        self.heredocs: list[str] = []

    def fail(self, what: str) -> ReadError:
        return ReadError(f"Cannot read the shell script: {what}.", self.line)

    def newline(self) -> None:
        self.line += self.step

    def run(self) -> list[Token]:
        text = self.text
        double = 0
        while self.at < len(text):
            char = text[self.at]
            if text.startswith("\\\n", self.at):
                self.at += 2
                self.newline()
            elif char in " \t\r":
                self.at += 1
            elif char == "#":
                while self.at < len(text) and text[self.at] != "\n":
                    self.at += 1
            elif char == "\n":
                self.tokens.append(Token("op", "\n", self.line))
                self.at += 1
                self.newline()
                if self.heredocs:
                    self.skip_heredocs()
            else:
                redirect = REDIRECT.match(text, self.at)
                if redirect and not double:
                    self.at = redirect.end()
                    self.redirect(redirect.group())
                    continue
                operator = next((o for o in OPERATORS if text.startswith(o, self.at)), None)
                if operator and not double:
                    self.tokens.append(Token("op", operator, self.line))
                    self.at += len(operator)
                    continue
                if operator or redirect:
                    value = operator or redirect.group()
                    self.tokens.append(Token("word", value, self.line, value))
                    self.at += len(value)
                    continue
                word = self.word(bool(double))
                double += (word.raw == "[[") - (word.raw == "]]" and double > 0)
                self.tokens.append(word)
        if double:
            raise self.fail("[[ is never closed")
        return self.tokens

    def redirect(self, value: str) -> None:
        mark = value.lstrip("0123456789")
        while self.at < len(self.text) and self.text[self.at] in " \t":
            self.at += 1
        if self.at >= len(self.text) or self.text[self.at] == "\n":
            raise self.fail(f"{mark} has no target")
        target = self.word(False)
        if mark in ("<<", "<<-"):
            self.heredocs.append(target.value)
        self.tokens.append(Token("redirect", mark, self.line, target.value, target.subs))

    def skip_heredocs(self) -> None:
        for end in self.heredocs:
            while True:
                if self.at >= len(self.text):
                    break
                stop = self.text.find("\n", self.at)
                stop = len(self.text) if stop < 0 else stop
                found = self.text[self.at : stop].strip() == end
                self.at = min(stop + 1, len(self.text))
                self.newline()
                if found:
                    break
        self.heredocs = []

    def word(self, in_test: bool) -> Token:
        text, start, line = self.text, self.at, self.line
        value, subs = [], []
        while self.at < len(text):
            char = text[self.at]
            if text.startswith("\\\n", self.at):
                self.at += 2
                self.newline()
            elif char == "\\":
                value.append(text[self.at + 1 : self.at + 2])
                self.at += 2
            elif char == "'":
                stop = text.find("'", self.at + 1)
                if stop < 0:
                    raise self.fail("a quote is never closed")
                piece = text[self.at + 1 : stop]
                value.append(piece)
                self.line += piece.count("\n") * self.step
                self.at = stop + 1
            elif char == '"':
                self.at += 1
                self.quoted(value, subs)
            elif char == "`" or text.startswith("$(", self.at):
                self.substitution(value, subs)
            elif text.startswith("${", self.at):
                self.braces(value)
            elif char.isspace() or char in ";|&<>" or (char in "()" and not in_test):
                break
            else:
                value.append(char)
                self.at += 1
        return Token("word", "".join(value), line, text[start : self.at], subs)

    def quoted(self, value: list, subs: list) -> None:
        text = self.text
        while True:
            if self.at >= len(text):
                raise self.fail("a quote is never closed")
            char = text[self.at]
            if char == '"':
                self.at += 1
                return
            if char == "\\":
                if text[self.at + 1 : self.at + 2] == "\n":
                    self.newline()
                value.append(text[self.at + 1 : self.at + 2])
                self.at += 2
            elif char == "`" or text.startswith("$(", self.at):
                self.substitution(value, subs)
            elif text.startswith("${", self.at):
                self.braces(value)
            else:
                if char == "\n":
                    self.newline()
                value.append(char)
                self.at += 1

    def braces(self, value: list) -> None:
        stop = self.text.find("}", self.at)
        if stop < 0:
            raise self.fail("${ is never closed")
        value.append(self.text[self.at : stop + 1])
        self.at = stop + 1

    def substitution(self, value: list, subs: list) -> None:
        text = self.text
        if text.startswith("$((", self.at):
            stop = text.find("))", self.at)
            if stop < 0:
                raise self.fail("$(( is never closed")
            value.append(text[self.at : stop + 2])
            self.at = stop + 2
            return
        start_line = self.line
        if text[self.at] == "`":
            stop = text.find("`", self.at + 1)
            inner_start = self.at + 1
        else:
            inner_start = self.at + 2
            stop = _closing(text, inner_start)
        if stop < 0:
            raise self.fail("$( is never closed")
        inner = text[inner_start:stop]
        subs.append(parse(inner, start_line, self.step, self.depth + 1))
        value.append(text[self.at : stop + 1])
        self.line += inner.count("\n") * self.step
        self.at = stop + 1


def _closing(text: str, at: int) -> int:
    depth, quote = 1, ""
    while at < len(text):
        char = text[at]
        if char == "\\":
            at += 1
        elif quote:
            quote = "" if char == quote else quote
        elif char in "'\"":
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if not depth:
                return at
        at += 1
    return -1


class _Parser:
    def __init__(self, tokens: list[Token], line: int, step: int, depth: int):
        self.tokens, self.line, self.step, self.depth = tokens, line, step, depth
        self.at = 0
        self.atoms: list[Atom] = []

    def peek(self) -> Token | None:
        return self.tokens[self.at] if self.at < len(self.tokens) else None

    def fail(self, what: str) -> ReadError:
        token = self.peek() or (self.tokens[-1] if self.tokens else None)
        return ReadError(f"Cannot read the shell script: {what}.", token.line if token else self.line)

    def is_op(self, *values: str) -> bool:
        token = self.peek()
        return bool(token and token.kind == "op" and token.value in values)

    def is_word(self, *values: str) -> bool:
        token = self.peek()
        return bool(token and token.kind == "word" and token.raw in values)

    def skip_lines(self) -> None:
        while self.is_op("\n", ";"):
            self.at += 1

    def expect(self, value: str) -> None:
        if not (self.is_word(value) or self.is_op(value)):
            raise self.fail(f"expected {value}")
        self.at += 1

    def list(self, *ends: str) -> list:
        found = []
        while True:
            self.skip_lines()
            token = self.peek()
            if token is None or self.is_op(")", ";;") or (token.kind == "word" and token.raw in RESERVED_END):
                if ends and not (self.is_word(*ends) or self.is_op(*ends)):
                    raise self.fail(f"expected {' or '.join(ends)}")
                if not ends and token is not None:
                    raise self.fail(f"{token.value} stands alone")
                return found
            item = self.and_or()
            if self.is_op("&"):
                item.background = True
                self.at += 1
            found.append(item)

    def and_or(self) -> AndOr:
        first = self.pipeline()
        found = AndOr(first.line, [first], [])
        while self.is_op("&&", "||"):
            found.ops.append(self.tokens[self.at].value)
            self.at += 1
            while self.is_op("\n"):
                self.at += 1
            found.parts.append(self.pipeline())
        return found

    def pipeline(self) -> Pipeline:
        negated = False
        while self.is_word("!", "time"):
            negated ^= self.tokens[self.at].raw == "!"
            self.at += 1
        first = self.command()
        found = Pipeline(first.line, [first], negated)
        while self.is_op("|", "|&"):
            self.at += 1
            while self.is_op("\n"):
                self.at += 1
            found.parts.append(self.command())
        return found

    def command(self):
        token = self.peek()
        if token is None:
            raise self.fail("a command is missing at the end")
        line = token.line
        if self.is_op("("):
            self.at += 1
            body = self.list(")")
            self.at += 1
            return self.after(Group(line, body, True))
        if token.kind == "op":
            raise self.fail(f"{token.value.strip() or 'a line break'} where a command should be")
        if token.raw == "{":
            self.at += 1
            body = self.list("}")
            self.at += 1
            return self.after(Group(line, body, False))
        if token.raw == "if":
            return self.after(self.conditional(line))
        if token.raw in ("while", "until", "for", "select"):
            return self.after(self.loop(line, token.raw))
        if token.raw == "case":
            return self.after(self.case(line))
        if token.raw == "function":
            self.at += 1
        ahead = self.tokens[self.at + 1 : self.at + 3]
        if token.kind == "word" and [t.value for t in ahead if t.kind == "op"] == ["(", ")"]:
            name = self.tokens[self.at].value
            self.at += 3
            while self.is_op("\n"):
                self.at += 1
            return Function(line, name, self.command())
        return self.simple(line)

    def after(self, node):
        while (token := self.peek()) and token.kind == "redirect":
            self.at += 1
        return node

    def conditional(self, line: int) -> If:
        branches = []
        self.at += 1
        while True:
            cond = self.list("then")
            self.expect("then")
            branches.append((cond, self.list("elif", "else", "fi")))
            if self.is_word("elif"):
                self.at += 1
                continue
            if self.is_word("else"):
                self.at += 1
                branches.append((None, self.list("fi")))
            self.expect("fi")
            return If(line, branches)

    def loop(self, line: int, kind: str) -> Loop:
        self.at += 1
        cond = None
        if kind in ("while", "until"):
            cond = self.list("do")
        else:
            while self.peek() and not self.is_op(";", "\n") and not self.is_word("do"):
                self.at += 1
            self.skip_lines()
        self.expect("do")
        body = self.list("done")
        self.expect("done")
        return Loop(line, kind, cond, body)

    def case(self, line: int) -> Case:
        while self.peek() and not self.is_word("in"):
            self.at += 1
        self.expect("in")
        bodies = []
        while True:
            self.skip_lines()
            if self.is_word("esac"):
                self.at += 1
                return Case(line, bodies)
            while self.peek() and not self.is_op(")"):
                self.at += 1
            self.expect(")")
            bodies.append(self.list(";;", "esac"))
            if self.is_op(";;"):
                self.at += 1

    def simple(self, line: int) -> Command:
        words, assigns, files, raw = [], [], [], []
        while token := self.peek():
            if token.kind == "op":
                break
            self.at += 1
            for sub in token.subs:
                self.atoms += sub.atoms
            if token.kind == "redirect":
                raw.append(f"{token.value}{token.raw}")
                if ">" in token.value and not token.raw.isdigit():
                    files.append(token.raw)
                continue
            raw.append(token.raw)
            assign = re.match(r"([A-Za-z_]\w*)\+?=", token.raw)
            if assign and not words:
                value = copy.copy(token)
                value.value = token.value.split("=", 1)[1]
                assigns.append((assign.group(1), value))
            else:
                words.append(token)
        if not (words or assigns or raw):
            raise self.fail("a command is missing")
        argv = tuple(w.value for w in words)
        atom = Atom(line, " ".join(raw), argv)
        self.atoms.append(atom)
        found = Command(line, words, assigns, atom, files)
        self.nested(found, argv, line)
        return found

    def nested(self, command: Command, argv: tuple[str, ...], line: int) -> None:
        """bash -c 'script' is a script of its own with its own rules."""
        if not argv or argv[0].rsplit("/", 1)[-1] not in ("bash", "sh") or len(argv) < 3:
            return
        errexit = pipefail = False
        for i, word in enumerate(argv[1:-1], 1):
            if word == "pipefail":
                pipefail = True
            elif re.fullmatch(r"-[a-z]+", word):
                errexit |= "e" in word
                if "c" in word:
                    command.inner = parse(argv[i + 1], line, 0, self.depth + 1)
                    command.inner_mode = Mode(errexit, pipefail)
                    self.atoms += command.inner.atoms
                    return


def parse(text: str, line: int, step: int = 1, depth: int = 0) -> Script:
    """`line` is where the first character stands in the file, `step` is 0 when the file folds lines together."""
    if depth > MOST_DEPTH:
        raise ReadError("The shell script is nested too deeply.", line)
    parser = _Parser(_Lexer(text, line, step, depth).run(), line, step, depth)
    body = parser.list()
    return Script(body, parser.atoms, line, text)


CMDLET = re.compile(r"^(?:[A-Z][A-Za-z]+-[A-Za-z]+|\$|\}|\{|#|if\b|else\b|foreach\b|param\b|throw\b|exit\b|try\b|catch\b)")


def parse_powershell(text: str, line: int, step: int = 1) -> Script:
    atoms, body = [], []
    for offset, raw in enumerate(text.replace("`\n", "  ").split("\n")):
        words = raw.split("#")[0].strip()
        if words:
            atom = Atom(line + offset * step, words, tuple(w.strip("'\"") for w in words.lstrip("& ").split()))
            if atom.argv:
                atoms.append(atom)
                body.append(atom)
    return Script(body, atoms, line, text, True)


# Working out the statuses

MAYBE = "maybe"  # nobody can tell, and it has nothing to do with the drill


@dataclass
class _State:
    errexit: bool
    pipefail: bool
    alive: bool | None = True
    ended: object = None
    last: object = 0
    names: dict = field(default_factory=dict)
    functions: dict = field(default_factory=dict)
    red: bool = False  # `last` is the failure of the drilled command
    calls: int = 0


class _Shell:
    def __init__(self, run: Run):
        self.run = run
        self.loss: tuple | None = None

    def lose(self, kind: str, line: int, text: str) -> None:
        if self.loss is None:
            self.loss = (kind, line, text)

    def tainted(self, text: str) -> bool:
        return any(re.search(rf"(?<![\w.-]){re.escape(t)}(?![\w-])", text) for t in self.run.taint)

    def list(self, body: list, st: _State, soft: bool = False):
        if not body:
            return 0
        st.red = False
        status = 0
        for index, item in enumerate(body):
            if st.alive is False:
                break
            if item.background:
                aside = copy.copy(st)
                self.and_or(item, aside, soft)
                if aside.red:
                    self.lose("background", item.line, "The command runs in the background: nobody waits for its result.")
                status, st.red = 0, False
            else:
                status = self.and_or(item, st, soft)
            if st.alive is False:
                break
            st.last = 0 if status == MAYBE else status
            if st.red and index + 1 < len(body) and st.alive:
                following = body[index + 1]
                if not self._reads_status(following):
                    self.lose("next", item.line, f"The script goes on with `{_short(following)}`, and the step ends "
                                                 "with the result of its last command.")  # fmt: skip
        return status

    @staticmethod
    def _reads_status(item: AndOr) -> bool:
        first = item.parts[0].parts[0]
        if isinstance(first, If):
            first = first.branches[0][0][0].parts[0].parts[0] if first.branches[0][0] else first
        return isinstance(first, Command) and "$?" in first.atom.text

    def and_or(self, item: AndOr, st: _State, soft: bool):
        status = 0
        for index, pipe in enumerate(item.parts):
            final = index == len(item.parts) - 1
            if index:
                op = item.ops[index - 1]
                st.last = status if status != MAYBE else 0
                if status in (None, MAYBE):
                    return self.fork(st, [lambda s, i=index: self._rest(item, i, s, soft), lambda s: 0],
                                     status is None, item.line)  # fmt: skip
                if (op == "&&") != (status == 0):
                    continue
                if op == "||" and st.red:
                    status = self.pipeline(pipe, st, soft or not final)
                    if st.alive is not False and status == 0:
                        self.lose("or", pipe.line, f"`|| {_short(pipe)}` turns the failure into a success.")
                        st.red = False
                    self._errexit(st, status, final and not pipe.negated and not soft)
                    continue
            status = self.pipeline(pipe, st, soft or not final or pipe.negated)
            if st.alive is False:
                return status
            self._errexit(st, status, final and not pipe.negated and not soft)
        return status

    def _rest(self, item: AndOr, index: int, st: _State, soft: bool):
        rest = AndOr(item.line, item.parts[index:], item.ops[index:])
        return self.and_or(rest, st, soft)

    @staticmethod
    def _errexit(st: _State, status, applies: bool) -> None:
        if applies and st.errexit and st.alive is not False:
            if status is None:
                st.alive = None
            elif status == 1:
                st.alive, st.ended = False, 1

    def fork(self, st: _State, choices: list, doubtful: bool, line: int):
        """Follow each branch of a condition nobody can work out, and keep what they agree on.

        An ordinary guard that ends the script is taken as not met, because a drill asks about one failure only.
        A guard that reads the report of the failed scan is left open.
        """
        ends = []
        run = self.run
        base_ran, base_loss, base_red = dict(run.ran), self.loss, st.red
        for choice in choices:
            branch = copy.copy(st)
            branch.names, branch.functions = dict(st.names), dict(st.functions)
            run.ran, self.loss = dict(base_ran), base_loss
            branch.red = base_red
            status = choice(branch)
            ends.append((branch, 0 if status == MAYBE else status, run.ran, self.loss))
        dead = [e for e in ends if e[0].alive is False and e[0].ended != 0]
        if dead and len(dead) < len(ends):
            if doubtful:
                run.doubt(line, "This line reads the scan's report and may stop the release itself.")
            else:
                ends = [e for e in ends if e not in dead]
        ran = {}
        for key in set().union(*(e[2] for e in ends)):
            values = [e[2].get(key, False) for e in ends]
            ran[key] = True if all(v is True for v in values) else (False if all(v is False for v in values) else None)
        run.ran = ran
        self.loss = next((e[3] for e in ends if e[3]), None)
        first = ends[0][0]
        alive = [e[0].alive for e in ends]
        st.alive = alive[0] if len(set(alive)) == 1 else None
        ended = {e[0].ended for e in ends}
        st.ended = first.ended if len(ended) == 1 else None
        st.names, st.functions = first.names, first.functions
        st.errexit, st.pipefail = first.errexit, first.pipefail
        st.red = any(e[0].red for e in ends)
        statuses = {e[1] for e in ends}
        return ends[0][1] if len(statuses) == 1 else None if doubtful or st.red or 1 in statuses else 0

    def pipeline(self, pipe: Pipeline, st: _State, soft: bool):
        single = len(pipe.parts) == 1
        statuses, red_at = [], None
        for index, part in enumerate(pipe.parts):
            if single:
                status = self.command(part, st, soft)
            else:
                inner = copy.copy(st)
                status = self.command(part, inner, soft)
                if inner.alive is False:
                    status = inner.ended
                elif inner.alive is None:
                    status = None
                st.red = inner.red
            if st.red and status == 1:
                red_at = index
            statuses.append(status)
        if single:
            status = statuses[0]
        else:
            status = statuses[-1]
            if st.pipefail and any(s == 1 for s in statuses):
                status = 1
            elif st.pipefail and None in statuses:
                status = None
            st.red = red_at is not None and status == 1
            if red_at is not None and status != 1:
                last = _short(pipe.parts[-1])
                self.lose("pipe", pipe.line, f"The pipe ends with the result of `{last}`, because this shell runs "
                                             "without pipefail.")  # fmt: skip
        if pipe.negated and st.alive is not False:
            if status in (0, 1):
                if st.red:
                    self.lose("negated", pipe.line, "`!` turns the failure into a success.")
                    st.red = False
                return 1 - status
        return status

    def command(self, node, st: _State, soft: bool):
        if isinstance(node, Command):
            return self.simple(node, st, soft)
        if isinstance(node, Group):
            if not node.subshell:
                return self.list(node.body, st, soft)
            inner = copy.copy(st)
            inner.names = dict(st.names)
            status = self.list(node.body, inner, soft)
            st.red = inner.red
            if inner.alive is False:
                st.red = inner.ended == 1 and self.run.fired
                return inner.ended
            return status if inner.alive else None
        if isinstance(node, If):
            return self.conditional(node, 0, st, soft)
        if isinstance(node, Loop):
            if node.cond is not None:
                status = self.list(node.cond, st, True)
                if st.alive is False:
                    return status
                if st.red:
                    self.lose("if", node.line, f"`{node.kind}` only asks for the result and goes on.")
                    st.red = False
                if node.kind == "until" and status == 0:
                    return 0
            return self.list(node.body, st, soft)
        if isinstance(node, Case):
            if len(node.bodies) == 0:
                return 0
            red = [b for b in node.bodies if self._holds_probe(b)]
            choices = red or node.bodies
            if len(choices) == 1:
                return self.list(choices[0], st, soft)
            return self.fork(st, [lambda s, b=b: self.list(b, s, soft) for b in choices], False, node.line)
        if isinstance(node, Function):
            st.functions[node.name] = node.body
            return 0
        raise AssertionError(node)

    def _holds_probe(self, body: list) -> bool:
        probe = self.run.probe
        return bool(probe and probe.atom) and any(a.id == probe.atom for a in _atoms(body))

    def conditional(self, node: If, index: int, st: _State, soft: bool):
        if index == len(node.branches):
            return 0
        cond, body = node.branches[index]
        if cond is None:
            return self.list(body, st, soft)
        status = self.list(cond, st, True)
        if st.alive is False:
            return status
        red = st.red
        if status == 0 and not red and not _certain(cond) and not self._holds_probe(cond):
            status = MAYBE
        if status in (None, MAYBE):
            st.red = False
            return self.fork(st, [lambda s: self.list(body, s, soft),
                                  lambda s: self.conditional(node, index + 1, s, soft)],
                             status is None, node.line)  # fmt: skip
        if status == 0:
            result = self.list(body, st, soft)
        else:
            result = self.conditional(node, index + 1, st, soft)
        fired_here = red or (self.run.fired and any(self._holds_probe(c) for c, _ in node.branches if c))
        if fired_here and st.alive is not False and result == 0:
            self.lose("if", node.line, "`if` only asks for the result, and no branch ends the script.")
            st.red = False
        elif st.alive is False and st.ended == 1 and self.run.fired:
            st.red = True
        return result

    def simple(self, node: Command, st: _State, soft: bool):
        run, words = self.run, node.atom.argv
        run.mark(node.atom, st.alive)
        text = node.atom.text
        inner_red = False
        for token in [t for _, t in node.assigns] + node.words:
            for sub in token.subs:
                inner = _State(False, st.pipefail, names=dict(st.names), functions=st.functions)
                self.list(sub.body, inner, True)
                inner_red |= inner.red or (inner.alive is False and inner.ended == 1 and run.fired)
        st.red = False
        for name, value in node.assigns:
            if value.value in ("$?", "${?}"):
                st.names[name] = st.last
            elif value.value.isdigit():
                st.names[name] = int(value.value)
            else:
                st.names.pop(name, None)
            if run.fired and self.tainted(value.value):
                run.taint |= {f"${name}", f"${{{name}}}"}
        if not words:
            if inner_red:
                st.red = True
                return 1
            return 0
        if inner_red:
            self.lose("substitution", node.line, f"`{words[0]}` hides the result of the command inside $( ).")
        if run.probe and run.probe.atom == node.atom.id:
            return self.fire(node, st)
        name = words[0].rsplit("/", 1)[-1]
        if node.inner:
            inner = _State(node.inner_mode.errexit, node.inner_mode.pipefail)
            inner_loss_before = self.loss
            status = self.list(node.inner.body, inner)
            status = inner.ended if inner.alive is False else status if inner.alive else None
            st.red = status == 1 and run.fired and self.loss is inner_loss_before
            return status
        if name in st.functions and st.calls < 20:
            st.calls += 1
            status = self.command(st.functions[name], st, soft)
            return status
        if name in (":", "true"):
            return 0
        if name == "false":
            return 1
        if name in ("exit", "return"):
            value = words[1] if len(words) > 1 else "$?"
            status = self.value(value, st)
            if status is None and not self.tainted(value):
                status = 0
            if status is None:
                run.doubt(node.line, "This line ends the script with a value taken from the scan's report.")
            status = None if status is None else min(abs(status) if isinstance(status, int) else 1, 1)
            st.alive, st.ended = False, status
            st.red = status == 1 and run.fired
            return status
        if name == "set":
            self.options(words[1:], st)
            return 0
        if name in ("[", "test", "[["):
            known = self.compare([w for w in words if w not in ("[", "]", "[[", "]]", "test")], st)
            if known is not None:
                return known
        if run.fired and name not in CARRIERS and self.tainted(text):
            run.doubt(node.line, f"`{_cut(text)}` reads the scan's report and may stop the release itself.")
            return None
        if name in QUERIES:
            return MAYBE
        if name == "exec":
            st.alive, st.ended = False, 0
        return 0

    def fire(self, node: Command, st: _State):
        run = self.run
        run.fired = True
        run.taint |= {f for f in node.files if f != "/dev/null"}
        run.taint |= {w for w in node.atom.argv if REPORT.match(w)}
        run.taint |= {w.split("=", 1)[1] for w in node.atom.argv if "=" in w and REPORT.match(w.split("=", 1)[1])}
        if run.probe.stops is False:
            self.lose("tool", node.line, run.probe.why)
            return 0
        st.red = True
        if node.atom.argv[0] == "exec":
            st.alive, st.ended = False, 1
        return 1 if run.probe.stops else None

    def value(self, word: str, st: _State):
        word = word.strip("\"'")
        if word in ("$?", "${?}"):
            return st.last if st.last != MAYBE else 0
        if re.fullmatch(r"-?\d{1,6}", word):
            return int(word)
        name = re.fullmatch(r"\$\{?([A-Za-z_]\w*)(?::-0)?\}?", word)
        return st.names.get(name.group(1)) if name else None

    def compare(self, words: list[str], st: _State):
        if len(words) != 3:
            return None
        a, b = self.value(words[0], st), self.value(words[2], st)
        if not isinstance(a, int) or not isinstance(b, int):
            return None
        table = {"-eq": a == b, "-ne": a != b, "==": a == b, "=": a == b, "!=": a != b, "-gt": a > b, "-ge": a >= b,
                 "-lt": a < b, "-le": a <= b}  # fmt: skip
        return None if words[1] not in table else int(not table[words[1]])

    @staticmethod
    def options(words: tuple[str, ...], st: _State) -> None:
        on = True
        for word in words:
            if re.fullmatch(r"[-+][a-zA-Z]+", word):
                on = word[0] == "-"
                if "e" in word:
                    st.errexit = on
            elif word == "errexit":
                st.errexit = on
            elif word == "pipefail":
                st.pipefail = on


def _certain(cond: list) -> bool:
    """A condition such as `if true` or a comparison of known numbers, not one that asks the outside world."""
    if len(cond) != 1 or len(cond[0].parts) != 1 or len(cond[0].parts[0].parts) != 1:
        return False
    only = cond[0].parts[0].parts[0]
    return isinstance(only, Command) and only.atom.argv[:1] in ((":",), ("true",), ("[",), ("test",), ("[[",))


def _atoms(node) -> list[Atom]:
    if isinstance(node, list):
        return [a for n in node for a in _atoms(n)]
    if isinstance(node, Command):
        tokens = [t for _, t in node.assigns] + node.words
        return [node.atom] + [a for t in tokens for s in t.subs for a in s.atoms] + (
            node.inner.atoms if node.inner else [])  # fmt: skip
    if isinstance(node, (AndOr, Pipeline)):
        return _atoms(node.parts)
    if isinstance(node, If):
        return [a for c, b in node.branches for a in _atoms(c or []) + _atoms(b)]
    if isinstance(node, Loop):
        return _atoms(node.cond or []) + _atoms(node.body)
    if isinstance(node, Case):
        return _atoms(node.bodies)
    return _atoms(node.body)


def _cut(text: str, most: int = 48) -> str:
    text = " ".join(text.split())
    return text if len(text) <= most else text[: most - 1] + "…"


def _short(node) -> str:
    found = _atoms(node)
    return _cut(found[0].text) if found else "the next command"


def execute(script: Script, mode: Mode, run: Run):
    """The status the script ends with: 0, 1, or None when the file does not say."""
    if script.powershell:
        return _powershell(script, run)
    shell = _Shell(run)
    st = _State(mode.errexit, mode.pipefail)
    fired_before = run.fired
    status = shell.list(script.body, st)
    if st.alive is False:
        status = st.ended
    elif st.alive is None:
        status = None if status == 0 or status is None else status
    if run.fired and not fired_before and status != 1 and shell.loss:
        kind, line, text = shell.loss
        run.lose(kind, "tool" if kind == "tool" else "shell", line, text)
    return 0 if status == MAYBE else status


def _powershell(script: Script, run: Run):
    red = None
    for atom in script.body:
        run.mark(atom)
        if run.probe and run.probe.atom == atom.id:
            run.fired = True
            if run.probe.stops is False:
                run.lose("tool", "tool", atom.line, run.probe.why)
                return 0
            red = atom
        elif red:
            if "$LASTEXITCODE" in atom.text:
                if re.search(r"\b(?:exit|throw)\b", atom.text):
                    return 1
                run.doubt(atom.line, "This line reads $LASTEXITCODE. The tool does not follow PowerShell blocks.")
                return None
            if not CMDLET.match(atom.text):
                run.lose("next", "shell", red.line, f"The script goes on with `{_cut(atom.text)}`, and the step ends "
                                                    "with the result of its last command.")  # fmt: skip
                return 0
    return 1 if red else 0

"""Translate a narrow invalid braced-list index into the model's own C++ table."""
import re


INTEGER_LIMIT_MACROS = frozenset(('CHAR_BIT CHAR_MIN CHAR_MAX SCHAR_MIN SCHAR_MAX UCHAR_MAX '
    'SHRT_MIN SHRT_MAX USHRT_MAX INT_MIN INT_MAX UINT_MAX LONG_MIN LONG_MAX ULONG_MAX '
    'LLONG_MIN LLONG_MAX ULLONG_MAX').split())


def add_standard_limit_header(source: str, diagnostics: str) -> tuple[str, list[str]]:
    """Complete the two supported headers from actual source compiler diagnostics.

    Collect limit macros and std::min/max together before using one repair slot.
    Keep the original program unchanged after the includes; this supplies
    declarations, not bounds, arithmetic, or functional correctness.
    """
    macros = set(re.findall(r"solution\.cpp:\d+:\d+: error: use of undeclared identifier '([A-Z_]+)'", diagnostics))
    macros &= INTEGER_LIMIT_MACROS
    functions = set(re.findall(r"solution\.cpp:\d+:\d+: error: no member named '(min|max)' in namespace 'std'", diagnostics))
    functions.update(re.findall(
        r"solution\.cpp:\d+:\d+: error: use of undeclared identifier 'std'\r?\n"
        r"(?:Related context:\r?\n)?[^\n]*\bstd::(min|max)\s*(?:<|\()", diagnostics))
    headers, names = [], []
    if macros and not re.search(r'#\s*include\s*[<"](?:climits|limits\.h)[>"]', source):
        headers.append('climits')
        names.extend(macros)
    if functions and not re.search(r'#\s*include\s*[<"]algorithm[>"]', source):
        headers.append('algorithm')
        names.extend('std::' + name for name in functions)
    return ''.join('#include <' + header + '>\n' for header in headers) + source, sorted(names)


NON_CODE = re.compile(
    r'//[^\n]*|/\*[\s\S]*?\*/|R"(?P<delimiter>[^ ()\\\t\r\n]{0,16})\([\s\S]*?\)(?P=delimiter)"'
    r'|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\''
    r'|^[ \t]*\#(?:[^\n]*\\\r?\n)*[^\n]*', re.M)
DECIMAL = r'(?:0|[1-9]\d*)'
LITERAL_INDEX = re.compile(
    r'\{(?P<values>\s*' + DECIMAL + r'(?:\s*,\s*' + DECIMAL + r')+\s*,?\s*)\}'
    r'\s*\[(?P<index>\s*(?:[A-Za-z_]\w*(?:\s*%\s*' + DECIMAL + r')?|' + DECIMAL + r')\s*)\]')


def normalize_literal_index(source: str) -> tuple[str, list[dict]]:
    """Lift only bare decimal-int lists with a simple index; preserve all model values.

    Typed C++ aggregates, strings/comments, macros and other expression forms are
    left unchanged. This fixes syntax only, not table contents or index bounds.
    """
    masked = NON_CODE.sub(lambda m: re.sub(r'[^\n]', ' ', m.group()), source)
    matches = []
    for match in LITERAL_INDEX.finditer(masked):
        prefix = masked[:match.start()].rstrip()
        if prefix and (prefix[-1].isalnum() or prefix[-1] in '_>)]}'):
            continue
        values = match.group('values')
        if any(int(value) > 2147483647 for value in re.findall(r'\d+', values)):
            continue
        matches.append(match)
    if not matches:
        return source, []
    namespace = 'hls_agent_literal_data'
    while re.search(r'\b' + namespace + r'\b', masked):
        namespace += '_'
    tables, events = [], []
    result = source
    for index, match in reversed(list(enumerate(matches))):
        values = source[match.start('values'):match.end('values')]
        subscript = source[match.start('index'):match.end('index')]
        name = f'table_{index}'
        tables.append(f'static const int {name}[] = {{{values}}};')
        replacement = f'{namespace}::{name}[{subscript}]'
        result = result[:match.start()] + replacement + result[match.end():]
        events.append({'original': source[match.start():match.end()], 'replacement': replacement,
                       'original_line': source.count('\n', 0, match.start()) + 1})
    declarations = '\n'.join(reversed(tables))
    return f'namespace {namespace} {{\n{declarations}\n}}\n' + result, list(reversed(events))

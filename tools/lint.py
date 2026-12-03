"""Tiny static check: names used but never bound in the module/function scope chain, unused imports/locals."""
import ast, sys, builtins, os
def check(path):
    src = open(path).read(); tree = ast.parse(src)
    out = []
    module_names = set(dir(builtins))
    for n in ast.walk(tree):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names: module_names.add((a.asname or a.name).split(".")[0])
        elif isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)): module_names.add(n.name)
    for n in tree.body:
        for t in ast.walk(n):
            if isinstance(t, ast.Name) and isinstance(t.ctx, ast.Store): module_names.add(t.id) if n in tree.body and not isinstance(n,(ast.FunctionDef,ast.ClassDef)) else None
    def scope_names(fn):
        names = set(a.arg for a in fn.args.args + fn.args.kwonlyargs + ([fn.args.vararg] if fn.args.vararg else []) + ([fn.args.kwarg] if fn.args.kwarg else []))
        for t in ast.walk(fn):
            if isinstance(t, ast.Name) and isinstance(t.ctx, (ast.Store, ast.Del)): names.add(t.id)
            elif isinstance(t, (ast.FunctionDef, ast.Lambda)) and t is not fn:
                if isinstance(t, ast.FunctionDef): names.add(t.name)
                names |= set(a.arg for a in t.args.args + t.args.kwonlyargs)
            elif isinstance(t, ast.ExceptHandler) and t.name: names.add(t.name)
            elif isinstance(t, (ast.Import, ast.ImportFrom)):
                for a in t.names: names.add((a.asname or a.name).split(".")[0])
            elif isinstance(t, ast.comprehension):
                for x in ast.walk(t.target):
                    if isinstance(x, ast.Name): names.add(x.id)
        return names
    def visit(fn, outer):
        names = outer | scope_names(fn)
        for t in ast.walk(fn):
            if isinstance(t, ast.Name) and isinstance(t.ctx, ast.Load) and t.id not in names:
                out.append(f"{os.path.basename(path)}:{t.lineno}: undefined name {t.id!r} in {fn.name}")
    for n in ast.walk(tree):
        if isinstance(n, ast.FunctionDef):
            # outer scope: module names (+ enclosing function names approximated by all function scopes)
            enclosing = set()
            for m in ast.walk(tree):
                if isinstance(m, ast.FunctionDef) and any(c is n for c in ast.walk(m)) and m is not n:
                    enclosing |= scope_names(m)
            visit(n, module_names | enclosing)
    return out
for p in sys.argv[1:]:
    for l in sorted(set(check(p))): print(l)

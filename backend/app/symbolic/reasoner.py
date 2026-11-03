"""Z3 consistency reasoner.

Every asserted fact becomes a soft constraint `slot == value` guarded by a
selector literal; the ontology's axioms are hard constraints. If the whole set
is satisfiable the document is consistent (with respect to what was
extracted). Otherwise:

1. **Conflicts.** Every *minimal unsatisfiable subset* (MUS) of facts is a set
   of statements in the document that cannot all be true at once. MUSes are
   enumerated with MARCO (Liffiton et al. 2016).
2. **Diagnosis.** One wrong number usually produces many MUSes (the stated
   subtotal and the sum of line items are two routes to the same clash). Per
   Reiter's theory of diagnosis, a minimum hitting set of the MUSes is the
   smallest set of facts whose being wrong explains every conflict. Each
   reported inconsistency is one such suspect fact, with its smallest MUS as
   evidence.
3. **Repair.** With the suspect removed, the solver computes the value the
   other facts imply for it ("if the line items are right, the total on L14
   should be 1,190.00").
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

import z3

from .facts import Fact, format_value
from .ontology import Axiom, build_axioms

KIND_PRIORITY = ("semantic", "count", "temporal", "arithmetic")

# Values a document computes from others. Between equally small diagnoses,
# blame these first: calculation errors surface in results, and a result has
# a well-defined corrected value.
DERIVED_ATTRIBUTES = {"amount", "subtotal", "tax_amount", "total_amount", "balance_due", "due_date"}


@dataclass
class Conflict:
    kind: str  # arithmetic | temporal | count | value_conflict | semantic
    facts: list[Fact]  # evidence: a minimal unsatisfiable subset
    axioms: list[Axiom]  # axioms that MUS needs to be unsatisfiable
    suspect: Fact  # fact the diagnosis blames
    expected: str | None  # value the suspect should have, if determined
    supporting_conflicts: int = 1  # number of MUSes explained by this suspect

    @property
    def lines(self) -> list[int]:
        return sorted({n for f in self.facts for n in f.lines})

    def message(self) -> str:
        s = self.suspect
        where = ", ".join(f"L{n}" for n in s.lines)
        others = [f for f in self.facts if f.key != s.key]
        other_desc = "; ".join(f.describe() for f in others)

        if not self.axioms:
            msg = (
                f"{s.entity}.{s.attribute} is stated as {s.display_value()} on {where} "
                f"but as {', '.join(f.display_value() for f in others)} elsewhere ({other_desc})."
            )
        else:
            rules = "; ".join(a.description for a in self.axioms)
            msg = f"{where} states {s.entity}.{s.attribute} = {s.display_value()}, which violates [{rules}]"
            msg += f" given {other_desc}." if other_desc else "."
            if self.expected is not None:
                msg += f" Consistent value would be {self.expected}."
        return msg


class _Vars:
    def __init__(self, types: dict[tuple[str, str], str]) -> None:
        self._vars: dict[tuple[str, str], z3.ExprRef] = {}
        self.types = types

    def __call__(self, entity: str, attribute: str) -> z3.ExprRef:
        slot = (entity, attribute)
        if slot not in self._vars:
            name = f"{entity}.{attribute}"
            vtype = self.types.get(slot, "money")
            if vtype in {"date", "days"}:
                self._vars[slot] = z3.Int(name)
            elif vtype in {"id", "currency", "text"}:
                self._vars[slot] = z3.String(name)
            elif vtype == "boolean":
                self._vars[slot] = z3.Bool(name)
            else:
                self._vars[slot] = z3.Real(name)
        return self._vars[slot]


def _literal(value, value_type: str) -> z3.ExprRef:
    if value_type == "date":
        return z3.IntVal(value.toordinal())
    if value_type == "days":
        return z3.IntVal(int(value))
    if value_type in {"id", "currency", "text"}:
        return z3.StringVal(str(value))
    if value_type == "boolean":
        return z3.BoolVal(bool(value))
    return z3.RealVal(repr(round(float(value), 4)))


def _is_value(expr: z3.ExprRef) -> bool:
    return (
        z3.is_int_value(expr)
        or z3.is_rational_value(expr)
        or z3.is_string_value(expr)
        or z3.is_true(expr)
        or z3.is_false(expr)
    )


def _from_model(expr: z3.ExprRef, value_type: str) -> str:
    if value_type == "date":
        return dt.date.fromordinal(expr.as_long()).isoformat()
    if value_type == "days":
        return format_value(expr.as_long(), "days")
    if value_type in {"id", "currency", "text"}:
        return expr.as_string()
    if value_type == "boolean":
        return format_value(z3.is_true(expr), "boolean")
    frac = expr.as_fraction()
    value = float(frac.numerator) / float(frac.denominator)
    if value_type == "number":
        value = round(value, 4)
    return format_value(value, value_type)


class _GuardedSolver:
    """Axioms as hard constraints, each fact behind a selector literal."""

    def __init__(self, facts: list[Fact], types: dict, tol: str, timeout_ms: int) -> None:
        self.var = _Vars(types)
        self.axioms = build_axioms(self.var, {f.slot for f in facts}, tol)
        self.solver = z3.Solver()
        self.solver.set("timeout", timeout_ms)
        for ax in self.axioms:
            self.solver.add(ax.constraint)
        self.selectors: dict[str, z3.BoolRef] = {}
        for f in facts:
            sel = z3.Bool(f"sel:{f.key}")
            self.selectors[f.key] = sel
            self.solver.add(z3.Implies(sel, self.var(*f.slot) == _literal(f.value, f.value_type)))
        self.sel_to_key = {str(s): k for k, s in self.selectors.items()}

    def check(self, keys) -> z3.CheckSatResult:
        return self.solver.check([self.selectors[k] for k in keys])


class Reasoner:
    def __init__(self, facts: list[Fact], *, timeout_ms: int = 10_000) -> None:
        asserted = [f for f in facts if f.asserted]
        # A slot gets the type of its first fact; later facts of another type
        # for the same slot (rare extractor noise) are left out of the solver.
        types: dict[tuple[str, str], str] = {}
        for f in asserted:
            types.setdefault(f.slot, f.value_type)
        self.facts = [f for f in asserted if types[f.slot] == f.value_type]
        self.by_key = {f.key: f for f in self.facts}

        self.main = _GuardedSolver(self.facts, types, "0.011", timeout_ms)
        # Exact arithmetic for computing repair values (no rounding slack).
        self.exact = _GuardedSolver(self.facts, types, "0", timeout_ms)
        self.axioms = self.main.axioms

    # -- primitive checks ---------------------------------------------------

    def _sat(self, keys: list[str]) -> bool:
        # `unknown` (timeout) is treated as satisfiable: never report a
        # contradiction the solver could not prove.
        return self.main.check(keys) != z3.unsat

    def _core(self) -> list[str]:
        return [self.main.sel_to_key[str(c)] for c in self.main.solver.unsat_core()]

    def _shrink(self, keys: list[str]) -> list[str]:
        self._sat(keys)
        mus = self._core()
        i = 0
        while i < len(mus):
            trial = mus[:i] + mus[i + 1 :]
            if self._sat(trial):
                i += 1
            else:
                mus = self._core()
                i = 0
        return mus

    def _grow(self, keys: list[str]) -> list[str]:
        current = list(keys)
        for k in self.by_key:
            if k not in current and self._sat(current + [k]):
                current.append(k)
        return current

    # -- MUS enumeration (MARCO) -------------------------------------------

    def enumerate_muses(self, limit: int = 200, max_iterations: int = 1000) -> list[list[str]]:
        keys = list(self.by_key)
        if not keys or self._sat(keys):
            return []

        map_solver = z3.Solver()
        mvars = {k: z3.Bool(f"map:{k}") for k in keys}
        muses: list[list[str]] = []
        for _ in range(max_iterations):
            if len(muses) >= limit or map_solver.check() != z3.sat:
                break
            model = map_solver.model()
            seed = [k for k in keys if not z3.is_false(model.eval(mvars[k], model_completion=False))]
            if self._sat(seed):
                mss = set(self._grow(seed))
                map_solver.add(z3.Or([mvars[k] for k in keys if k not in mss] or [z3.BoolVal(False)]))
            else:
                mus = self._shrink(seed)
                muses.append(mus)
                map_solver.add(z3.Or([z3.Not(mvars[k]) for k in mus]))
        return muses

    # -- diagnosis ----------------------------------------------------------

    def diagnose(self, muses: list[list[str]]) -> list[str]:
        """Minimum-cardinality hitting set of the MUSes (ties: prefer derived values)."""
        opt = z3.Optimize()
        hit = {k: z3.Bool(f"hit:{k}") for mus in muses for k in mus}
        for mus in muses:
            opt.add(z3.Or([hit[k] for k in mus]))
        # Weights 10 vs 11: never trades cardinality for the tie-break.
        weight = {k: 10 if self.by_key[k].attribute in DERIVED_ATTRIBUTES else 11 for k in hit}
        opt.minimize(z3.Sum([z3.If(h, weight[k], 0) for k, h in hit.items()]))
        opt.check()
        model = opt.model()
        return [k for k, h in hit.items() if z3.is_true(model.eval(h, model_completion=True))]

    def find_conflicts(self, max_conflicts: int = 25) -> list[Conflict]:
        muses = self.enumerate_muses()
        if not muses:
            return []
        suspects = self.diagnose(muses)

        groups: dict[str, list[list[str]]] = {}
        for mus in muses:
            # attribute each MUS to the suspect it contains (first, by key order)
            owner = next(k for k in suspects if k in mus)
            groups.setdefault(owner, []).append(mus)

        conflicts = [
            self._explain(min(ms, key=len), suspect, suspects, len(ms)) for suspect, ms in groups.items()
        ]
        conflicts.sort(key=lambda c: (c.lines[:1], c.kind))
        return conflicts[:max_conflicts]

    def _explain(self, mus: list[str], suspect_key: str, suspects: list[str], n_supporting: int) -> Conflict:
        facts = sorted((self.by_key[k] for k in mus), key=lambda f: (f.lines[:1], f.key))
        suspect = self.by_key[suspect_key]
        axioms = self._needed_axioms(facts)

        if not axioms:
            kind = "semantic" if suspect.value_type == "boolean" else "value_conflict"
        else:
            kinds = {a.kind for a in axioms}
            kind = next(k for k in KIND_PRIORITY if k in kinds)

        return Conflict(
            kind=kind,
            facts=facts,
            axioms=axioms,
            suspect=suspect,
            expected=self._repair(suspect, suspects),
            supporting_conflicts=n_supporting,
        )

    def _bounded_repair(self, suspect: Fact, trusted: list[str]) -> str | None:
        """Report a repair if, within rounding tolerance, the trusted facts pin the
        suspect's numeric value to a range of a few cents."""
        if suspect.value_type not in {"money", "number", "percent"}:
            return None
        slot = self.main.var(*suspect.slot)
        bounds = []
        for maximize in (False, True):
            opt = z3.Optimize()
            opt.set("timeout", 2_000)
            for ax in self.main.axioms:
                opt.add(ax.constraint)
            for k in trusted:
                f = self.by_key[k]
                opt.add(self.main.var(*f.slot) == _literal(f.value, f.value_type))
            opt.maximize(slot) if maximize else opt.minimize(slot)
            if opt.check() != z3.sat:
                return None
            bound = _rational(opt.model().eval(slot, model_completion=True))
            if bound is None:
                return None
            bounds.append(bound)
        lo, hi = bounds
        if hi - lo > 0.05:
            return None
        expected = format_value(round((lo + hi) / 2, 2), suspect.value_type)
        return expected if expected != suspect.display_value() else None

    def _needed_axioms(self, facts: list[Fact]) -> list[Axiom]:
        s = z3.Solver()
        ax_sel: dict[str, Axiom] = {}
        for i, ax in enumerate(self.axioms):
            b = z3.Bool(f"ax:{i}")
            ax_sel[str(b)] = ax
            s.add(z3.Implies(b, ax.constraint))
        for f in facts:
            s.add(self.main.var(*f.slot) == _literal(f.value, f.value_type))
        needed = list(ax_sel)
        if s.check([z3.Bool(n) for n in needed]) != z3.unsat:
            return []
        needed = [str(c) for c in s.unsat_core()]
        i = 0
        while i < len(needed):
            trial = needed[:i] + needed[i + 1 :]
            if s.check([z3.Bool(n) for n in trial]) == z3.unsat:
                needed = trial
            else:
                i += 1
        return [ax_sel[n] for n in needed]

    def _repair(self, suspect: Fact, suspects: list[str]) -> str | None:
        """Value the suspect's slot takes when every non-suspect fact holds."""
        trusted = [k for k in self.by_key if k not in suspects]
        gs = self.exact
        if gs.check(trusted) != z3.sat:
            # Exact arithmetic fails when the document rounds (e.g. VAT to the
            # cent); fall back to the range the rounding tolerance allows.
            return self._bounded_repair(suspect, trusted)
        slot = gs.var(*suspect.slot)
        val = gs.solver.model().eval(slot, model_completion=False)
        if not _is_value(val):
            return None
        # Only report a repair if the other facts pin the value down uniquely.
        gs.solver.push()
        gs.solver.add(slot != val)
        unique = gs.check(trusted) == z3.unsat
        gs.solver.pop()
        if not unique:
            return None
        expected = _from_model(val, suspect.value_type)
        return expected if expected != suspect.display_value() else None


def _rational(expr: z3.ExprRef) -> float | None:
    if not z3.is_rational_value(expr) and not z3.is_int_value(expr):
        return None  # unbounded (infinity/epsilon terms) or not a number
    frac = expr.as_fraction() if z3.is_rational_value(expr) else None
    return float(frac.numerator) / float(frac.denominator) if frac else float(expr.as_long())


def check(facts: list[Fact], *, timeout_ms: int = 10_000, max_conflicts: int = 25) -> list[Conflict]:
    return Reasoner(facts, timeout_ms=timeout_ms).find_conflicts(max_conflicts=max_conflicts)

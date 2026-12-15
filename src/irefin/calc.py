"""Command-line tax calculator: python -m irefin.calc 100000 2025"""
import sys

from . import taxengine as te


def main(argv: list[str]) -> None:
    gross = float(argv[0]) if argv else 100_000
    year = int(argv[1]) if len(argv) > 1 else 2025
    rules = te.load_rules()
    if year not in rules.index:
        raise SystemExit(f"No rules for {year}; available {rules.index.min()}-{rules.index.max()}")
    t = te.compute(gross, year, rules)
    print(f"Single PAYE employee, EUR {gross:,.0f} gross, {year}  (coverage: {t.coverage}, confidence: {t.confidence})")
    print(f"  Income tax   {t.income_tax:>12,.2f}")
    if t.complete:
        print(f"  USC          {t.usc:>12,.2f}")
        print(f"  PRSI         {t.prsi:>12,.2f}")
        print(f"  Net pay      {t.net:>12,.2f}   ({t.total_direct / gross * 100:.1f}% of gross paid in direct tax)")
    else:
        print(f"  Net after income tax only {t.net_income_tax_only:,.2f}  (USC/PRSI/levies not sourced for {year})")
    r = rules.loc[year]
    print(f"  Notes: {r['notes'] if isinstance(r['notes'], str) else '-'}")


if __name__ == "__main__":
    main(sys.argv[1:])

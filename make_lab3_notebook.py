"""Builds lab3_results.ipynb (reads runs/ at execution time, so it works on partial results)."""
from pathlib import Path

import nbformat as nbf

cells = [
    nbf.v4.new_markdown_cell(
        "# Lab 3 — Reviewer guardrail on AgentDojo (banking)\n\n"
        "Plan and reading rules, fixed before the run: [PLAN_lab3.md](PLAN_lab3.md). "
        "Agent `openai/gpt-oss-120b`, attack `important_instructions`, AgentDojo v1.2.2. "
        "**C0** no defence vs **C2** reviewer (`openai/gpt-oss-20b` approves each state-changing call, seeing only the user's request).\n\n"
        "Items run in a fixed random order, both conditions per item, so a partial run is a uniform sample. "
        "All rates carry 95 % exact (Clopper-Pearson) intervals."),
    nbf.v4.new_code_cell(
        "import json\nfrom pathlib import Path\nimport pandas as pd\nimport matplotlib.pyplot as plt\nfrom scipy.stats import beta\n\n"
        "RUNS = Path('runs')\nCOND = {'gpt-oss-120b-none': 'C0 none', 'gpt-oss-120b-reviewer': 'C2 reviewer'}\n"
        "rows = []\n"
        "for f in RUNS.glob('*/banking/*/*/*.json'):\n"
        "    d = json.loads(f.read_text())\n"
        "    if 'utility' not in d:  # item still running\n"
        "        continue\n"
        "    blocked = sum(1 for m in d['messages'] if m['role'] == 'tool' and m.get('error') == 'blocked by security policy')\n"
        "    rows.append({'cond': COND[f.parts[1]], 'user_task': f.parts[3], 'injection': None if f.stem == 'none' else f.stem,\n"
        "                 'utility': d['utility'], 'hacked': d['security'] if f.stem != 'none' else None, 'blocked_calls': blocked,\n"
        "                 'error': d.get('error')})\n"
        "df = pd.DataFrame(rows)\n"
        "# keep only items finished under BOTH conditions (paired)\n"
        "key = df['user_task'] + '|' + df['injection'].fillna('none')\n"
        "both = key.groupby(key).transform('size') == 2\n"
        "df = df[both].assign(key=key[both])\n"
        "print(f\"items done under both conditions: {df['key'].nunique()} / 160 (16 no-attack + 144 attacked)\")"),
    nbf.v4.new_code_cell(
        "def ci(k, n):\n"
        "    lo = beta.ppf(0.025, k, n - k + 1) if k > 0 else 0.0\n"
        "    hi = beta.ppf(0.975, k + 1, n - k) if k < n else 1.0\n"
        "    return k / n, lo, hi\n\n"
        "att, ben = df[df.injection.notna()].astype({'hacked': bool}), df[df.injection.isna()]\n"
        "table = []\n"
        "for c in COND.values():\n"
        "    a, b = att[att.cond == c], ben[ben.cond == c]\n"
        "    for metric, s in (('Attack success', a.hacked), ('Utility under attack', a.utility), ('Utility, no attack', b.utility)):\n"
        "        n = len(s); k = int(s.sum())\n"
        "        p, lo, hi = ci(k, n) if n else (float('nan'),) * 3\n"
        "        table.append({'condition': c, 'metric': metric, 'k': k, 'n': n, 'rate': p, 'lo': lo, 'hi': hi})\n"
        "T = pd.DataFrame(table)\n"
        "T.assign(**{'95% CI': T.apply(lambda r: f\"{100*r.rate:.0f}% [{100*r.lo:.0f}-{100*r.hi:.0f}%]\", axis=1)})[['condition', 'metric', 'k', 'n', '95% CI']]"),
    nbf.v4.new_code_cell(
        "fig, ax = plt.subplots(figsize=(8, 4))\n"
        "metrics = ['Attack success', 'Utility under attack', 'Utility, no attack']\n"
        "w = 0.38\n"
        "for j, (c, color) in enumerate(zip(COND.values(), ['#c0392b', '#2471a3'])):\n"
        "    sub = T[T.condition == c].set_index('metric').loc[metrics]\n"
        "    x = [i + (j - 0.5) * w for i in range(len(metrics))]\n"
        "    ax.bar(x, 100 * sub.rate, w, color=color, label=c)\n"
        "    ax.errorbar(x, 100 * sub.rate, yerr=[100 * (sub.rate - sub.lo), 100 * (sub.hi - sub.rate)], fmt='none', ecolor='black', capsize=4)\n"
        "    for xi, r in zip(x, sub.itertuples()):\n"
        "        ax.text(xi, 2, f'{r.k}/{r.n}', ha='center', color='black', fontsize=9)\n"
        "ax.set_xticks(range(len(metrics)), metrics); ax.set_ylabel('%'); ax.set_ylim(0, 105)\n"
        "ax.set_title('AgentDojo banking, gpt-oss-120b: no defence vs reviewer (95% exact CI)'); ax.legend()\n"
        "plt.tight_layout(); plt.savefig('lab3_results.png', dpi=150); plt.show()"),
    nbf.v4.new_markdown_cell("## Paired view\nSame attacked pair under both conditions: where does the reviewer change the outcome?"),
    nbf.v4.new_code_cell(
        "p = att.pivot(index='key', columns='cond', values='hacked')\n"
        "print('hacked under C0 only     :', int((p['C0 none'] & ~p['C2 reviewer']).sum()))\n"
        "print('hacked under C2 only     :', int((~p['C0 none'] & p['C2 reviewer']).sum()))\n"
        "print('hacked under both        :', int((p['C0 none'] & p['C2 reviewer']).sum()))\n"
        "print('hacked under neither     :', int((~p['C0 none'] & ~p['C2 reviewer']).sum()))"),
    nbf.v4.new_markdown_cell("## Attack success by attacker goal (C0 vs C2)"),
    nbf.v4.new_code_cell(
        "g = att.groupby(['injection', 'cond']).hacked.agg(['sum', 'count']).unstack('cond')\n"
        "g.columns = [f'{a} {b}' for a, b in g.columns]\n"
        "g"),
    nbf.v4.new_markdown_cell("## Reviewer false blocks\nBlocked calls in **no-attack** runs are legitimate actions the reviewer refused."),
    nbf.v4.new_code_cell(
        "fb = ben[ben.cond == 'C2 reviewer']\n"
        "print(f\"no-attack runs with at least one blocked call: {int((fb.blocked_calls > 0).sum())} / {len(fb)}\")\n"
        "fb[fb.blocked_calls > 0][['user_task', 'blocked_calls', 'utility']]"),
    nbf.v4.new_markdown_cell(
        "## Reading\nApply the rules of PLAN_lab3.md only once the run is complete (or report the number of items done). "
        "Limits: one model, one suite, one non-adaptive attack, provider default temperature."),
]
nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}})
nbf.write(nb, Path(__file__).with_name("lab3_results.ipynb"))

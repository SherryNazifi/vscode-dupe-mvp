"""Audit sheets for the 18 category-3 queries whose canonical never reached top-20.

Emits TWO files so the labelling stays blind:

  never-retrieved-audit-blind.jsonl   for human labelling. Field set matches
      review-cat3-evaluation-top20.jsonl exactly, so these 18 are labelled under
      the same conditions as the earlier 32. `true_canonical_rank` is null on
      every row - that is the signal that the canonical was never retrieved, so
      judge_error / pick_wrong do not apply.
  never-retrieved-triage-model.jsonl  the model's own triage, kept apart so it
      cannot anchor the human pass. Compare afterwards for a crude agreement
      figure (not a real second-annotator kappa - an LLM auditing an LLM
      pipeline is not independent).

Labels use the SAME vocabulary as review-cat3-evaluation-top20.jsonl
(gt_wrong, gt_questionable, insufficient_information, bucket_sibling,
pick_better_than_gt, judge_error, pick_wrong) plus `retrieval_miss` for the
genuine case: both sides are adequate reports of the same defect and retrieval
simply failed to surface it. judge_error / pick_wrong / bucket_sibling cannot
apply here — the judge never saw the canonical.

`auto_label` is MODEL-ASSIGNED triage, not ground truth. `human_verdict` is left
blank per the project convention.

All 18 canonicals were verified present in the retrieval corpus (norm-pile2), so
every one of these is a ranking failure, not an absent target.

"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # scripts/
from paths import data_path, rel  # noqa: E402,F401
URL = "https://github.com/microsoft/vscode/issues/{}"

# query -> (auto_label, reason)
LABELS = {
    285478: ("retrieval_miss", "Same defect: a popup/Quick Pick that cannot be dismissed with the mouse. Vocabulary gap only ('pop-up window' vs 'Quick Pick')."),
    285802: ("gt_questionable", "Canonical is a meta/tracking issue ('Revisit terminal tool running background terminals UX') listing several problems; the query is one specific defect (new terminal with wrong cwd). Instance-vs-tracker, not a defect-to-defect pair."),
    286747: ("retrieval_miss", "Same defect: terminal suggest makes terminal input laggy/unresponsive. Severe detail asymmetry - canonical is one speculative line."),
    286931: ("insufficient_information", "Query states 'There are no steps to reproduce', shows no error text and no identifiable defect; canonical is a 'Meta:' tracking issue."),
    289169: ("insufficient_information", "Canonical #288352 is title-only with an empty body, so there is no content to match on even though the titles align."),
    291226: ("gt_questionable", "Both are test-plan artifacts whose content is mostly a video link. Stated symptoms differ (streamed line height clipping vs cannot scroll on resize); same defect is plausible but not verifiable from the text."),
    291479: ("retrieval_miss", "Same request: honor the MCP runtime_hint / runtimeHint field when installing a local server. Both sides are feature requests rather than defects."),
    291871: ("retrieval_miss", "Same defect: SIGINT/exit-code 130 reported for a terminal command that actually succeeded. Classic symptom-vs-rootcause vocabulary gap ('exited with code 130' vs 'SIGINT from PromptInputModel')."),
    295028: ("gt_wrong", "Query is a user-facing auth failure ('not finding a Copilot LLM'); canonical is an internal API design issue about mapping OAuth issuers to auth providers. Different defects."),
    295492: ("retrieval_miss", "Same defect: the chat final response never renders and stalls on 'Working...'. Query is terse but states the behavior."),
    297253: ("gt_wrong", "Query: the generated plan proposes Shift+Tab, a terminal-only shortcut. Canonical: background agent enters plan mode when it should not. Same component, different defect."),
    304002: ("retrieval_miss", "Same failing behavior: a background-session CLI failure produces no surfaced error. Triggers differ (bad GH token vs policy-disabled CLI), so a stricter reading is same-symptom-different-cause - worth a human call."),
    304079: ("gt_wrong", "Query: proxy silently reroutes Claude models and injects a false model identity. Canonical: 'Error during execution' on the EDU SKU. Same area, different defects."),
    309816: ("retrieval_miss", "Same defect: Copilot requests fail with token/licence errors during the paused free-trial incident. The query's title is noise ('Do we need to go back to stackoverflowers era?'), which plausibly sank its retrieval."),
    311136: ("gt_wrong", "Query: Claude CLI crashes with 'exited with code 1'. Canonical: a discoverability/UX feature issue for native BYOK Claude. Not the same defect."),
    316631: ("gt_questionable", "Query: Sonnet/Opus missing from the Agents Window model dropdown (a defect). Canonical #314952 is a feature request to route Claude through an Anthropic subscription. Related cause at most. NOTE #314952 is the named canonical for four separate queries (316631, 321734, 316563, 320080) and is behaving as a catch-all; the earlier review treated it as a valid canonical for the other two, so this needs a consistency decision."),
    321353: ("retrieval_miss", "Same defect: corrupted block glyphs rendering over terminal text. The query is written in Chinese, so this is a cross-lingual retrieval failure - the only one of its kind in the set."),
    321734: ("gt_questionable", "Same situation as #316631: a missing-models defect pointed at the #314952 subscription feature request. See the note on that row."),
}


def docs(path):
    out = {}
    for line in open(path):
        if line.strip():
            r = json.loads(line)
            out[r["number"]] = (r.get("title") or "", r.get("document") or "")
    return out


def main():
    cands = {r["number"]: r for r in
             (json.loads(l) for l in open(data_path("evaluation-candidates.jsonl")))
             if r["category"] == 3}
    d1 = docs(data_path("norm-pile1.jsonl"))
    d2 = docs(data_path("norm-pile2.jsonl"))

    def canon_rank(rec):
        truths = set(rec["true_canonical"] or [])
        return next((c["rank"] for c in rec["candidates"] if c["number"] in truths), None)

    missing = sorted(q for q, rec in cands.items() if canon_rank(rec) is None)
    assert set(missing) == set(LABELS), set(missing) ^ set(LABELS)

    judge = {r["issue"]: r for r in
             (json.loads(l) for l in open(data_path("evaluation-top5.jsonl")))
             if r["category"] == 3}

    blind_path = data_path("never-retrieved-audit-blind.jsonl")
    triage_path = data_path("never-retrieved-triage-model.jsonl")

    with open(blind_path, "w") as fh, open(triage_path, "w") as tf:
        for q in missing:
            rec = cands[q]
            tc = (rec["true_canonical"] or [None])[0]
            jr = judge.get(q, {})
            picked = jr.get("picked_canonical")
            pc = next((c for c in rec["candidates"] if c["number"] == picked), None)

            # Field set and order mirror review-cat3-evaluation-top20.jsonl.
            fh.write(json.dumps({
                "issue": q,
                "issue_url": URL.format(q),
                "issue_title": d1.get(q, ("", ""))[0],
                "issue_doc": d1.get(q, ("", ""))[1],

                "picked_canonical": picked,
                "picked_url": URL.format(picked) if picked else None,
                "picked_title": d2.get(picked, ("", ""))[0] if picked else None,
                "picked_doc": d2.get(picked, ("", ""))[1] if picked else None,
                "picked_rank": pc["rank"] if pc else None,
                "picked_score": pc["score"] if pc else None,

                "true_canonical": tc,
                "true_canonical_all": rec.get("true_canonical"),
                "true_canonical_url": URL.format(tc),
                "true_canonical_title": d2.get(tc, ("", ""))[0],
                "true_canonical_doc": d2.get(tc, ("", ""))[1],
                "true_canonical_rank": None,      # null == never retrieved in top-20
                "true_canonical_score": None,

                "judge_confidence": jr.get("confidence"),
                "judge_evidence": jr.get("evidence"),
                "failure_mode": "picked_distractor" if picked else "picked_none",

                "human_verdict": "",
                "human_notes": "",
            }, ensure_ascii=False) + "\n")

            label, reason = LABELS[q]
            tf.write(json.dumps({
                "issue": q,
                "true_canonical": tc,
                "auto_label": label,
                "auto_label_reason": reason,
                "label_source": "model-assigned triage, not ground truth",
            }, ensure_ascii=False) + "\n")

    out_path = f"{blind_path} + {triage_path}"
    print(f"wrote {blind_path}: {len(missing)} rows (blind, no model label)")
    print(f"wrote {triage_path}: {len(missing)} rows (model triage, kept separate)")


if __name__ == "__main__":
    main()
